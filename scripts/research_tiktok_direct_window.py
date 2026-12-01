"""Read TikTok public comments through the site's own anonymous web comment list.

This is an independent route from the TikWM mirror: it uses the public
``www.tiktok.com/api/comment/list/`` endpoint with a fresh anonymous browser-like
User-Agent and no account. ``has_more=false`` is treated only as a hint; paging
stops on an empty batch or a stalled cursor. A short retry handles transient
timeouts only, never a captcha or identity change. Each raw page is hashed, no
Cookie, token, login state or browser profile is read, and complete=false.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-tiktok-direct-window-v1"
LIST = "https://www.tiktok.com/api/comment/list/"
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Referer": "https://www.tiktok.com/",
    "Accept-Language": "en-US,en;q=0.9",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str | None, timeout: int, retries: int) -> tuple[bytes | None, str | None]:
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    error = None
    for attempt in range(retries + 1):
        try:
            return opener.open(urllib.request.Request(url, headers=HEADERS), timeout=timeout).read(), None
        except Exception as exc:
            error = type(exc).__name__
            if attempt < retries:
                time.sleep(1.0 + attempt)
    return None, error


def build_result(video_id: str, rows: list[dict[str, Any]], receipts: list[dict[str, Any]],
                 hint: int | None, stop: str | None, proxy_used: bool) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "failed",
        "video_id": video_id,
        "route": "tiktok_web_comment_list",
        "total_hint": hint,
        "unique_comments": len({str(r.get("id") or "") for r in rows if r.get("id")}),
        "comments_returned": len(rows),
        "pages": len(receipts),
        "stop": stop,
        "proxy_used": proxy_used,
        "authentication": "none",
        "user_credentials_read": False,
        "cookies_read": False,
        "browser_profile_read": False,
        "captcha_solved": False,
        "complete": False,
        "receipts": receipts,
        "comments": rows,
        "limitations": [
            "Cursor windows and has_more are hints only; an empty batch ends this anonymous run.",
            "Transient timeout retries do not bypass rate limits, captchas or identity checks.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True, help="numeric TikTok video id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None, help="optional anonymous http(s) proxy host:port")
    parser.add_argument("--pages", type=int, default=100)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args(argv)
    if not args.video_id.isdigit():
        parser.error("--video-id must be numeric")
    if args.proxy and not PROXY_RE.match(args.proxy):
        parser.error("--proxy must be http://host:port or https://host:port without credentials")
    if not 1 <= args.pages <= 200 or not 1 <= args.count <= 50:
        parser.error("--pages must be 1-200 and --count 1-50")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "tiktok-direct-window-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    cursor = 0
    hint: int | None = None
    stop: str | None = None
    for page in range(1, args.pages + 1):
        query = urllib.parse.urlencode({
            "aid": "1988", "app_language": "en", "app_name": "tiktok_web",
            "aweme_id": args.video_id, "count": args.count, "cursor": cursor,
            "os": "windows", "region": "ID", "screen_height": 768, "screen_width": 1366,
        })
        raw, error = fetch(LIST + "?" + query, args.proxy, args.timeout, args.retries)
        if raw is None:
            receipts.append({"page": page, "cursor": cursor, "status": "failed", "error": error})
            stop = "transport_error"
            break
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            receipts.append({"page": page, "cursor": cursor, "status": "failed",
                             "error": "invalid_json", "raw_sha256": hashlib.sha256(raw).hexdigest()})
            stop = "invalid_json"
            break
        batch = payload.get("comments") or []
        if isinstance(payload.get("total"), int):
            hint = payload["total"]
        added = 0
        for row in batch:
            cid = str(row.get("cid") or "")
            if not cid or cid in seen:
                continue
            seen.add(cid)
            added += 1
            rows.append({
                "id": cid,
                "text": row.get("text"),
                "author": (row.get("user") or {}).get("nickname"),
                "create_time": row.get("create_time"),
                "like_count": row.get("digg_count"),
                "reply_total": row.get("reply_comment_total"),
                "parent_id": str(row.get("reply_to_comment_id") or "") or None,
            })
        receipts.append({
            "page": page, "cursor": cursor, "rows": len(batch), "added": added,
            "unique": len(seen), "status_code": payload.get("status_code"),
            "has_more_hint": payload.get("has_more"), "next_cursor": payload.get("cursor"),
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
        })
        if not batch:
            stop = "empty_batch"
            break
        nxt = payload.get("cursor")
        if not isinstance(nxt, int) or nxt <= cursor:
            stop = "cursor_stalled"
            break
        cursor = nxt
        time.sleep(0.4)
    result = build_result(args.video_id, rows, receipts, hint, stop, bool(args.proxy))
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "unique_comments",
                                            "pages", "total_hint", "stop", "complete")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
