"""Read TikTok public comment replies through the site's anonymous reply endpoint.

The reply endpoint's has_more flag can be 0 while a cursor still points at more
replies. This adapter follows the cursor until a batch is empty, stalls, or
contains no new node ids. It only reads public web replies: no login, user
cookie, token, browser profile, CAPTCHA bypass, or identity/IP rotation. Raw
pages and SHA-256 receipts stay with the result; counts are hints and the
result remains complete=false.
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
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-tiktok-direct-replies-v1"
REPLY = "https://www.tiktok.com/api/comment/list/reply/"
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Referer": "https://www.tiktok.com/",
    "Accept-Language": "en-US,en;q=0.9",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, proxy: str | None, timeout: int) -> bytes:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    return build_opener(*handlers).open(Request(url, headers=HEADERS), timeout=timeout).read()


def load_roots(path: Path, max_roots: int) -> tuple[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    video = str(data.get("video_id") or "")
    roots = [row for row in (data.get("comments") or [])
             if isinstance(row, dict) and str(row.get("id") or "")
             and (row.get("reply_total") or 0) > 0]
    if not video or not roots:
        raise ValueError("root receipt must contain video_id and roots with reply_total>0")
    return video, roots[:max_roots]


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "tiktok-direct-replies-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    video, roots = load_roots(Path(args.roots).resolve(), args.max_roots)
    nodes: dict[str, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    failed = 0
    last_total_by_root: dict[str, int] = {}
    for index, root in enumerate(roots):
        root_id = str(root["id"])
        cursor = 0
        for page in range(args.max_pages):
            query = urlencode({"aid": 1988, "aweme_id": video,
                               "comment_id": root_id, "cursor": cursor,
                               "count": 20})
            url = REPLY + "?" + query
            try:
                raw = fetch(url, args.proxy, args.timeout)
                data = json.loads(raw.decode("utf-8", "replace"))
            except Exception as exc:
                failed += 1
                receipts.append({"root_id": root_id, "page": page,
                                 "status": "failed", "error": type(exc).__name__})
                break
            name = f"reply-{index:03d}-{root_id}-p{page}.json"
            (out / name).write_bytes(raw)
            batch = data.get("comments") or []
            if isinstance(data.get("total"), int):
                last_total_by_root[root_id] = data["total"]
            fresh = 0
            for row in batch:
                if not isinstance(row, dict):
                    continue
                rid = str(row.get("cid") or "")
                if not rid or rid in nodes:
                    continue
                fresh += 1
                nodes[rid] = {
                    "id": rid,
                    "root_id": root_id,
                    "parent_id": str(row.get("reply_id") or root_id),
                    "reply_to_reply_id": str(row.get("reply_to_reply_id") or ""),
                    "text": row.get("text"),
                    "create_time": row.get("create_time"),
                    "like_count": row.get("digg_count"),
                    "author": ((row.get("user") or {}).get("nickname")
                               if isinstance(row.get("user"), dict) else None),
                }
            nxt = data.get("cursor")
            receipts.append({
                "root_id": root_id, "page": page, "status": "ok",
                "rows": len(batch), "fresh": fresh,
                "cursor": cursor, "next_cursor": nxt,
                "has_more_flag": data.get("has_more"),
                "endpoint_total_hint": data.get("total"),
                "sha256": sha256(raw), "raw_file": name,
            })
            if not batch or fresh == 0 or not isinstance(nxt, int) or nxt == cursor:
                break
            cursor = nxt
            if args.delay:
                time.sleep(args.delay)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if nodes else "failed",
        "roots_source": str(args.roots), "video_id": video,
        "route": "tiktok_web_comment_list_reply",
        "roots_targeted": len(roots),
        "root_reply_total_hint": sum(int(r.get("reply_total") or 0) for r in roots),
        "endpoint_last_total_hint_sum": sum(last_total_by_root.values()),
        "unique_replies": len(nodes), "replies_returned": len(nodes),
        "pages": len(receipts), "failed_requests": failed,
        "stop": "empty_or_no_new_nodes",
        "proxy_used": bool(args.proxy),
        "authentication": "none", "user_credentials_read": False,
        "cookies_read": False, "browser_profile_read": False,
        "captcha_solved": False, "complete": False,
        "receipts": receipts, "replies": list(nodes.values()),
        "limitations": [
            "has_more=0 is not a terminal condition; cursors are followed to empty or no-new-node batches.",
            "Only roots from the supplied TikTok root receipt are expanded; deeper reply-to-reply chains remain bounded samples.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("status", "roots_targeted", "unique_replies",
                                              "pages", "failed_requests", "complete")},
                     ensure_ascii=True))
    return 0 if nodes else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roots", required=True, help="TikTok root-comment receipt JSON")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-roots", type=int, default=50)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--proxy", help="credential-free http(s)://host:port proxy")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--delay", type=float, default=0.2)
    args = parser.parse_args()
    if not 1 <= args.max_roots <= 500 or not 1 <= args.max_pages <= 100:
        raise SystemExit("bounds out of range")
    if args.proxy and not PROXY_RE.match(args.proxy):
        raise SystemExit("proxy must be credential-free http(s)://host:port")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
