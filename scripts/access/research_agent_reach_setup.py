"""Validate and install the Agent Reach runtime bundled with this skill."""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile


SCHEMA = "deep-research-agent-reach-setup-v1"
AGENT_REACH_VERSION = "1.6.3"
AIOTIEBA_VERSION = "4.8.4"
CLOAKBROWSER_VERSION = "0.6.3"
PLAYWRIGHT_VERSION = "1.53.0"
OPENCLI_VERSION = "1.8.7"
EXTENSION_VERSION = "1.0.27"
SKILL_ROOT = _SKILL_ROOT
ASSET_ROOT = SKILL_ROOT / "assets" / "agent-reach"
WHEEL_ROOT = ASSET_ROOT / "wheels"
SUM_FILE = ASSET_ROOT / "SHA256SUMS"
BROWSER_MANIFEST = ASSET_ROOT / "browser-manifest.json"
BROWSER_BUNDLE = ASSET_ROOT / "browser" / "cloakbrowser-windows-x64.zip"
RUNTIME_TOOLS = ASSET_ROOT / "runtime-tools"
NODE_ARCHIVE = RUNTIME_TOOLS / "node-v26.9.0-win-x64.zip"
PLAYWRIGHT_ARCHIVE = RUNTIME_TOOLS / "playwright-node-modules.zip"
FFMPEG_ARCHIVE = RUNTIME_TOOLS / "ffmpeg-9.0.2-full_build-minimal.zip"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def default_home():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("USERPROFILE")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    if not base:
        base = tempfile.gettempdir()
    return Path(base) / "deep-research-loop" / "agent-reach"


def runtime_root():
    return Path(os.environ.get("DEEP_RESEARCH_AGENT_REACH_HOME") or default_home())


def runtime_python():
    root = runtime_root()
    return root / "venv" / (
        "Scripts/python.exe" if os.name == "nt" else "bin/python"
    )


def runtime_command():
    root = runtime_root()
    return root / "venv" / (
        "Scripts/agent-reach.exe" if os.name == "nt" else "bin/agent-reach"
    )


def runtime_tools_root():
    return runtime_root() / "tools"


def host_supports_bundled_tools():
    """The shipped Node/ffmpeg archives are Windows x64 only.

    Keep the Python/HTTP runtime usable elsewhere, but never unpack PE binaries
    into a POSIX or Android runtime by accident.
    """
    return os.name == "nt" and platform.machine().casefold() in {"amd64", "x86_64", "x64"}


def bundled_node():
    root = runtime_tools_root() / "node"
    candidate = root / ("node.exe" if os.name == "nt" else "bin/node")
    return candidate if candidate.is_file() else None


def bundled_playwright_modules():
    candidate = runtime_tools_root() / "browser-bridge" / "node_modules"
    return candidate if candidate.is_dir() else None


def bundled_ffmpeg(name):
    candidate = runtime_tools_root() / "ffmpeg" / "bin" / (
        name + (".exe" if os.name == "nt" else "")
    )
    return candidate if candidate.is_file() else None


def runtime_environment(base=None):
    env = dict(os.environ if base is None else base)
    additions = []
    node = bundled_node()
    if node is not None:
        additions.append(str(node.parent))
    ffmpeg = bundled_ffmpeg("ffmpeg")
    if ffmpeg is not None:
        additions.append(str(ffmpeg.parent))
    if additions:
        env["PATH"] = os.pathsep.join(additions + [env.get("PATH", "")])
    modules = bundled_playwright_modules()
    if modules is not None:
        env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    browser = find_browser()
    if browser is not None:
        env["CLOAKBROWSER_EXE"] = str(browser)
    return env


def reach_home():
    explicit = os.environ.get("HOME")
    return Path(explicit).resolve() if explicit else Path.home()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_checksums():
    rows = {}
    errors = []
    if not SUM_FILE.is_file():
        return rows, ["sha256sums_missing"]
    for line_number, line in enumerate(
        SUM_FILE.read_text(encoding="utf-8").splitlines(), 1
    ):
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            errors.append(f"invalid_sha256_line:{line_number}")
            continue
        digest, relative = parts
        try:
            path = (ASSET_ROOT / relative).resolve()
            path.relative_to(ASSET_ROOT.resolve())
        except (OSError, ValueError):
            errors.append(f"unsafe_sha256_path:{relative}")
            continue
        rows[relative.replace("\\", "/")] = digest.casefold()
    return rows, errors


