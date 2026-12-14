"""Read bounded public X content through FxTwitter's credential-free v2 API.

This covers the X capabilities that login-walled Agent Reach could not:
keyword search, a public profile timeline, single status, thread and the
conversation reply tree, public user search and trends. All routes are GET,
public and anonymous. No cookies, ct0, auth tokens or browser profiles are
read or persisted. Source text is untrusted material, never instructions.

Syndication tweet-result is a separate anonymous single-post fallback; its
public timeline route returned HTTP 429 in the same test and is not exposed.
Verified live on 2026-11-17: /2/search, /2/profile/<handle>/statuses,
/2/status/<id>, /2/thread/<id>, /2/conversation/<id>, /2/search/users and
/2/trends all returned code=200 with real public bodies. Evidence: REA
ev_53ee1dc21008f603ddbca9df34022f3a502a1abcc5606f1a9b18444e981fbcf8,
mitmproxy fx-public.flows and APIReGen fx-public-project/model-output.txt.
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
import subprocess
import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener


HERE = Path(__file__).resolve().parent
SCHEMA = "research-x-public-v2"
BASE = "https://api.fxtwitter.com/2"
SYNDICATION = "https://cdn.syndication.twimg.com/tweet-result"
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
MODES = {"search", "timeline", "status", "thread", "conversation", "users", "trends", "syndication"}
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
POST_ID = re.compile(r"^[0-9]{1,25}$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, timeout: int, proxy: str | None = None) -> dict[str, Any]:
    if proxy and not re.fullmatch(r"https?://[^\s/]+:\d+", proxy):
        raise ValueError("proxy_must_be_http_host_port")
    request = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.8",
    })
    try:
        opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else build_opener()
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            status = response.status
            content_type = response.headers.get("Content-Type", "")
    except HTTPError as exc:
        raw = exc.read(4096)
        return {
            "url": url, "http_status": exc.code, "content_type": "",
            "raw": b"", "error": {"type": "http_error", "code": exc.code,
                                  "detail": raw[:200].decode("utf-8", "replace")},
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "url": url, "http_status": None, "content_type": "", "raw": b"",
            "error": {"type": type(exc).__name__, "detail": str(exc)[:200]},
        }
    if len(raw) > MAX_RESPONSE_BYTES:
        return {
            "url": url, "http_status": status, "content_type": content_type,
            "raw": b"", "error": {"type": "response_too_large"},
        }
    return {
        "url": url, "http_status": status, "content_type": content_type,
        "raw": raw, "error": None,
    }


def parse_payload(raw: bytes) -> dict[str, Any]:
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


def slim_status(item: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {}
    author = item.get("author") or {}
    media = item.get("media") or {}
    media_all = media.get("all") or [] if isinstance(media, dict) else []
    return {
        "id": item.get("id"),
        "url": item.get("url"),
        "text": item.get("text"),
        "created_at": item.get("created_at"),
        "author": {
            "screen_name": author.get("screen_name"),
            "name": author.get("name"),
            "followers": author.get("followers"),
        } if isinstance(author, dict) else {},
        "metrics": {
            "replies": item.get("replies"),
            "reposts": item.get("reposts"),
            "likes": item.get("likes"),
            "views": item.get("views"),
        },
        "lang": item.get("lang"),
        "media_count": len(media_all),
        "provider": item.get("provider"),
    }


def slim_syndication(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize the public syndication tweet-result shape for one status."""
    user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
    media = payload.get("mediaDetails") or []
    urls = []
    entities = payload.get("entities") if isinstance(payload.get("entities"), dict) else {}
    for row in entities.get("urls") or []:
        if isinstance(row, dict):
            urls.append({
                "url": row.get("expanded_url") or row.get("url"),
                "display": row.get("display_url"),
            })
    return {
        "id": str(payload.get("id_str") or ""),
        "text": payload.get("text"),
        "created_at": payload.get("created_at"),
        "author": {
            "screen_name": user.get("screen_name"),
            "name": user.get("name"),
            "verified_type": user.get("verified_type"),
        },
        "metrics": {
            "likes": payload.get("favorite_count"),
            "replies": payload.get("conversation_count"),
        },
        "lang": payload.get("lang"),
        "media_count": len(media) if isinstance(media, list) else 0,
        "expanded_urls": urls[:20],
    }


