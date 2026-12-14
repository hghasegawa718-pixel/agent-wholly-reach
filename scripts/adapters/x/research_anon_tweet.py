"""Anonymous X/Instagram public reads through anonTweet's public BFF API.

Modes: search, replies, list and ig. No login, cookie, token or browser profile
is used. Cursor pagination follows the service-provided nextCursor and results
are always bounded samples; complete=true is never claimed.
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
import json
import re
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-anon-tweet-v1"
BASE = "https://anon-tweet.chilfish.top"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def post_id(value: str) -> str:
    text = (value or "").strip()
    match = re.search(r"/(?:status|statuses)/(\d{8,25})", text)
    candidate = match.group(1) if match else text
    if not re.fullmatch(r"\d{8,25}", candidate):
        raise ValueError("x_post_id_required")
    return candidate


def shortcode(value: str) -> str:
    text = (value or "").strip()
    match = re.search(r"instagram\.com/(?:p|reel|reels)/([\w-]+)", text)
    candidate = match.group(1) if match else text
    if not re.fullmatch(r"[\w-]{5,30}", candidate):
        raise ValueError("instagram_shortcode_required")
    return candidate


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(path: str) -> tuple[int, str]:
        try:
            with opener.open(Request(BASE + path, headers={"User-Agent": USER_AGENT}), timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def normalize_tweet(tweet: dict[str, Any]) -> dict[str, Any]:
    user = tweet.get("user") or {}
    return {
        "id": tweet.get("id_str") or tweet.get("id"),
        "text": tweet.get("text") or tweet.get("full_text"),
        "url": tweet.get("url"),
        "created_at": tweet.get("created_at"),
        "lang": tweet.get("lang"),
        "author_screen_name": user.get("screen_name"),
        "author_name": user.get("name"),
        "in_reply_to": tweet.get("in_reply_to_status_id_str") or None,
        "quote_count": tweet.get("quote_count"),
        "reply_count": tweet.get("reply_count"),
        "retweet_count": tweet.get("retweet_count"),
        "favorite_count": tweet.get("favorite_count"),
    }


def crawl(mode: str, fetch: Callable[[str], tuple[int, str]], *, query: str = "",
          identifier: str = "", pages: int = 3, cursor: str | None = None) -> dict[str, Any]:
    base_path = ""
    params: dict[str, str] = {}
    if mode == "search":
        if not query.strip():
            return {"status": "failed", "error": "query_required", "items": []}
        base_path = "/api/tweet/search"
        params = {"q": query, "type": "latest", "count": "20"}
    elif mode == "replies":
        base_path = "/api/tweet/replies/" + identifier
    elif mode == "list":
        base_path = "/api/tweet/list/" + identifier
    elif mode == "ig":
        base_path = "/api/ig/get/" + identifier
    else:
        return {"status": "failed", "error": "unsupported_mode", "items": []}
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    receipts: list[dict[str, Any]] = []
    error = None
    next_cursor = cursor
    for page in range(1, max(1, pages) + 1):
        call_params = dict(params)
        if next_cursor and mode in ("search", "replies"):
            call_params["cursor"] = next_cursor
        path = base_path + ("?" + urlencode(call_params) if call_params else "")
        status, text = fetch(path)
        if status != 200:
            error = f"anon_tweet_http_{status}"
            break
        try:
            payload = json.loads(text)
        except ValueError:
            error = "anon_tweet_invalid_json"
            break
        if isinstance(payload, dict) and payload.get("error"):
            error = "anon_tweet_error:" + str(payload.get("error"))[:80]
            break
        rows = payload if isinstance(payload, list) else (payload.get("tweets") or [])
        fresh = 0
        for row in rows:
            item = normalize_tweet(row) if mode != "ig" else row
            key = str(item.get("id") or item.get("id_str") or item.get("shortcode") or json.dumps(item, sort_keys=True))
            if key in seen:
                continue
            seen.add(key)
            items.append(item)
            fresh += 1
        new_cursor = payload.get("nextCursor") if isinstance(payload, dict) else None
        receipts.append({"page": page, "rows": len(rows), "fresh": fresh,
                         "next_cursor": bool(new_cursor)})
        if not rows:
            next_cursor = None
            break
        if not new_cursor or new_cursor == next_cursor or mode in ("list", "ig"):
            next_cursor = new_cursor if new_cursor and new_cursor != next_cursor else None
            break
        next_cursor = str(new_cursor)
    return {"status": "ok" if items else "failed", "error": error, "items": items,
            "pages_read": len(receipts), "page_receipts": receipts,
            "next_cursor_pending": next_cursor}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "anon-tweet-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    identifier = ""
    try:
        if args.mode in ("replies", "list"):
            identifier = post_id(args.identifier or "")
        elif args.mode == "ig":
            identifier = shortcode(args.identifier or "")
    except ValueError as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}
    result = crawl(args.mode, make_fetch(args.proxy, args.timeout), query=args.query or "",
                   identifier=identifier, pages=args.pages, cursor=args.cursor)
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": result["status"],
        "service": "anonTweet_public_BFF", "mode": args.mode,
        "query": args.query or None, "identifier": identifier or None,
        "items": result["items"], "items_returned": len(result["items"]),
        "pages_read": result["pages_read"], "page_receipts": result["page_receipts"],
        "next_cursor_pending": result.get("next_cursor_pending"),
        "error": result.get("error"), "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "public third-party BFF window; limited paging and service availability"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("search", "replies", "list", "ig"))
    parser.add_argument("--query")
    parser.add_argument("--identifier")
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--cursor")
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output-dir", required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=True))


if __name__ == "__main__":
    main()
