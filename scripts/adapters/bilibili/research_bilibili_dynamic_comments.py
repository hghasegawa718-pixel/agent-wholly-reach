"""Read public comments on a Bilibili dynamic through the reply/main API.

Dynamics expose a numeric `comment_id`. Depending on the dynamic type the
public reply API binds that id to type=1 (video-like) or type=11 (dynamic
draw). This adapter tries the explicit type first, keeps raw pages with
SHA-256 receipts, follows the public next cursor, and never reads a cookie or
browser profile. The returned window is always marked incomplete.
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
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-dynamic-comments-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def get(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": "https://www.bilibili.com/",
        "Accept": "application/json"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"raw": response.read(20_000_001), "status": response.status}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None),
                "error": type(exc).__name__}


def page_url(oid: str, reply_type: int, cursor: int, mode: int) -> str:
    query = urllib.parse.urlencode({
        "type": reply_type, "oid": oid, "mode": mode,
        "next": cursor, "ps": 20})
    return "https://api.bilibili.com/x/v2/reply/main?" + query


def compact(row: dict[str, Any]) -> dict[str, Any]:
    member = row.get("member") or {}
    content = row.get("content") or {}
    children = [compact(child) for child in (row.get("replies") or [])]
    return {
        "rpid": str(row.get("rpid", "")),
        "text": content.get("message", ""),
        "author": member.get("uname", ""),
        "ctime": row.get("ctime"),
        "like": row.get("like"),
        "children": children,
    }


def collect(oid: str, reply_type: int, proxy: str | None, timeout: int,
            modes: list[int], max_pages: int,
            tried: set[int] | None = None) -> dict[str, Any]:
    tried = set(tried or ())
    tried.add(reply_type)
    roots: dict[str, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    hint: int | None = None
    used_type = reply_type
    for mode in modes:
        cursor = 0
        for page in range(max_pages):
            url = page_url(oid, used_type, cursor, mode)
            got = get(url, proxy, timeout)
            receipts.append({"endpoint": url, "status": got["status"],
                             "bytes": len(got["raw"]),
                             "sha256": hashlib.sha256(got["raw"]).hexdigest(),
                             "error": got.get("error")})
            try:
                body = json.loads(got["raw"].decode("utf-8", "replace"))
            except Exception:
                break
            if body.get("code") not in (0, None):
                break
            data = body.get("data") or {}
            for row in (data.get("replies") or []):
                item = compact(row)
                roots[item["rpid"]] = item
            for row in (data.get("top_replies") or []):
                item = compact(row)
                roots[item["rpid"]] = item
            cursor_obj = data.get("cursor") or {}
            if hint is None and isinstance(cursor_obj.get("all_count"), int):
                hint = cursor_obj["all_count"]
            next_cursor = cursor_obj.get("next")
            if cursor_obj.get("is_end") or not isinstance(next_cursor, int) or next_cursor == cursor:
                break
            cursor = next_cursor
        if roots:
            break
    if not roots:
        for candidate in (11, 1):
            if candidate not in tried:
                return collect(oid, candidate, proxy, timeout, modes,
                               max_pages, tried)
    child_count = sum(len(row["children"]) for row in roots.values())
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "comment_id": oid,
        "reply_type": used_type,
        "modes": modes,
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "comment_count_hint": hint,
        "roots_read": len(roots),
        "children_read": child_count,
        "comments": list(roots.values()),
        "receipts": receipts,
        "limitations": [
            "Public reply/main exposes a bounded anonymous window; all_count is a hint.",
            "No login, cookie, WBI signature or browser profile is used.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comment-id", required=True,
                        help="numeric comment_id from a public Bilibili dynamic")
    parser.add_argument("--reply-type", type=int, default=1)
    parser.add_argument("--modes", default="3,2")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    modes = [int(value) for value in args.modes.split(",") if value.strip()]
    result = collect(args.comment_id, args.reply_type, args.proxy,
                     args.timeout, modes, args.max_pages)
    (out / "bilibili-dynamic-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("schema", "comment_id", "reply_type", "roots_read",
                       "children_read", "comment_count_hint", "complete")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