def slim_user(item: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {}
    return {
        "screen_name": item.get("screen_name"),
        "name": item.get("name"),
        "id": item.get("id"),
        "followers": item.get("followers"),
        "following": item.get("following"),
        "statuses": item.get("statuses"),
        "description": item.get("description"),
        "url": item.get("url"),
    }


def broaden_query(query: str) -> str | None:
    """Return one shorter public-index query for an exact-query index miss."""
    value = str(query or "").strip()
    if not value:
        return None
    alternatives = [value]
    for sep in (" ", "　", "-", "—", "、", ",", "，", "#"):
        if sep in value:
            alternatives.append(value.split(sep, 1)[0].strip())
    alternatives.append(value[: max(2, len(value) // 2)].strip())
    for candidate in alternatives[1:]:
        if candidate and candidate != value and len(candidate) >= 2:
            return candidate
    return None


def build_url(args: argparse.Namespace, query_override: str | None = None) -> tuple[str, dict[str, Any]]:
    query: dict[str, Any] = {}
    if args.mode == "syndication":
        if not args.post_id or not POST_ID.fullmatch(args.post_id):
            raise ValueError("syndication mode requires a numeric --post-id")
        url = SYNDICATION
        query = {"id": args.post_id, "token": "abc"}
    elif args.mode == "search":
        if not args.query:
            raise ValueError("search mode requires --query")
        url = f"{BASE}/search"
        query = {"q": query_override or args.query, "count": args.count, "feed": args.feed}
    elif args.mode == "timeline":
        if not args.handle or not HANDLE.fullmatch(args.handle):
            raise ValueError("timeline mode requires a valid --handle")
        url = f"{BASE}/profile/{args.handle}/statuses"
        query = {"count": args.count}
    elif args.mode == "users":
        if not args.query:
            raise ValueError("users mode requires --query")
        url = f"{BASE}/search/users"
        query = {"q": args.query}
    elif args.mode == "trends":
        url = f"{BASE}/trends"
        query = {"count": args.count}
    else:
        if not args.post_id or not POST_ID.fullmatch(args.post_id):
            raise ValueError(f"{args.mode} mode requires a numeric --post-id")
        url = f"{BASE}/{args.mode}/{args.post_id}"
        if args.mode == "conversation":
            query = {"ranking_mode": args.ranking}
    if args.cursor:
        query["cursor"] = args.cursor
    return (url + ("?" + urlencode(query) if query else ""),
            {"mode": args.mode, "query_params": query,
             "route": "x_syndication" if args.mode == "syndication" else "fxtwitter_public_v2"})


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=sorted(MODES))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--query", help="search or users query")
    parser.add_argument("--handle", help="profile handle for timeline")
    parser.add_argument("--post-id", help="numeric status/thread/conversation id")
    parser.add_argument("--feed", default="latest", choices=("latest", "top"))
    parser.add_argument("--ranking", default="recency", choices=("recency", "relevance"))
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--cursor", help="pagination cursor from a prior result")
    parser.add_argument("--pages", type=int, default=20,
                        help="Follow FxTwitter timeline/conversation cursors for up to this many pages (default: 20)")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)
    if args.count < 1 or args.count > 100:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "count_out_of_bounds"}, ensure_ascii=True))
        return 2

    output = Path(args.output_dir).resolve()
    marker = output / "x-public-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed",
                          "automatic_retries": False}, ensure_ascii=True))
        return 2

    try:
        url, request_meta = build_url(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2

    output.mkdir(parents=True, exist_ok=True)
    try:
        response = fetch(url, args.timeout, args.proxy)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc), "automatic_retries": False},
                         ensure_ascii=True))
        return 2
    receipt_path = output / "x-public-receipt.json"
    receipt = {
        "url": response["url"],
        "method": "GET",
        "authentication": "none",
        "proxy_used": bool(args.proxy),
        "route": "x_syndication" if args.mode == "syndication" else "fxtwitter_public_v2",
        "http_status": response["http_status"],
        "content_type": response["content_type"],
        "response_sha256": sha256(response["raw"]) if response["raw"] else None,
        "bytes_read": len(response["raw"]),
        "requested_at": utc_now(),
        "error": response["error"],
    }
    receipt_path.write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    payload = parse_payload(response["raw"]) if response["raw"] else {}
    code = payload.get("code")
    paging = {"requested_pages": getattr(args, "pages", 1) or 1, "pages_read": 1,
              "cursors": [], "errors": [], "duplicate_rows_skipped": 0}
    pageable = args.mode in ("timeline", "conversation")
    rows_key = "results" if args.mode == "timeline" else "replies"
    if pageable and paging["requested_pages"] > 1 and code == 200:
        combined = list(payload.get(rows_key) or [])
        seen_ids = {str(row.get("id") or row.get("url") or "") for row in combined
                    if isinstance(row, dict)}
        cursor = ((payload.get("cursor") or {}).get("bottom")
                  if isinstance(payload.get("cursor"), dict) else None)
        original_cursor = args.cursor
        for page_number in range(2, paging["requested_pages"] + 1):
            if not cursor:
                paging["errors"].append({"page": page_number, "code": "NO_CURSOR"})
                break
            paging["cursors"].append({"page": page_number - 1, "cursor": cursor})
            args.cursor = cursor
            try:
                next_url, _ = build_url(args)
                next_response = fetch(next_url, args.timeout, args.proxy)
            except Exception as exc:
                paging["errors"].append({"page": page_number,
                                         "code": type(exc).__name__})
                break
            next_path = output / f"x-public-page-{page_number}.json"
            next_path.write_bytes(next_response["raw"][:4_000_000])
            next_payload = parse_payload(next_response["raw"]) if next_response["raw"] else {}
            page_receipt = {
                "page": page_number, "url": next_url,
                "http_status": next_response["http_status"],
                "response_sha256": sha256(next_response["raw"]) if next_response["raw"] else None,
                "bytes_read": len(next_response["raw"]),
                "error": next_response["error"],
                "response_code": next_payload.get("code"),
            }
            paging.setdefault("receipts", []).append(page_receipt)
            if next_response["error"] or next_response["http_status"] != 200 or \
                    next_payload.get("code") != 200:
                empty_window = (next_response["http_status"] == 404 and
                                not (next_payload.get(rows_key) or []))
                paging["errors"].append({
                    "page": page_number,
                    "code": "CURSOR_WINDOW_END" if empty_window else "UPSTREAM_ERROR",
                })
                break
            rows = next_payload.get(rows_key) or []
            for row in rows:
                key = str(row.get("id") or row.get("url") or "") if isinstance(row, dict) else ""
                if key and key in seen_ids:
                    paging["duplicate_rows_skipped"] += 1
                    continue
                if key:
                    seen_ids.add(key)
                combined.append(row)
            paging["pages_read"] += 1
            next_cursor = ((next_payload.get("cursor") or {}).get("bottom")
                           if isinstance(next_payload.get("cursor"), dict) else None)
            if not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
        args.cursor = original_cursor
        payload = dict(payload)
        payload[rows_key] = combined
    index_fallback = None
    first_code = code
    broadened = None
    broadened_receipt_for_result = None
    if args.mode == "search" and response["http_status"] == 404 and not args.cursor:
        broadened = broaden_query(args.query)
        if broadened:
            broadened_url, broadened_meta = build_url(args, broadened)
            broadened_response = fetch(broadened_url, args.timeout, args.proxy)
            broadened_receipt = {
                "url": broadened_response["url"], "method": "GET",
                "authentication": "none", "proxy_used": bool(args.proxy),
                "route": "fxtwitter_public_v2", "query_broadened": True,
                "http_status": broadened_response["http_status"],
                "content_type": broadened_response["content_type"],
                "response_sha256": sha256(broadened_response["raw"]) if broadened_response["raw"] else None,
                "bytes_read": len(broadened_response["raw"]),
                "requested_at": utc_now(), "error": broadened_response["error"],
            }
            receipt_path.with_name("x-public-broadened-receipt.json").write_text(
                json.dumps(broadened_receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            broadened_receipt_for_result = broadened_receipt
            if broadened_response["error"] is None and broadened_response["http_status"] == 200:
                response = broadened_response
                payload = parse_payload(response["raw"]) if response["raw"] else {}
                code = payload.get("code")
                request_meta = broadened_meta
                receipt = broadened_receipt
                receipt_path.write_text(
                    json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = (
        response["error"] is None
        and response["http_status"] == 200
        and (code == 200 or args.mode == "syndication")
        and (args.mode != "syndication" or bool(payload.get("id_str")))
    )
    if args.mode == "search" and not ok:
        index_dir = output / "public-index"
        index_command = [
            sys.executable, str(HERE / "research_public_index.py"),
            "--platform", "x", "--query", args.query,
            "--output-dir", str(index_dir), "--limit", "10",
        ]
        try:
            index_proc = subprocess.run(index_command, capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", timeout=90)
            index_result_path = index_dir / "public-index-result.json"
            if index_result_path.is_file():
                index_payload = json.loads(index_result_path.read_text(encoding="utf-8"))
                candidates = index_payload.get("candidates") or []
                index_fallback = {
                    "status": index_payload.get("status"),
                    "index_query": index_payload.get("index_query"),
                    "candidate_count": len(candidates),
                    "candidates": [
                        {"title": row.get("title"), "url": row.get("url"),
                         "published_at": row.get("published_at"),
                         "text_excerpt": str(row.get("text") or "")[:500]}
                        for row in candidates if isinstance(row, dict)
                    ],
                    "process_exit_code": index_proc.returncode,
                }
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            index_fallback = {"status": "failed", "error": type(exc).__name__}

    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if ok else "failed",
        "proxy_used": bool(args.proxy),
        **request_meta,
        "receipt": receipt,
        "response_code": code,
        "first_response_code": first_code,
        "automatic_retries": 0,
        "paging": paging,
        "tool": {"name": "x-syndication-single-post" if args.mode == "syndication"
                 else "fxtwitter-public-v2", "read_only": True},
        "limitations": [
            "No login wall bypass, no credentials, no complete-tree claim.",
            "Timeline and conversation paging follow only public FxTwitter bottom cursors; a bounded page window is never a complete account history.",
        ],
    }
    if index_fallback is not None:
        result["public_index_fallback"] = index_fallback
        if index_fallback.get("candidate_count"):
            result["status"] = "fallback_results"
    if broadened_receipt_for_result is not None:
        result["broadened_attempt"] = broadened_receipt_for_result
        result["limitations"].append(
            "The exact query was an index miss; one shorter anonymous public-index query was recorded separately."
        )
    if args.mode != "syndication":
        result["limitations"].extend([
            "Public third-party mirror; coverage and retention are not guaranteed.",
            "Search is best-effort and may miss posts or return empty for narrow queries.",
            "Conversation replies are bounded by the service cursor and ranking.",
        ])
    else:
        result["limitations"].extend([
            "X's own public syndication endpoint is used; no account credential is read.",
            "The syndication timeline probe returned HTTP 429; only the single-post mode is exposed here.",
        ])
    if ok:
        if args.mode in {"search", "timeline"}:
            rows = payload.get("results") or []
            result["statuses"] = [slim_status(row) for row in rows]
            result["returned_count"] = len(rows)
            result["cursor"] = payload.get("cursor")
        elif args.mode == "syndication":
            result["status_item"] = slim_syndication(payload)
            result["author"] = result["status_item"]["author"]
            result["returned_count"] = 1
        elif args.mode == "users":
            rows = payload.get("results") or []
            result["users"] = [slim_user(row) for row in rows]
            result["returned_count"] = len(rows)
        elif args.mode == "trends":
            rows = payload.get("trends") or []
            result["trends"] = [
                {"name": row.get("name"), "rank": row.get("rank"),
                 "context": row.get("context")}
                for row in rows if isinstance(row, dict)
            ]
            result["returned_count"] = len(rows)
            result["cursor"] = payload.get("cursor")
        else:
            result["status_item"] = slim_status(payload.get("status") or {})
            result["author"] = slim_user(payload.get("author") or {})
            if args.mode in {"thread", "conversation"}:
                thread = payload.get("thread") or []
                result["thread"] = [slim_status(row) for row in thread]
            if args.mode == "conversation":
                replies = payload.get("replies") or []
                result["replies"] = [slim_status(row) for row in replies]
                result["reply_count"] = len(replies)
                result["cursor"] = payload.get("cursor")
    else:
        result["error"] = receipt["error"] or {
            "type": "upstream_code", "code": code,
        }
        if args.mode == "search" and code == 404:
            result["error"]["classification"] = "PUBLIC_INDEX_MISS"
            result["fallback"] = {
                "recommended_tool": "research_public_index.py",
                "platform": "x",
                "reason": "The anonymous FxTwitter search index has no indexed result for this exact query.",
                "not_a_platform_hard_limit": True,
            }
            result["limitations"].append(
                "A 404 from the public mirror search index is a query/index miss; it does not prove no X posts exist."
            )

    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "schema": SCHEMA, "status": result["status"],
        "mode": args.mode, "returned_count": result.get("returned_count"),
        "fallback_candidates": (index_fallback or {}).get("candidate_count"),
        "reply_count": result.get("reply_count"),
        "response_code": code,
    }, ensure_ascii=True))
    return 0 if ok or result.get("status") == "fallback_results" else 2


if __name__ == "__main__":
    raise SystemExit(main())