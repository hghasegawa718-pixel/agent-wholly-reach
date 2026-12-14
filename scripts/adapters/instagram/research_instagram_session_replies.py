#!/usr/bin/env python3
"""Instagram child comments with the user's own session (authorized completion).

Anonymous Instagram converges at ~2474-2484 root comments; child replies are a
hard login wall:

* every logged-out node has ``child_comment_count = null`` and no child edges,
* the REST child endpoint 302s to ``/accounts/login/`` nine times out of nine,
* four Relay doc ids return ``1675002 Unauthorized logged out query``.

With the user's own session cookie the same REST endpoint answers JSON.  This
adapter pages it per root comment, dedupes by comment id, and labels the receipt
``authorized=true``.  Session values are never written to disk.

Endpoint shape::

    GET https://www.instagram.com/api/v1/media/<media_id>/comments/<comment_id>/child_comments/
        ?can_support_threading=true&permalink_enabled=false&min_id=<cursor>
    headers: X-IG-App-ID: 936619743392459, Cookie, Referer
    response: {"child_comments": [...], "next_min_id": "..."} | {"status": "fail"}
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
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
APP_ID = "936619743392459"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def redact(text: str) -> str:
    return re.sub(r"(?i)\b(sessionid|csrftoken|ds_user_id|mid|ig_did)=([^;\s\"']+)", r"\1=***", text)


def fetch(url: str, cookie: str, timeout: int) -> tuple[int, dict | None, bytes]:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Cookie": cookie,
        "X-IG-App-ID": APP_ID,
        "Referer": "https://www.instagram.com/",
        "Accept": "*/*",
        "X-Requested-With": "XMLHttpRequest",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return resp.status, _json(body), body
    except urllib.error.HTTPError as exc:
        return exc.code, None, (exc.read() if hasattr(exc, "read") else b"")
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, None, b""


def _json(body: bytes) -> dict | None:
    try:
        return json.loads(body.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return None


def run(args) -> int:
    cookie = os.environ.get("AWR_SESSION_COOKIE", "")
    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "schema": "research-instagram-session-replies-v1",
        "retrieved_at": now(),
        "authorized": True,
        "platform": "instagram",
        "media_id": args.media_id,
        "root_comment_ids": args.root_comment or [],
        "items": [],
        "pages": [],
        "files": [],
        "limitations": [
            "Uses the user's own Instagram session; authorized completion, not anonymous coverage.",
            "The anonymous child endpoint is a login redirect; this route exists only because the user supplied a session.",
            "Private accounts and deleted comments stay out of scope even with a session.",
        ],
        "complete": False,
        "boundary_confirmed": False,
    }
    if not cookie:
        receipt["status"] = "need_authorization"
        receipt["error"] = {"code": "NEED_AUTHORIZATION",
                            "hint": "run `agent-wholly-reach auth set instagram --cookie \"sessionid=...\"`"}
        _save(out, receipt)
        return _emit(receipt, 2)
    if not args.root_comment:
        receipt["status"] = "need_input"
        receipt["error"] = {"code": "BAD_INPUT", "hint": "pass at least one --root-comment <id>"}
        _save(out, receipt)
        return _emit(receipt, 2)

    seen: set[str] = set()
    for root in args.root_comment:
        cursor = ""
        for page in range(args.pages_per_root):
            params = {"can_support_threading": "true", "permalink_enabled": "false"}
            if cursor:
                params["min_id"] = cursor
            url = (f"https://www.instagram.com/api/v1/media/{args.media_id}/comments/"
                   f"{root}/child_comments/?" + urllib.parse.urlencode(params))
            status, payload, body = fetch(url, cookie, args.timeout)
            name = f"root-{root}-page-{page:03d}.json"
            (out / name).write_bytes(body)
            receipt["files"].append({"relative_path": name, "bytes": len(body), "sha256": sha256(body)})
            if payload is None:
                receipt["pages"].append({"root": root, "page": page, "http": status,
                                         "rows": 0, "stop": "not_json_or_transport"})
                break
            if payload.get("status") == "fail":
                receipt["pages"].append({"root": root, "page": page, "http": status,
                                         "rows": 0, "stop": "SESSION_REJECTED",
                                         "message": redact(str(payload.get("message", "")))})
                receipt["error"] = {"code": "SESSION_INVALID"}
                break
            children = payload.get("child_comments") or []
            new = []
            for child in children:
                cid = str(child.get("pk") or child.get("id") or "")
                if cid and cid not in seen:
                    seen.add(cid)
                    new.append({
                        "id": cid, "parent_id": str(root),
                        "author": (child.get("user") or {}).get("username", ""),
                        "text": (child.get("text") or "")[:2000],
                        "created_at": child.get("created_at"),
                        "like_count": child.get("comment_like_count"),
                    })
            receipt["items"].extend(new)
            cursor = str(payload.get("next_min_id") or payload.get("next_max_id") or "")
            receipt["pages"].append({"root": root, "page": page, "http": status,
                                     "rows": len(new), "next_cursor_present": bool(cursor)})
            if not cursor or not new:
                break
            time.sleep(args.pause_seconds)
    receipt["status"] = "ok" if receipt["items"] else "empty"
    receipt["coverage"] = {"unique_children": len(seen), "roots": len(args.root_comment)}
    _save(out, receipt)
    return _emit(receipt, 0 if receipt["items"] else 2)


def _save(out: Path, receipt: dict) -> None:
    path = out / "result.json"
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "children.json").write_text(
        json.dumps(receipt["items"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt.setdefault("files", []).append({"relative_path": "result.json",
                                            "bytes": path.stat().st_size,
                                            "sha256": sha256(path.read_bytes())})


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Instagram child comments with the user's own session.")
    p.add_argument("--media-id", required=True)
    p.add_argument("--root-comment", action="append", default=[], metavar="ID")
    p.add_argument("--pages-per-root", type=int, default=10)
    p.add_argument("--pause-seconds", type=float, default=0.8)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
