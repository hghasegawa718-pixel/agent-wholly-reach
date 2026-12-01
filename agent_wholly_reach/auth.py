"""Opt-in authorized session store.

Purpose
-------
Many platforms gate full comment/reply trees behind a login wall.  This module
lets the *user* explicitly hand the toolkit their own cookies/tokens so those
routes become usable as **authorized completion** (授权补全), never as anonymous
coverage.

Hard rules
----------
* Nothing is read automatically from a browser profile, keychain or cookie DB.
  Only the file named by ``AWR_AUTH_FILE`` (or the default config path) is read.
* Values are never printed, logged or embedded in receipts.  ``status()`` only
  reports presence and field names.
* The store is written with owner-only permissions where the platform allows it.
* Callers should label results produced with a session as ``authorized=True``
  and never count them toward anonymous coverage.

File shape (JSON)
-----------------
{
  "weibo":    {"cookie": "SUB=...; SUBP=...", "headers": {"Referer": "..."}},
  "xiaohongshu": {"cookie": "a1=...; web_session=..."},
  "x":        {"token": "<oauth2 bearer>"}
}
"""
from __future__ import annotations

import json
import os
import secrets
import stat
from pathlib import Path

KNOWN_PLATFORMS = (
    "weibo", "xiaohongshu", "instagram", "facebook", "x", "reddit", "tiktok",
    "wechat_channels", "wechat_mp", "zhihu", "bilibili", "douyin", "kuaishou",
    "tumblr", "youtube", "tieba", "douban", "qq_channel", "xianyu", "smzdm",
)


def auth_file() -> Path:
    """Resolve the explicit store path; never guesses a browser profile."""
    explicit = os.environ.get("AWR_AUTH_FILE")
    if explicit:
        return Path(explicit).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME")
    if base:
        root = Path(base).expanduser()
    elif os.name == "nt" and os.environ.get("APPDATA"):
        root = Path(os.environ["APPDATA"])
    else:
        root = Path.home() / ".config"
    return root / "agent-wholly-reach" / "auth.json"


def _read() -> dict:
    path = auth_file()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict) -> None:
    path = auth_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    try:
        tmp.write_text(payload, encoding="utf-8")
        try:
            os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def status() -> list[dict]:
    """Presence-only view; safe to print."""
    rows = []
    for platform, entry in sorted(_read().items()):
        if not isinstance(entry, dict):
            rows.append({"platform": platform, "present": False, "fields": []})
            continue
        rows.append({
            "platform": platform,
            "present": bool(entry.get("cookie") or entry.get("token") or entry.get("headers")),
            "fields": sorted(k for k in entry if k in ("cookie", "token", "headers")),
        })
    return rows


def get(platform: str) -> dict:
    """Return the raw entry for ``platform`` (may contain secrets; do not print)."""
    entry = _read().get(platform)
    return entry if isinstance(entry, dict) else {}


def set_platform(platform: str, cookie: str | None = None, token: str | None = None,
                 headers: dict | None = None) -> dict:
    data = _read()
    entry = data.get(platform) if isinstance(data.get(platform), dict) else {}
    if cookie is not None:
        entry["cookie"] = cookie
    if token is not None:
        entry["token"] = token
    if headers is not None:
        entry["headers"] = headers
    data[platform] = entry
    _write(data)
    return {"platform": platform, "fields": sorted(entry)}


def clear_platform(platform: str) -> dict:
    data = _read()
    existed = platform in data
    data.pop(platform, None)
    _write(data)
    return {"platform": platform, "removed": existed}


def clear_all() -> dict:
    path = auth_file()
    existed = path.is_file()
    if existed:
        path.unlink()
    return {"cleared": existed, "path": str(path)}


def env_for(platform: str) -> dict[str, str]:
    """Environment variables a child research script may consume.

    Scripts that support authorized sessions look for these names and must echo
    ``authorized=true`` in their receipt.  Values stay in-process.
    """
    entry = get(platform)
    env: dict[str, str] = {}
    if entry.get("cookie"):
        env["AWR_SESSION_COOKIE"] = str(entry["cookie"])
    if entry.get("token"):
        env["AWR_SESSION_TOKEN"] = str(entry["token"])
    if isinstance(entry.get("headers"), dict) and entry["headers"]:
        env["AWR_SESSION_HEADERS"] = json.dumps(entry["headers"], ensure_ascii=False)
    return env


def has(platform: str) -> bool:
    return bool(env_for(platform))
