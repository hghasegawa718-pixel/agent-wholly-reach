#!/usr/bin/env python3
"""Maintain the optional anti-bot runtime for the generic crawler chain.

Usage:
    python -B scripts/setup_antibot_runtimes.py --check
    python -B scripts/setup_antibot_runtimes.py --install
    python -B scripts/setup_antibot_runtimes.py --json

The manifest (references/antibot-runtime.json) pins:
- system `xvfb` (private display for headed Scrapling --solve-cloudflare);
- Patchright's Chromium build (used by Scrapling StealthySession);
- Python packages `nodriver` and `scrapper-tool` (optional browser / TLS tiers).

`--check` is read-only.  `--install` installs only what is missing/mismatched and
uses the active Python interpreter, pip, and on Linux apt-get.  The Chromium and
apt archives are fetched on demand and stay on the host; Git only carries this
script and the pinned manifest.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "references" / "antibot-runtime.json"
SCHEMA = "antibot-runtime-v1"


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _browser_root() -> Path:
    value = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if value:
        return Path(value)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "ms-playwright"
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path.home() / ".cache" / "ms-playwright"


def _patchright_version() -> str | None:
    try:
        return importlib.metadata.version("patchright")
    except importlib.metadata.PackageNotFoundError:
        return None


def _patchright_chromium_revision() -> str:
    """Preferred revision: the Chromium build required by the installed Patchright."""
    try:
        import patchright
        driver = Path(patchright.__file__).resolve().parent / "driver" / "package" / "browsers.json"
        data = json.loads(driver.read_text(encoding="utf-8"))
        for row in data.get("browsers", []):
            if row.get("name") == "chromium" and row.get("revision"):
                return str(row["revision"])
    except Exception:  # noqa: BLE001 - the manifest fallback is enough
        pass
    return ""


def _browser_candidates(revision: str) -> list[Path]:
    root = _browser_root()
    if not revision or not root.is_dir():
        return []
    patterns = (
        f"chromium-{revision}/chrome-linux*/chrome",
        f"chromium-{revision}/chrome-win*/chrome.exe",
        f"chromium-{revision}/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
    )
    hits: list[Path] = []
    for pattern in patterns:
        hits.extend(sorted(root.glob(pattern)))
    return [p for p in hits if p.is_file()]


def _package_present(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def check() -> dict:
    manifest = load_manifest()
    items: list[dict] = []

    for row in manifest.get("system_packages", []):
        if platform.system() != "Linux" or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            items.append({"name": row["name"], "kind": "system", "ok": True,
                          "status": "not_applicable", "path": "",
                          "note": row.get("purpose", "")})
            continue
        binary = shutil.which(row.get("binary", ""))
        items.append({"name": row["name"], "kind": "system", "ok": bool(binary),
                      "status": "ok" if binary else "missing", "path": binary or "",
                      "note": row.get("purpose", "")})

    for row in manifest.get("python_packages", []):
        module = row.get("module", row["package"])
        present = _package_present(module)
        try:
            version = importlib.metadata.version(row["package"])
        except importlib.metadata.PackageNotFoundError:
            version = None
        ok = bool(present) and version == row["version"]
        status = "ok" if ok else ("version_mismatch" if present else "missing")
        items.append({"name": row["name"], "kind": "python", "ok": ok, "status": status,
                      "version": version, "expected_version": row["version"],
                      "note": row.get("purpose", "")})

    browser = manifest.get("browser", {})
    installed = _patchright_version()
    revision = _patchright_chromium_revision() or str(browser.get("chromium_revision", ""))
    found = _browser_candidates(revision)
    browser_ok = installed == browser.get("package_version") and bool(found)
    if not installed:
        status = "missing"
    elif installed != browser.get("package_version"):
        status = "version_mismatch"
    elif not found:
        status = "browser_missing"
    else:
        status = "ok"
    items.append({"name": browser.get("name", "patchright-chromium"), "kind": "browser",
                  "ok": browser_ok, "status": status, "version": installed,
                  "expected_version": browser.get("package_version"),
                  "chromium_revision": revision, "path": str(found[-1]) if found else "",
                  "note": browser.get("purpose", "")})

    return {"schema": SCHEMA, "mode": "check", "root": str(ROOT),
            "manifest": str(MANIFEST_PATH), "ok": all(i["ok"] for i in items),
            "items": items}


def _run(argv: list[str], timeout: int = 1800) -> dict:
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
        return {"argv": argv, "returncode": proc.returncode,
                "stdout": proc.stdout[-2000:], "stderr": proc.stderr[-2000:]}
    except Exception as exc:  # noqa: BLE001
        return {"argv": argv, "returncode": None,
                "error": f"{type(exc).__name__}: {exc}"[:400]}


def install() -> dict:
    """Install missing/mismatched items, then report a fresh check."""
    before = check()
    manifest = load_manifest()
    actions: list[dict] = []

    by_name = {i["name"]: i for i in before["items"]}
    systems = {r["name"]: r for r in manifest.get("system_packages", [])}
    packages = {r["name"]: r for r in manifest.get("python_packages", [])}
    browser = manifest.get("browser", {})

    for name, item in by_name.items():
        if item["ok"]:
            continue
        if item["kind"] == "system":
            row = systems.get(name, {})
            if platform.system() != "Linux":
                continue
            apt = shutil.which("apt-get")
            if not apt:
                actions.append({"name": name, "argv": [], "returncode": None,
                                "error": "apt-get not found"})
                continue
            prefix: list[str] = []
            if os.geteuid() != 0:
                sudo = shutil.which("sudo")
                if not sudo:
                    actions.append({"name": name, "argv": [], "returncode": None,
                                    "error": "root or sudo is required for apt-get"})
                    continue
                prefix = [sudo, "-n"]
            actions.append(dict(name=name, **_run([*prefix, apt, "update"], timeout=600)))
            actions.append(dict(name=name, **_run([*prefix, apt, "install", "-y", row.get("package", name)],
                                                 timeout=1200)))
        elif item["kind"] == "python":
            row = packages.get(name, {})
            package = row.get("package", name)
            version = row.get("version")
            spec = f"{package}=={version}" if version else package
            actions.append(dict(name=name, **_run(
                [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", spec])))
        elif item["kind"] == "browser":
            package = browser.get("package", "patchright")
            version = browser.get("package_version")
            if item.get("status") in ("missing", "version_mismatch") and version:
                actions.append(dict(name=f"{package}-package", **_run(
                    [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                     f"{package}=={version}"])))
            install_args = browser.get("install_args") or ["-m", "patchright", "install", "chromium"]
            actions.append(dict(name=name, **_run([sys.executable, *install_args], timeout=1800)))

    after = check()
    return {"schema": SCHEMA, "mode": "install", "root": str(ROOT),
            "manifest": str(MANIFEST_PATH), "ok": after["ok"], "actions": actions,
            "check": after}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="read-only verification (default)")
    actions.add_argument("--install", action="store_true", help="install missing/mismatched items")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    report = install() if args.install else check()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for item in report.get("check", report)["items"]:
            print(f"{'OK ' if item['ok'] else 'MISS'} {item['name']:20} "
                  f"kind={item['kind']:7} status={item['status']} {item.get('path') or ''}")
        print(f"summary: {'ok' if report['ok'] else 'incomplete'} "
              f"(root={report['root']}, mode={report['mode']})")
        if report["mode"] == "install":
            for action in report.get("actions", []):
                print(f"[{action.get('name')}] rc={action.get('returncode')} "
                      f"{' '.join(action.get('argv', []))[:160]}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