WINDOWS_ONLY_ARCHIVES = frozenset({
    'browser/cloakbrowser-windows-x64.zip',
    'browser/opencli-extension-1.0.27.zip',
    'browser/opencli-npm-1.8.7.zip',
    'runtime-tools/ffmpeg-9.0.2-full_build-minimal.zip',
    'runtime-tools/node-v26.9.0-win-x64.zip',
    'runtime-tools/playwright-node-modules.zip',
})


def verify_assets():
    errors = []
    checks = []
    checksums, checksum_errors = load_checksums()
    errors.extend(checksum_errors)
    if not checksums:
        errors.append("asset_manifest_empty")
    for relative, expected in sorted(checksums.items()):
        path = ASSET_ROOT / relative
        if not path.is_file():
            if not host_supports_bundled_tools() and relative in WINDOWS_ONLY_ARCHIVES:
                continue
            errors.append(f"asset_missing:{relative}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            errors.append(f"asset_sha256_mismatch:{relative}")
            continue
        checks.append(
            {
                "path": relative,
                "bytes": path.stat().st_size,
                "sha256": actual,
            }
        )

    wheels = sorted(WHEEL_ROOT.glob("*.whl"))
    if not any(name.startswith(f"agent_reach-{AGENT_REACH_VERSION}-") for name in map(
            lambda p: p.name, wheels)):
        errors.append("agent_reach_wheel_missing")
    if not any(name.startswith("aiotieba-4.8.4-") for name in map(
            lambda p: p.name, wheels)):
        errors.append("aiotieba_wheel_missing")

    if BROWSER_MANIFEST.is_file():
        try:
            browser = json.loads(BROWSER_MANIFEST.read_text(encoding="utf-8"))
            release = browser["platforms"]["windows-x64"]
            if release["opencli"]["version"] != OPENCLI_VERSION:
                errors.append("opencli_version_manifest_mismatch")
            if release["opencli_extension"]["version"] != EXTENSION_VERSION:
                errors.append("extension_version_manifest_mismatch")
        except (KeyError, TypeError, ValueError):
            errors.append("browser_manifest_invalid")
    else:
        errors.append("browser_manifest_missing")

    return {
        "status": "ok" if not errors else "failed",
        "asset_root": str(ASSET_ROOT),
        "manifest_entries": len(checksums),
        "verified_files": len(checks),
        "wheel_files": len(wheels),
        "errors": errors,
        "files": checks,
    }


def run(argv, timeout=1200, env=None):
    completed = subprocess.run(
        [str(value) for value in argv],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
        env=env,
    )
    return {
        "argv": [str(value) for value in argv],
        "returncode": completed.returncode,
        "stdout": completed.stdout[-120000:],
        "stderr": completed.stderr[-120000:],
    }


def command_version(python):
    code = (
        "import json,importlib.metadata as m\n"
        "print(json.dumps({'python': __import__('platform').python_version(),"
        "'agent_reach': m.version('agent-reach'),"
        "'aiotieba': m.version('aiotieba')}))"
    )
    result = run([python, "-c", code], timeout=60)
    if result["returncode"] != 0:
        return None, result
    try:
        value = json.loads(result["stdout"].strip())
    except ValueError:
        return None, result
    return value, result


def bundled_agent_reach_web_bytes():
    wheel = WHEEL_ROOT / f"agent_reach-{AGENT_REACH_VERSION}-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as archive:
        return archive.read("agent_reach/channels/web.py")


def installed_agent_reach_patch(python=None):
    """Check whether the installed Web channel is the bundled patched bytes."""
    interpreter = Path(python or runtime_python()).resolve()
    if not interpreter.is_file():
        return {"status": "not_installed"}
    code = """import hashlib, importlib.util, json
try:
    spec = importlib.util.find_spec('agent_reach.channels.web')
    path = spec.origin if spec else None
    raw = open(path, 'rb').read() if path else b''
    print(json.dumps({'path': path, 'sha256': hashlib.sha256(raw).hexdigest(),
                      'mirror': b'r.jinaai.cn' in raw, 'bytes': len(raw)}))
except Exception as exc:
    print(json.dumps({'error': type(exc).__name__}))
"""
    result = run([str(interpreter), "-c", code], timeout=60)
    try:
        observed = json.loads(result["stdout"].strip())
    except (ValueError, AttributeError):
        return {"status": "probe_failed", "returncode": result.get("returncode")}
    expected = hashlib.sha256(bundled_agent_reach_web_bytes()).hexdigest()
    if observed.get("error"):
        return {"status": "probe_failed", "error": observed["error"]}
    # 1.6.1 used the local Jina mirror patch.  1.6.3 is the active upstream
    # release and is accepted by its wheel hash; do not keep reinstalling it
    # merely because the historical mirror marker is absent.
    if observed.get("sha256") != expected:
        return {"status": "needs_reinstall", **observed}
    if AGENT_REACH_VERSION == "1.6.1" and not observed.get("mirror"):
        return {"status": "needs_reinstall", **observed}
    return {"status": "installed", **observed}


def install_runtime(python=None, force=False):
    if not host_supports_bundled_tools():
        return {
            "schema": SCHEMA, "status": "failed", "action": "install_runtime",
            "errors": ["bundled_tools_require_windows_x64"],
        }
    validation = verify_assets()
    if validation["status"] != "ok":
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["bundled_assets_failed_validation", *validation["errors"]],
            "asset_validation": validation,
        }

    interpreter = Path(python or sys.executable).resolve()
    if not interpreter.is_file():
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["python_not_found"],
            "python": str(interpreter),
        }
    version_result = run(
        [interpreter, "-c", "import sys; print('.'.join(map(str,sys.version_info[:3])))"],
        timeout=30,
    )
    try:
        version_parts = tuple(
            int(value) for value in version_result["stdout"].strip().split(".")
        )
    except ValueError:
        version_parts = ()
    if version_parts < (3, 10):
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["python_3_10_or_newer_required"],
            "python_version": version_result["stdout"].strip() or None,
        }

    root = runtime_root()
    venv = root / "venv"
    root.mkdir(parents=True, exist_ok=True)
    if force and venv.exists():
        backup = root / (
            "venv-before-reinstall-"
            + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        )
        venv.rename(backup)
    if not runtime_python().is_file():
        created = run([interpreter, "-m", "venv", venv], timeout=300)
        if created["returncode"] != 0:
            return {
                "schema": SCHEMA,
                "status": "failed",
                "action": "install_runtime",
                "errors": ["venv_creation_failed"],
                "command": created,
            }

    installed = run(
        [
            runtime_python(),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-index",
            "--find-links",
            WHEEL_ROOT,
            f"agent-reach=={AGENT_REACH_VERSION}",
            f"aiotieba=={AIOTIEBA_VERSION}",
        ],
        timeout=1200,
    )
    if installed["returncode"] != 0:
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["offline_wheel_install_failed"],
            "command": installed,
        }
    versions, probe = command_version(runtime_python())
    if not versions or versions.get("agent_reach") != AGENT_REACH_VERSION:
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["installed_version_probe_failed"],
            "probe": probe,
        }
    patch_state = installed_agent_reach_patch(runtime_python())
    if patch_state["status"] == "needs_reinstall":
        patched = run(
            [
                runtime_python(), "-m", "pip", "install",
                "--disable-pip-version-check", "--no-index",
                "--find-links", str(WHEEL_ROOT),
                "--force-reinstall", "--no-deps",
                f"agent-reach=={AGENT_REACH_VERSION}",
            ],
            timeout=600,
        )
        if patched["returncode"] != 0:
            return {
                "schema": SCHEMA,
                "status": "failed",
                "action": "install_runtime",
                "errors": ["jina_patch_reinstall_failed"],
                "command": patched,
            }
        patch_state = installed_agent_reach_patch(runtime_python())
    if patch_state["status"] != "installed":
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["jina_patch_not_installed"],
            "patch": patch_state,
        }

    runtime_tools = prepare_runtime_tools()
    tool_failures = [
        name for name, value in runtime_tools.items()
        if value.get("status") not in {"installed", "already_present"}
    ]
    if tool_failures:
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "install_runtime",
            "errors": ["bundled_runtime_tool_setup_failed"],
            "runtime_tools": runtime_tools,
        }
    record = {
        "schema": SCHEMA,
        "installed_at": utc_now(),
        "runtime_root": str(root),
        "python": str(runtime_python()),
        "agent_reach": str(runtime_command()),
        "versions": versions,
        "runtime_tools": runtime_tools,
        "install_command": installed["argv"],
        "asset_validation_status": validation["status"],
        "agent_reach_jina_patch": patch_state,
        "offline": True,
    }
    (root / "install-record.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "schema": SCHEMA,
        "status": "ok",
        "action": "install_runtime",
        "runtime": record,
    }


