"""Lightweight on-disk result cache for deterministic AWR entry points.

Design:
- Key = sha256(command args normalized), so `search "x" --sources a,b` is one key.
- Stored as JSON under <skill>/assets/cache/<entry>/<key>.json (or AWR_CACHE_DIR).
- TTL default 900s; expired entries are treated as a miss and refreshed.
- Never touches live-receipts/ or any adapter output; it only stores the *already
  emitted* envelope, so `complete=false` semantics stay identical.
- Pure stdlib; disabled with AWR_NO_CACHE=1 or --no-cache.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

DEFAULT_TTL = 900


def cache_root() -> Path:
    env = os.environ.get("AWR_CACHE_DIR")
    if env:
        return Path(env).expanduser()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "agent-wholly-reach" / "cache"
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg).expanduser() / "agent-wholly-reach"
    return Path.home() / ".cache" / "agent-wholly-reach"


# Bump when the cached envelope schema changes, so stale entries from an older
# plugin version can never be served (their key won't match). This keeps the JSON
# schema deterministic across upgrades for agents.
CACHE_SCHEMA_VERSION = 3


def _source_fingerprint() -> str:
    """Fingerprint of the code that produces cacheable envelopes.

    Manual version bumps are not enough: an envelope-shaped fix (a corrected field, a
    better reason code) shipped without touching CACHE_SCHEMA_VERSION, and `read` kept
    serving the pre-fix envelope from cache -- the fix looked like it had done nothing.
    Hashing the producer's own bytes makes any edit invalidate its cached results.
    """
    try:
        here = Path(__file__).resolve().parent
        digest = hashlib.sha256()
        for name in ("cli.py", "result_cache.py"):
            path = here / name
            if path.is_file():
                digest.update(path.read_bytes())
        return digest.hexdigest()[:16]
    except Exception:  # noqa: BLE001
        return "unknown"


SOURCE_FINGERPRINT = _source_fingerprint()


def make_key(entry: str, parts: list[Any]) -> str:
    norm = json.dumps([CACHE_SCHEMA_VERSION, SOURCE_FINGERPRINT, entry, *parts],
                      sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def enabled() -> bool:
    return os.environ.get("AWR_NO_CACHE", "").strip() not in ("1", "true", "yes")


def get(entry: str, parts: list[Any], ttl: int = DEFAULT_TTL) -> dict | None:
    """Return cached envelope dict, or None on miss/expiry/corruption."""
    if not enabled():
        return None
    path = cache_root() / entry / (make_key(entry, parts) + ".json")
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if time.time() - payload.get("_cached_at", 0) > ttl:
        return None
    data = payload.get("data")
    return data if isinstance(data, dict) else None


def put(entry: str, parts: list[Any], data: dict) -> str:
    """Store an envelope; best-effort — cache failures never break the command."""
    if not enabled():
        return ""
    path = cache_root() / entry / (make_key(entry, parts) + ".json")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.{os.urandom(4).hex()}.tmp")
        try:
            tmp.write_text(
                json.dumps({"_cached_at": time.time(), "data": data},
                           ensure_ascii=False, default=str),
                encoding="utf-8",
            )
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return str(path)
    except Exception:
        return ""


def stats(entry: str | None = None) -> dict:
    root = cache_root()
    base = root / entry if entry else root
    files = [p for p in base.rglob("*.json")] if base.is_dir() else []
    total = sum(p.stat().st_size for p in files)
    return {"entries": len(files), "bytes": total, "root": str(root)}
