"""Safe, ZipSlip-checked, user-scoped archive extraction helper for research scripts."""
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


import os
import secrets
import shutil
import tempfile
import time
import zipfile
from pathlib import Path


def user_cache_dir(name: str) -> Path:
    """Return a user-scoped cache directory (never shared world-writable /tmp)."""
    safe_name = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in name).strip("._") or "cache"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("USERPROFILE") or tempfile.gettempdir()
        root = Path(base) / "deep-research-loop" / "cache"
    else:
        xdg = os.environ.get("XDG_CACHE_HOME")
        root = (Path(xdg).expanduser() if xdg else Path.home() / ".cache") / "deep-research-loop"
    target = root / safe_name
    target.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(root, 0o700)
            os.chmod(target, 0o700)
        except OSError:
            pass
    return target


def validate_zip_members(archive: zipfile.ZipFile, destination: Path) -> None:
    """Reject ZipSlip / absolute path / drive-letter members before extraction."""
    root = destination.resolve()
    for info in archive.infolist():
        name = info.filename
        if name.startswith(("/", "\\")) or ":" in name.split("/")[0]:
            raise ValueError(f"unsafe_zip_member:{name}")
        target = (root / name).resolve()
        if target != root and root not in target.parents:
            raise ValueError(f"unsafe_zip_member:{name}")


def safe_extract_zip(archive_path: Path | str, destination: Path | str,
                     ready_marker: str | None = None) -> Path:
    """Validate and extract a ZIP archive safely into destination with simple lock coordination."""
    archive_path = Path(archive_path)
    dest = Path(destination).resolve()
    marker = (dest / ready_marker) if ready_marker else None
    if marker is not None and marker.exists():
        return dest

    dest.mkdir(parents=True, exist_ok=True)
    lock_path = dest.with_name(dest.name + ".extract.lock")
    deadline = time.monotonic() + 60.0
    fd = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
            break
        except FileExistsError:
            if marker is not None and marker.exists():
                return dest
            # Break stale lock older than 120s
            try:
                if time.time() - lock_path.stat().st_mtime > 120:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                pass
            if time.monotonic() >= deadline:
                break
            time.sleep(0.1)

    try:
        if marker is not None and marker.exists():
            return dest
        stage = dest.with_name(f"{dest.name}.stage.{os.getpid()}.{secrets.token_hex(4)}")
        stage.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(archive_path) as zf:
                validate_zip_members(zf, stage)
                zf.extractall(stage)
            # Merge extracted files into destination
            for item in stage.iterdir():
                dst_item = dest / item.name
                if item.is_dir():
                    shutil.copytree(item, dst_item, dirs_exist_ok=True)
                else:
                    dst_item.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dst_item)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
            lock_path.unlink(missing_ok=True)
    return dest