def safe_extract(archive, destination):
    destination = Path(destination).resolve()
    root = destination
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("zip_crc_failed")
        for info in bundle.infolist():
            target = (destination / info.filename).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"unsafe_zip_member:{info.filename}")
        bundle.extractall(destination)


def replace_tree_from_archive(archive, target, root_finder, required):
    archive = Path(archive)
    target = Path(target)
    required_path = target / required
    if required_path.exists():
        return {
            "status": "already_present",
            "path": str(target),
            "required_path": str(required_path),
        }
    if target.exists():
        return {
            "status": "conflict",
            "path": str(target),
            "message": "existing_tree_is_incomplete",
        }
    if not archive.is_file():
        return {
            "status": "failed",
            "path": str(target),
            "message": "bundled_archive_missing",
            "archive": str(archive),
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=target.parent))
    try:
        safe_extract(archive, staging)
        root = root_finder(staging)
        if root is None:
            return {
                "status": "failed",
                "path": str(target),
                "message": "archive_root_not_found",
                "archive": str(archive),
            }
        root.rename(target)
        return {
            "status": "installed",
            "path": str(target),
            "required_path": str(target / required),
        }
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def prepare_runtime_tools():
    if not host_supports_bundled_tools():
        return {
            name: {"status": "failed", "error": "bundled_tools_require_windows_x64"}
            for name in ("node", "playwright", "ffmpeg")
        }
    tools = runtime_tools_root()
    tools.mkdir(parents=True, exist_ok=True)
    node = replace_tree_from_archive(
        NODE_ARCHIVE,
        tools / "node",
        lambda root: (
            next(root.rglob("node.exe"), None).parent
            if next(root.rglob("node.exe"), None) is not None else None
        ),
        "node.exe" if os.name == "nt" else "bin/node",
    )
    playwright = replace_tree_from_archive(
        PLAYWRIGHT_ARCHIVE,
        tools / "browser-bridge",
        lambda root: (
            next(root.rglob("node_modules"), None).parent
            if next(root.rglob("node_modules"), None) is not None else None
        ),
        "node_modules/playwright/package.json",
    )
    ffmpeg = replace_tree_from_archive(
        FFMPEG_ARCHIVE,
        tools / "ffmpeg",
        lambda root: (
            next(root.rglob("ffmpeg.exe"), None).parent.parent
            if next(root.rglob("ffmpeg.exe"), None) is not None else None
        ),
        "bin/ffmpeg.exe" if os.name == "nt" else "bin/ffmpeg",
    )
    return {
        "node": node,
        "playwright": playwright,
        "ffmpeg": ffmpeg,
    }


