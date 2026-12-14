"""Email -> public profile via Gravatar, without disclosing the address.

Why this exists alongside `email <addr>` (holehe):
  holehe's cost is that one run sends the address to ~123 third parties.
  Gravatar only ever receives the MD5 hash, so the address itself never leaves this machine.

Measured 2026-11-29 with no key:
    torvalds@linux-foundation.org -> 200, displayName/preferredUsername = "reallylinustorvalds"
    test@gmail.com                -> 404 (no profile)

Also probed and excluded:
    emailrep.io  429 "the unauthenticated API is currently disabled. please use an API key"
    hibp         401 "Access denied due to missing hibp-api-key"
"""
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
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-gravatar-email-v1"
UA = "Mozilla/5.0 (compatible; agent-wholly-reach/0.3)"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def md5_of(email: str) -> str:
    return hashlib.md5(email.strip().lower().encode()).hexdigest()


def fetch(url: str, proxy: str, timeout: int) -> tuple[int | None, str]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                   "Accept": "application/json"})
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(200).decode("utf-8", "replace")
    except Exception as e:
        return None, type(e).__name__


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--email", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "gravatar"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    digest = md5_of(args.email)
    avatar = f"https://gravatar.com/avatar/{digest}"
    rows: list[dict[str, Any]] = []
    note = ""
    status: int | None = None

    st, body = fetch(f"https://gravatar.com/{digest}.json", args.proxy, args.timeout)
    status = st
    if st == 200:
        try:
            data = json.loads(body)
        except ValueError:
            data = {}
        entry = (data.get("entry") or [{}])
        entry = entry[0] if isinstance(entry, list) and entry else (entry or {})
        if isinstance(entry, dict) and entry:
            rows.append({
                "id": f"gravatar:{digest[:16]}",
                "kind": "profile",
                "hash": digest,
                "display_name": entry.get("displayName") or "",
                "username": entry.get("preferredUsername") or "",
                "about": str(entry.get("aboutMe") or "")[:400],
                "location": entry.get("currentLocation") or "",
                "urls": [u.get("value") for u in (entry.get("urls") or [])
                         if isinstance(u, dict) and u.get("value")],
                "avatar_url": avatar,
                "profile_url": f"https://gravatar.com/{entry.get('preferredUsername') or digest}",
            })
        else:
            note = "200 but the entry is empty"
    elif st == 404:
        note = "no Gravatar profile for this address"
    elif st is None:
        note = f"network error: {body}"
    else:
        note = f"HTTP {st}: {body[:100]}"

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "email_md5": digest,
        "http_status": status,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else ("NOT_FOUND" if status == 404 else "EMPTY"),
        "note": note,
        "authentication": "none: Gravatar's public JSON profile endpoint needs no key",
        "cookies_read": False,
        "privacy": ("only the MD5 of the address is sent; the address itself never leaves "
                    "this machine, unlike the holehe route which contacts ~123 sites"),
        "limitations": [
            "404 means no Gravatar account — it does NOT mean the address is unused elsewhere.",
            "Only users who registered with Gravatar are visible.",
            "emailrep.io and HIBP both refuse unauthenticated requests as of 2026-11-29.",
        ],
    }
    (out / "gravatar-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "http_status", "rows_returned", "note")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
