#!/usr/bin/env python3
"""Lightweight anonymous Reddit comment reader (Arctic Shift + PullPush).

Why a new adapter: the official ``.json`` route is 403, and the packaged Arctic
adapter is heavy enough to blow a 25s budget on one post.  Both public archives
answer in ~1-3s, so this adapter talks to them directly, pages by timestamp, and
merges by comment id.

Anonymous only: no OAuth, no cookies, no login.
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
import gzip
import hashlib
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
ARCTIC = "https://arctic-shift.photon-reddit.com/api/comments/search"
PULLPUSH = "https://api.pullpush.io/reddit/comment/search"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get(url: str, timeout: int, retries: int = 1) -> dict | None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": "application/json", "Accept-Encoding": "gzip"},
    )
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in enc or raw[:2] == b"\x1f\x8b":
                    try:
                        raw = gzip.decompress(raw)
                    except OSError:
                        pass
                return json.loads(raw.decode("utf-8", "replace"))
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, OSError, json.JSONDecodeError):
            if attempt < retries:
                time.sleep(0.5)
                continue
            return None
    return None


def post_id_of(url: str) -> str:
    parts = urllib.parse.urlsplit(url).path.split("/")
    if "comments" in parts:
        idx = parts.index("comments")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    return ""


def normalise(row: dict) -> dict:
    return {
        "id": str(row.get("id") or ""),
        "parent_id": str(row.get("parent_id") or "").replace("t1_", "").replace("t3_", "") or None,
        "author": row.get("author") or "",
        "text": (row.get("body") or "")[:3000],
        "score": row.get("score"),
        "created_utc": row.get("created_utc"),
        "subreddit": row.get("subreddit") or "",
    }


def run(args) -> int:
    post_id = args.post_id or post_id_of(args.url)
    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "schema": "research-reddit-light-v1",
        "retrieved_at": now(),
        "platform": "reddit",
        "post_id": post_id,
        "login_free": True,
        "items": [],
        "sources": [],
        "files": [],
        "limitations": [
            "Public archive snapshots, not the live Reddit tree.",
            "Deleted or never-archived comments stay out of scope.",
            "Merged by comment id across Arctic Shift and PullPush.",
        ],
        "complete": False,
    }
    if not post_id:
        receipt["error"] = {"code": "BAD_INPUT", "hint": "pass --url or --post-id"}
        _save(out, receipt)
        return _emit(receipt, 2)

    merged: dict[str, dict] = {}
    cursor = ""
    for page in range(args.pages):
        params = {"link_id": f"t3_{post_id}", "limit": str(args.limit), "sort": "asc"}
        if cursor:
            params["after"] = cursor
        payload = get(ARCTIC + "?" + urllib.parse.urlencode(params), args.timeout)
        if payload is None:
            receipt["sources"].append({"source": "arctic", "page": page, "status": "failed"})
            break
        rows = payload.get("data") or []
        new = 0
        for row in rows:
            item = normalise(row)
            if item["id"] and item["id"] not in merged:
                merged[item["id"]] = item
                new += 1
        last = rows[-1].get("created_utc") if rows else None
        receipt["sources"].append({"source": "arctic", "page": page, "rows": len(rows), "new": new})
        if not rows or new == 0 or not last:
            break
        cursor = str(last)

    pullpush_timeout = min(args.timeout, 8) if merged else args.timeout
    pullpush_retries = 0 if merged else 1
    payload = get(PULLPUSH + "?" + urllib.parse.urlencode(
        {"link_id": post_id, "size": str(min(args.limit, 100))}), pullpush_timeout, retries=pullpush_retries)
    if payload is not None:
        rows = payload.get("data") or []
        new = 0
        for row in rows:
            item = normalise(row)
            if item["id"] and item["id"] not in merged:
                merged[item["id"]] = item
                new += 1
        receipt["sources"].append({"source": "pullpush", "rows": len(rows), "new": new})
    else:
        receipt["sources"].append({"source": "pullpush", "status": "failed"})

    receipt["items"] = list(merged.values())
    receipt["status"] = "ok" if receipt["items"] else "empty"
    receipt["unique"] = len(merged)
    _save(out, receipt)
    return _emit(receipt, 0 if receipt["items"] else 2)


def _save(out: Path, receipt: dict) -> None:
    path = out / "result.json"
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "comments.json").write_text(
        json.dumps(receipt.get("items", []), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt.setdefault("files", []).append({"relative_path": "result.json",
                                            "bytes": path.stat().st_size,
                                            "sha256": sha256(path.read_bytes())})


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Lightweight anonymous Reddit comments via public archives.")
    p.add_argument("--url", default="")
    p.add_argument("--post-id", default="")
    p.add_argument("--pages", type=int, default=3)
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--timeout", type=int, default=12)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
