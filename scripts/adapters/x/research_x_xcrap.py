"""Read a bounded public X sample through XCrap's keyless public API.

The adapter performs one ordinary HTTPS GET, saves the raw bytes, and records
hashes and rate-limit headers. It uses no account, cookie, token or browser
profile, never retries automatically, and never claims a full tree.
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
from pathlib import Path
from typing import Any

import requests

SCHEMA = "research-x-xcrap-v1"
BASE = "https://xcrap.cc"
ROUTES = {
    "search": "/v1/search",
    "replies": "/v1/replies",
    "user_tweets": "/v1/user/tweets",
    "thread": "/v1/thread",
    "tweet": "/v1/tweet",
}


def build_params(args: argparse.Namespace) -> dict[str, Any]:
    mode = args.mode
    if mode == "search":
        if not args.query:
            raise SystemExit("--query is required for search")
        params: dict[str, Any] = {"q": args.query, "feed": args.feed}
        if args.since:
            params["since"] = args.since
        if args.until:
            params["until"] = args.until
        if args.cursor:
            params["cursor"] = args.cursor
    elif mode in ("replies", "thread", "tweet"):
        if not args.url:
            raise SystemExit("--url is required for this mode")
        params = {"url": args.url}
        if mode == "replies":
            params["sort"] = args.sort
        if mode == "thread":
            params["max_tweets"] = max(1, min(100, args.max_tweets))
    elif mode == "user_tweets":
        if not args.handle:
            raise SystemExit("--handle is required for user_tweets")
        params = {
            "handle": args.handle.lstrip("@"),
            "count": max(1, min(100, args.count)),
            "exclude_replies": args.exclude_replies,
            "media_only": args.media_only,
        }
        if args.cursor:
            params["cursor"] = args.cursor
    else:
        raise SystemExit(f"unsupported mode: {mode}")
    return params


def project_tweet(row: Any) -> dict[str, Any]:
    if not isinstance(row, dict):
        return {}
    author = row.get("author") if isinstance(row.get("author"), dict) else {}
    metrics = row.get("metrics") if isinstance(row.get("metrics"), dict) else {}
    media = []
    for item in row.get("media") or []:
        if not isinstance(item, dict):
            continue
        media.append({
            "id": item.get("id"),
            "type": item.get("type"),
            "url": item.get("url"),
            "thumbnail_url": item.get("thumbnail_url"),
            "alt_text": item.get("alt_text"),
        })
    return {
        "id": row.get("id"), "url": row.get("url"), "text": row.get("text"),
        "lang": row.get("lang"), "created_at": row.get("created_at"),
        "created_timestamp": row.get("created_timestamp"),
        "author_handle": author.get("screen_name"), "author_name": author.get("name"),
        "author_protected": author.get("protected"),
        "metrics": {k: metrics.get(k) for k in ("likes", "retweets", "replies", "quotes", "views")},
        "media": media, "replying_to": row.get("replying_to"),
        "provider": row.get("provider"),
    }


def items_from(payload: dict[str, Any], mode: str) -> list[dict[str, Any]]:
    if mode == "replies":
        rows = payload.get("replies") or []
    elif mode == "tweet":
        rows = [payload]
    else:
        rows = payload.get("tweets") or []
    return [t for t in (project_tweet(row) for row in rows) if t]


def run(args: argparse.Namespace) -> int:
    params = build_params(args)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    response = requests.get(
        BASE + ROUTES[args.mode], params=params, timeout=args.timeout,
        headers={"Accept": "application/json"}, allow_redirects=True,
    )
    raw = response.content
    (out / "api-response.json").write_bytes(raw)
    payload: dict[str, Any] = {}
    parse_error = None
    try:
        decoded = json.loads(raw.decode("utf-8"))
        if isinstance(decoded, dict):
            payload = decoded
        else:
            parse_error = "non_object_response"
    except (ValueError, UnicodeDecodeError) as exc:
        parse_error = f"unparseable_response:{type(exc).__name__}"
    rate = {k.lower(): v for k, v in response.headers.items()
            if k.lower().startswith("ratelimit") or k.lower().startswith("x-ratelimit")}
    items = items_from(payload, args.mode)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "service": BASE, "route": ROUTES[args.mode], "mode": args.mode,
        "request_params": params, "http_status": response.status_code,
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "rate_limit_headers": rate, "parse_error": parse_error,
        "ok": response.status_code == 200 and not parse_error,
        "item_count": len(items), "next_cursor": payload.get("next_cursor"),
        "cursor_next_page_empty_in_live_test": (args.mode == "search" and bool(args.cursor)),
        "truncated": payload.get("truncated"), "items": items[:args.max_items],
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_used": False,
        "challenge_bypass": False, "automatic_retries": 0,
        "limitations": [
            "Third-party keyless public viewer; the data is not a first-party X attestation.",
            "One page per call; a bounded anonymous sample is never a full timeline or tree.",
            "Protected posts, following-only timelines and deleted posts are outside this route.",
            "Media URLs are recorded for the separate mandatory media reader; viewing is not done here.",
        ],
    }
    (out / f"x-xcrap-{args.mode}-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # The router consumes this stdout, so the items themselves must be on it; printing only
    # the envelope made a successful 20-tweet fetch look like an empty read.
    _stdout = {k: result[k] for k in
               ("schema", "mode", "http_status", "item_count", "sha256", "ok", "complete")}
    _stdout["items"] = result.get("items") or []
    print(json.dumps(_stdout, ensure_ascii=False))
    return 0 if result["ok"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=sorted(set(ROUTES) | {"auto"}), default="auto")
    # "auto" exists because the router can pass only one argument (--handle or --url),
    # so a call from `read` never carries --mode. With default="search" every such call
    # died with "--query is required for search".
    parser.add_argument("--query")
    parser.add_argument("--url")
    parser.add_argument("--handle")
    parser.add_argument("--feed", default="latest", choices=["latest", "top", "photos", "videos"])
    parser.add_argument("--sort", default="top", choices=["top", "recent"])
    parser.add_argument("--since")
    parser.add_argument("--until")
    parser.add_argument("--cursor")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--max-tweets", type=int, default=25)
    parser.add_argument("--exclude-replies", action="store_true", default=True)
    parser.add_argument("--media-only", action="store_true")
    parser.add_argument("--max-items", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    # The router can pass only one argument (--handle or --url), so a call arriving from
    # `read` never carries --mode. Infer it here, before run() branches on it.
    if getattr(args, "mode", "auto") == "auto":
        if getattr(args, "url", None):
            args.mode = "tweet"
        elif getattr(args, "handle", None):
            args.mode = "user_tweets"
        elif getattr(args, "query", None):
            args.mode = "search"
        else:
            print(json.dumps({"ok": False, "schema": "research-x-xcrap-v1",
                              "error": {"code": "BAD_INPUT",
                                        "hint": "pass --url, --handle or --query"}}))
            return 2
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())