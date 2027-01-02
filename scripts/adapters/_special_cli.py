"""Execution gate for the pinned, single-binary tamnd CLI adapters. No probes on import."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from agent_wholly_reach import portable_runtime as rt

VERSIONS = {"x": "0.5.0", "fb": "0.3.0", "tt": "0.2.1"}


class NativeCLI(NamedTuple):
    path: Path
    source: str
    version: str
    sha256: str
    commit: str | None


def _check_version(name: str, path: Path) -> None:
    # Only called AFTER native-format and operator-provided digest validation.
    # No inherited credentials, proxy settings, personal config/data directories or stdin.
    with tempfile.TemporaryDirectory(prefix="awr-cli-version-") as tmp:
        env = {k: tmp for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
                                 "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                 "TMP", "TEMP", "TMPDIR")}
        if os.name == "nt" and "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        try:
            result = subprocess.run([str(path), "--version"], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=5, check=False, cwd=tmp, env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f"{name}_cli_version_unverified") from exc
    if result.returncode or result.stdout.strip() != f"{name} version {VERSIONS[name]}".encode():
        raise ValueError(f"{name}_cli_version_mismatch")


def _bundled_manifest(path: Path):
    """Read the host-specific bundled manifest, falling back to manifest.json."""
    os_id, arch = rt.host()
    for candidate in (path.with_name(f"manifest-{os_id}-{arch}.json"),
                      path.with_name("manifest.json")):
        if candidate.is_file():
            try:
                return json.loads(candidate.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
    return None


def require_cli(name: str, root: Path) -> NativeCLI:
    """Resolve only when executing a validated request; not a planner/readiness check."""
    version = VERSIONS[name]
    source, argv = rt.resolve(name, root)
    if source == "restricted":
        raise ValueError(f"{name}_cli_unsupported_platform")
    if source not in ("bundled", "configured") or len(argv) != 1 or not Path(argv[0]).is_absolute():
        raise ValueError(f"{name}_cli_missing_or_untrusted")
    path = Path(argv[0])
    # Recheck the bytes being attributed to the receipt, not the discovery cache.
    commit = None
    try:
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                h.update(block)
        digest = h.hexdigest()
        if source == "configured":
            expected = os.getenv(f"AWR_{name.upper()}_CLI_SHA256", "").lower()
        elif name == "fb":
            manifest = _bundled_manifest(path)
            expected = (manifest or {}).get("binary_sha256") or "ce5fb5ab0538fcf206c48645d56863133fd1e105e5a82b6b98d4acaecc6909ce"
        else:
            manifest = _bundled_manifest(path)
            expected = manifest["binary_sha256"]
            commit = manifest["commit"]
            if manifest["version"] != version:
                raise ValueError("unexpected bundled version")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"{name}_cli_unverified_asset") from exc
    if digest != expected:
        raise ValueError(f"{name}_cli_digest_mismatch")
    if source == "configured":
        _check_version(name, path)
    return NativeCLI(path, source, version, digest, commit)