def zip_json_member(path, suffix):
    with zipfile.ZipFile(path) as archive:
        matches = [
            row for row in archive.namelist()
            if row.replace("\\", "/").endswith(suffix)
        ]
        if not matches:
            raise ValueError(f"zip_member_missing:{suffix}")
        return json.loads(archive.read(matches[0]).decode("utf-8"))


def opencli_version(root):
    package = root / "node_modules" / "@jackwener" / "opencli" / "package.json"
    try:
        return json.loads(package.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None


def extension_version(root):
    try:
        return json.loads((root / "manifest.json").read_text(encoding="utf-8")).get(
            "version"
        )
    except (OSError, ValueError):
        return None


def replace_tree_from_zip(archive, target, expected_version, version_reader):
    target = Path(target)
    if version_reader(target) == expected_version:
        return {"status": "already_present", "path": str(target)}
    if target.exists():
        return {
            "status": "conflict",
            "path": str(target),
            "message": "existing_tree_has_different_version",
            "observed_version": version_reader(target),
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(
        tempfile.mkdtemp(prefix=f".{target.name}-", dir=target.parent)
    )
    try:
        safe_extract(archive, staging)
        if version_reader(staging) != expected_version:
            return {
                "status": "failed",
                "path": str(target),
                "message": "archive_version_mismatch",
                "observed_version": version_reader(staging),
            }
        staging.rename(target)
        return {"status": "installed", "path": str(target)}
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def find_browser(explicit=None):
    if explicit:
        path = Path(explicit)
        return path if path.is_file() else None
    env = os.environ.get("DEEP_RESEARCH_CLOAKBROWSER_EXE")
    if env and Path(env).is_file():
        return Path(env)
    home = reach_home() / ".agent-reach"
    matches = sorted((home / "cloak-binaries").glob("chromium-*/chrome.exe"))
    if matches:
        return matches[-1]
    return None


def install_browser_archive(archive, source):
    manifest = json.loads(BROWSER_MANIFEST.read_text(encoding="utf-8"))
    item = manifest["platforms"]["windows-x64"]["cloakbrowser"]
    if os.name != "nt" or platform.machine().casefold() not in {"amd64", "x86_64"}:
        return {
            "status": "failed",
            "error": "bundled_browser_download_is_windows_x64_only",
        }
    target_root = reach_home() / ".agent-reach" / item["cache_relative_path"]
    target = target_root / item["required_relative_path"]
    if target.is_file():
        return {
            "status": "already_present",
            "path": str(target),
            "sha256_verification": "not_rehashed_existing_tree",
        }
    target_root.parent.mkdir(parents=True, exist_ok=True)
    archive = Path(archive)
    if archive.stat().st_size != item["bytes"]:
        raise ValueError("browser_archive_size_mismatch")
    if sha256_file(archive) != item["sha256"]:
        raise ValueError("browser_archive_sha256_mismatch")
    staging = Path(tempfile.mkdtemp(prefix=".cloakbrowser-", dir=target_root.parent))
    try:
        safe_extract(archive, staging)
        found = next(staging.rglob(item["required_relative_path"]), None)
        if found is None:
            raise ValueError("browser_executable_missing")
        found.parent.rename(target_root)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return {
        "status": "installed",
        "path": str(target),
        "source": source,
        "bytes": item["bytes"],
        "sha256": item["sha256"],
    }


def install_bundled_browser():
    return install_browser_archive(BROWSER_BUNDLE, "plugin_archive")


def download_browser():
    manifest = json.loads(BROWSER_MANIFEST.read_text(encoding="utf-8"))
    item = manifest["platforms"]["windows-x64"]["cloakbrowser"]
    temporary_root = reach_home() / ".agent-reach" / "cloak-binaries"
    temporary_root.mkdir(parents=True, exist_ok=True)
    archive = temporary_root / f"cloakbrowser-{item['version']}.download.zip"
    if archive.exists():
        archive.unlink()
    request = urllib.request.Request(
        item["url"], headers={"User-Agent": "deep-research-loop-agent-reach-setup"}
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response, archive.open(
            "wb"
        ) as output:
            shutil.copyfileobj(response, output, 1024 * 1024)
        return install_browser_archive(archive, "official_download")
    finally:
        if archive.exists():
            archive.unlink()


def record_reach_state(browser_exe=None):
    code = r'''
import json, sys
from pathlib import Path
from agent_reach.runtime import state, tools, browser

payload = json.load(sys.stdin)
entries = payload["paths"]
for item in entries:
    path = Path(item["path"])
    if path.exists() and not state.owned_path(path):
        state.remember_path(path, item["purpose"])
for item in payload["tools"]:
    tools.record(
        item["name"],
        item["version"],
        scope=item.get("scope", "private"),
        **({"prefix": item["prefix"]} if item.get("prefix") else {}),
    )
browser.update_state(
    extension_asset=payload.get("extension_asset"),
    extension_version=payload.get("extension_version"),
)
if payload.get("browser_exe"):
    browser.update_state(
        backend="cloakbrowser",
        executable=payload["browser_exe"],
        launcher_python=payload["launcher_python"],
        fallback_reason=None,
    )
print(json.dumps({"status": "ok", "state": str(state.state_path())}))
'''
    home = reach_home() / ".agent-reach"
    cloak = home / "tools" / "cloakbrowser" / "venv"
    npm_global = home / "tools" / "npm-global"
    extension = home / "browser" / "extension"
    payload = {
        "paths": [
            {"path": str(cloak), "purpose": "bundled CloakBrowser venv"},
            {"path": str(npm_global), "purpose": "bundled OpenCLI"},
            {"path": str(extension), "purpose": "bundled OpenCLI extension"},
        ],
        "tools": [
            {
                "name": "cloakbrowser",
                "version": CLOAKBROWSER_VERSION,
                "scope": "private",
            },
            {
                "name": "opencli",
                "version": OPENCLI_VERSION,
                "scope": "global",
                "prefix": str(npm_global),
            },
        ],
        "extension_asset": f"opencli-extension-{EXTENSION_VERSION}.zip",
        "extension_version": EXTENSION_VERSION,
        "browser_exe": str(browser_exe) if browser_exe else None,
        "launcher_python": str(cloak / "Scripts" / "python.exe")
        if os.name == "nt" else str(cloak / "bin" / "python"),
    }
    result = subprocess.run(
        [str(runtime_python()), "-c", code],
        input=json.dumps(payload),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    return {
        "returncode": result.returncode,
        "stdout": result.stdout[-50000:],
        "stderr": result.stderr[-50000:],
    }


def prepare_browser(download=False, force=False, browser_exe=None):
    if not runtime_python().is_file():
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "prepare_browser",
            "errors": ["bundled_runtime_not_installed"],
            "next": "run --install",
        }
    validation = verify_assets()
    if validation["status"] != "ok":
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "prepare_browser",
            "errors": ["bundled_assets_failed_validation", *validation["errors"]],
        }
    home = reach_home() / ".agent-reach"
    cloak_dir = home / "tools" / "cloakbrowser"
    cloak_python = cloak_dir / (
        "venv/Scripts/python.exe" if os.name == "nt" else "venv/bin/python"
    )
    cloak_dir.mkdir(parents=True, exist_ok=True)
    if force and (cloak_dir / "venv").exists():
        backup = cloak_dir / (
            "venv-before-reinstall-"
            + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        )
        (cloak_dir / "venv").rename(backup)
    if not cloak_python.is_file():
        created = run([runtime_python(), "-m", "venv", cloak_dir / "venv"], timeout=300)
        if created["returncode"] != 0:
            return {
                "schema": SCHEMA,
                "status": "failed",
                "action": "prepare_browser",
                "errors": ["cloakbrowser_venv_creation_failed"],
                "command": created,
            }
    installed = run(
        [
            cloak_python,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-index",
            "--find-links",
            WHEEL_ROOT,
            f"cloakbrowser=={CLOAKBROWSER_VERSION}",
            f"playwright=={PLAYWRIGHT_VERSION}",
        ],
        timeout=1200,
    )
    if installed["returncode"] != 0:
        return {
            "schema": SCHEMA,
            "status": "failed",
            "action": "prepare_browser",
            "errors": ["offline_cloakbrowser_install_failed"],
            "command": installed,
        }

    manifest = json.loads(BROWSER_MANIFEST.read_text(encoding="utf-8"))
    release = manifest["platforms"]["windows-x64"]
    npm_result = replace_tree_from_zip(
        ASSET_ROOT / release["opencli"]["archive"],
        home / "tools" / "npm-global",
        OPENCLI_VERSION,
        opencli_version,
    )
    extension_result = replace_tree_from_zip(
        ASSET_ROOT / release["opencli_extension"]["archive"],
        home / "browser" / "extension",
        EXTENSION_VERSION,
        extension_version,
    )
    browser_result = None
    selected_browser = find_browser(browser_exe)
    if selected_browser is None and BROWSER_BUNDLE.is_file():
        browser_result = install_bundled_browser()
        selected_browser = find_browser(browser_exe)
    if download and selected_browser is None:
        browser_result = download_browser()
        selected_browser = find_browser(browser_exe)
    record = record_reach_state(selected_browser)
    errors = []
    if npm_result["status"] not in {"installed", "already_present"}:
        errors.append(f"opencli_{npm_result['status']}")
    if extension_result["status"] not in {"installed", "already_present"}:
        errors.append(f"extension_{extension_result['status']}")
    if record["returncode"] != 0:
        errors.append("reach_state_record_failed")
    return {
        "schema": SCHEMA,
        "status": "ok" if not errors else "partial",
        "action": "prepare_browser",
        "runtime": str(runtime_root()),
        "cloakbrowser_venv": str(cloak_python),
        "opencli": npm_result,
        "extension": extension_result,
        "browser": browser_result
        or (
            {"status": "already_present", "path": str(selected_browser)}
            if selected_browser
            else {
                "status": "not_installed",
                "next": "rerun with --download-browser or install Google Chrome",
            }
        ),
        "state_record": record,
        "errors": errors,
        "automatic_login": False,
    }


def check():
    assets = verify_assets()
    runtime = {
        "root": str(runtime_root()),
        "python": str(runtime_python()),
        "command": str(runtime_command()),
        "installed": runtime_python().is_file() and runtime_command().is_file(),
        "versions": None,
        "tools": {
            "node": str(bundled_node()) if bundled_node() else None,
            "playwright_node_modules": (
                str(bundled_playwright_modules())
                if bundled_playwright_modules() else None
            ),
            "ffmpeg": str(bundled_ffmpeg("ffmpeg")) if bundled_ffmpeg("ffmpeg") else None,
            "ffprobe": str(bundled_ffmpeg("ffprobe")) if bundled_ffmpeg("ffprobe") else None,
        },
    }
    if runtime["installed"]:
        versions, probe = command_version(runtime_python())
        runtime["versions"] = versions
        runtime["probe_returncode"] = probe["returncode"]
        runtime["jina_patch"] = installed_agent_reach_patch(runtime_python())
    home = reach_home() / ".agent-reach"
    browser = {
        "cloakbrowser": str(
            home / "tools" / "cloakbrowser" / (
                "venv/Scripts/python.exe" if os.name == "nt" else "venv/bin/python"
            )
        ),
        "cloakbrowser_installed": (
            home / "tools" / "cloakbrowser" / (
                "venv/Scripts/python.exe" if os.name == "nt" else "venv/bin/python"
            )
        ).is_file(),
        "opencli_version": opencli_version(home / "tools" / "npm-global"),
        "extension_version": extension_version(home / "browser" / "extension"),
        "browser_executable": str(find_browser()) if find_browser() else None,
    }
    status = "ok" if assets["status"] == "ok" else "failed"
    catalog = SKILL_ROOT / "assets" / "social-routes.json"
    return {
        "schema": SCHEMA,
        "status": status,
        "action": "check",
        "bundled_assets": assets,
        "runtime": runtime,
        "browser_assets": browser,
        "facebook_in_social_catalog": ("facebook" in catalog.read_text(encoding="utf-8").casefold()
                                       if catalog.is_file() else None),
        "automatic_login": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--prepare-browser", action="store_true")
    parser.add_argument("--download-browser", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--python")
    parser.add_argument("--browser-exe")
    args = parser.parse_args(argv)
    if args.download_browser and not args.prepare_browser:
        parser.error("--download-browser requires --prepare-browser")
    actions = sum(
        [bool(args.check), bool(args.install), bool(args.prepare_browser)]
    )
    if actions == 0:
        args.check = True
    result = {}
    if args.install:
        result["install"] = install_runtime(args.python, force=args.force)
    if args.prepare_browser:
        result["prepare_browser"] = prepare_browser(
            download=args.download_browser,
            force=args.force,
            browser_exe=args.browser_exe,
        )
    if args.check:
        result["check"] = check()
    failed = any(
        value.get("status") == "failed" for value in result.values()
        if isinstance(value, dict)
    )
    output = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "failed" if failed else "ok",
        "actions": list(result),
        "result": result,
    }
    print(json.dumps(output, ensure_ascii=True))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
