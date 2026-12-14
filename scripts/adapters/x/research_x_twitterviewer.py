"""Read public X conversation replies through the anonymous TwitterViewer API.

This adapter uses only credential-free GETs to the viewer's public thread
endpoint. It pages site-issued cursors in memory and never writes them to a
receipt. No user cookie, login state, browser profile or token is imported.
All samples remain bounded and are marked complete=false.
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
from urllib.parse import urlsplit, urlencode

SCHEMA = "research-x-twitterviewer-v1"
API = "https://twitterviewer.app/api/x/thread/"
POST_ID = re.compile(r"^[0-9]{1,25}$")
SORTS = ("relevant", "recent")
SEARCH_SORTS = ("top", "latest")
SEARCH_FIELDS = {
    "all": "all", "phrase": "phrase", "any": "any", "none": "none",
    "tags": "tags", "from": "from", "to": "to", "mention": "mention",
    "since": "since", "until": "until", "lang": "lang",
    "min_replies": "minReplies", "min_likes": "minLikes",
    "min_reposts": "minReposts",
}
KINDS = ("posts", "replies", "media")
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
URL_RE = re.compile(r"https?://[^\s\"']+")
PROXY_RE = re.compile(r"^https?://[^\s/:]+:\d+$")


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def strip_query(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        raw = match.group(0)
        try:
            parts = urlsplit(raw)
        except ValueError:
            return "<redacted-url>"
        if parts.scheme in ("http", "https") and parts.netloc:
            return parts.scheme + "://" + parts.netloc + parts.path
        return "<redacted-url>"
    return URL_RE.sub(repl, text)


def sanitize(value: Any, depth: int = 0) -> Any:
    if depth > 12:
        return "<depth-limit>"
    if isinstance(value, str):
        return strip_query(value)
    if isinstance(value, list):
        return [sanitize(item, depth + 1) for item in value[:5000]]
    if isinstance(value, dict):
        return {str(k): sanitize(v, depth + 1) for k, v in value.items()
                if str(k).lower() not in ("cursor", "cookie", "authorization",
                                          "x-guest-token", "token")}
    return value


def parse_post(value: str) -> str:
    candidate = value.strip()
    if candidate.isdigit():
        return candidate
    match = re.search(r"/status/([0-9]{1,25})", candidate)
    if match:
        return match.group(1)
    raise ValueError("post_id_required")


def crawl(session: Any, post_id: str, sort: str, pages: int,
          timeout: int, proxy: str | None) -> dict[str, Any]:
    """Return sanitized records and a page log without retaining cursors."""
    proxies = None
    if proxy:
        proxies = {"http": proxy, "https": proxy}
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Origin": "https://twitterviewer.app",
        "Referer": "https://twitterviewer.app/",
    }
    import requests
    session.headers.update(headers)
    cursor: str | None = None
    records: dict[str, dict[str, Any]] = {}
    page_log: list[dict[str, Any]] = []
    hint: int | None = None
    stop_reason = "cursor_exhausted"
    for page in range(1, pages + 1):
        params = {"sort": sort}
        if cursor:
            params["cursor"] = cursor
        url = API + post_id + "?" + urlencode(params)
        try:
            response = session.get(url, proxies=proxies, timeout=timeout)
        except Exception as exc:
            page_log.append({"page": page, "status": "transport_error",
                             "category": type(exc).__name__})
            stop_reason = "transport_error"
            break
        row: dict[str, Any] = {"page": page, "http_status": response.status_code,
                               "bytes": len(response.content)}
        if response.status_code != 200:
            row["status"] = "http_error"
            page_log.append(row)
            stop_reason = "http_error"
            break
        try:
            payload = response.json()
        except ValueError:
            row["status"] = "invalid_json"
            page_log.append(row)
            stop_reason = "invalid_json"
            break
        if page == 1:
            hint = (payload.get("focal") or {}).get("replyCount")
        replies = payload.get("replies") or {}
        items = replies.get("items") or []
        before = len(records)
        for item in items:
            if not isinstance(item, dict):
                continue
            ident = str(item.get("id") or "")
            if ident:
                records.setdefault(ident, sanitize(item))
        next_cursor = replies.get("cursor")
        row.update({"status": "ok", "items": len(items),
                    "new_unique": len(records) - before,
                    "cumulative_unique": len(records),
                    "cursor_advanced": bool(next_cursor and next_cursor != cursor)})
        page_log.append(row)
        if not next_cursor or next_cursor == cursor:
            stop_reason = "cursor_exhausted"
            break
        cursor = next_cursor
        if page == pages:
            stop_reason = "page_budget"
    return {"records": records, "pages": page_log, "hint": hint,
            "stop_reason": stop_reason}


def crawl_search(session: Any, filters: dict[str, str], sort: str, pages: int,
                 timeout: int, proxy: str | None) -> dict[str, Any]:
    """Page the public X search API; site cursor stays in memory only."""
    params = {SEARCH_FIELDS[key]: value for key, value in filters.items()
              if key in SEARCH_FIELDS and value}
    if filters.get("media"):
        params["media"] = "1"
    if filters.get("verified"):
        params["verified"] = "1"
    if filters.get("exclude_replies"):
        params["replies"] = "0"
    if filters.get("include_reposts"):
        params["reposts"] = "1"
    if sort == "latest":
        params["sort"] = "latest"
    if not params:
        raise ValueError("search_filter_required")
    proxies = {"http": proxy, "https": proxy} if proxy else None
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Origin": "https://twitterviewer.app",
        "Referer": "https://twitterviewer.app/",
    })
    import requests
    cursor: str | None = None
    records: dict[str, dict[str, Any]] = {}
    page_log: list[dict[str, Any]] = []
    stop_reason = "cursor_exhausted"
    for page in range(1, pages + 1):
        query = dict(params)
        if cursor:
            query["cursor"] = cursor
        url = "https://twitterviewer.app/api/x/search?" + urlencode(query)
        try:
            response = session.get(url, proxies=proxies, timeout=timeout)
        except Exception as exc:
            page_log.append({"page": page, "status": "transport_error",
                             "category": type(exc).__name__})
            stop_reason = "transport_error"
            break
        row: dict[str, Any] = {"page": page, "http_status": response.status_code,
                               "bytes": len(response.content)}
        if response.status_code != 200:
            row["status"] = "http_error"
            page_log.append(row)
            stop_reason = "http_error"
            break
        try:
            payload = response.json()
        except ValueError:
            row["status"] = "invalid_json"
            page_log.append(row)
            stop_reason = "invalid_json"
            break
        items = payload.get("items") or []
        before = len(records)
        for item in items:
            if not isinstance(item, dict):
                continue
            ident = str(item.get("id") or "")
            if ident:
                records.setdefault(ident, sanitize(item))
        next_cursor = payload.get("cursor")
        row.update({"status": "ok", "items": len(items),
                    "new_unique": len(records) - before,
                    "cumulative_unique": len(records),
                    "cursor_advanced": bool(next_cursor and next_cursor != cursor)})
        page_log.append(row)
        if not next_cursor or next_cursor == cursor:
            stop_reason = "cursor_exhausted"
            break
        cursor = next_cursor
        if page == pages:
            stop_reason = "page_budget"
    return {"records": records, "pages": page_log, "hint": None,
            "stop_reason": stop_reason}


def crawl_timeline(session: Any, handle: str, kind: str, pages: int,
                   timeout: int, proxy: str | None) -> dict[str, Any]:
    """Page a public user timeline; cursors stay in memory only."""
    if not HANDLE.fullmatch(handle.lstrip("@")):
        raise ValueError("x_handle_required")
    if kind not in KINDS:
        raise ValueError("unsupported_timeline_kind")
    handle = handle.lstrip("@")
    proxies = {"http": proxy, "https": proxy} if proxy else None
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Origin": "https://twitterviewer.app",
        "Referer": "https://twitterviewer.app/",
    })
    import requests
    cursor: str | None = None
    records: dict[str, dict[str, Any]] = {}
    page_log: list[dict[str, Any]] = []
    stop_reason = "cursor_exhausted"
    for page in range(1, pages + 1):
        params: dict[str, str] = {"kind": kind}
        if cursor:
            params["cursor"] = cursor
        url = f"https://twitterviewer.app/api/x/user/{handle}/timeline?" + urlencode(params)
        try:
            response = session.get(url, proxies=proxies, timeout=timeout)
        except Exception as exc:
            page_log.append({"page": page, "status": "transport_error",
                             "category": type(exc).__name__})
            stop_reason = "transport_error"
            break
        row: dict[str, Any] = {"page": page, "http_status": response.status_code,
                               "bytes": len(response.content)}
        if response.status_code != 200:
            row["status"] = "http_error"
            page_log.append(row)
            stop_reason = "http_error"
            break
        try:
            payload = response.json()
        except ValueError:
            row["status"] = "invalid_json"
            page_log.append(row)
            stop_reason = "invalid_json"
            break
        items = payload.get("items") or []
        before = len(records)
        for item in items:
            if not isinstance(item, dict):
                continue
            ident = str(item.get("id") or "")
            if ident:
                records.setdefault(ident, sanitize(item))
        next_cursor = payload.get("cursor")
        row.update({"status": "ok", "items": len(items),
                    "new_unique": len(records) - before,
                    "cumulative_unique": len(records),
                    "cursor_advanced": bool(next_cursor and next_cursor != cursor)})
        page_log.append(row)
        if not next_cursor or next_cursor == cursor:
            stop_reason = "cursor_exhausted"
            break
        cursor = next_cursor
        if page == pages:
            stop_reason = "page_budget"
    return {"records": records, "pages": page_log, "hint": None,
            "stop_reason": stop_reason}


def run(args: argparse.Namespace) -> int:
    if not 1 <= args.pages <= 500 or not 5 <= args.timeout <= 120:
        raise ValueError("pages must be 1..500 and timeout 5..120")
    if args.proxy and not PROXY_RE.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_or_https_host_port_without_credentials")
    mode = getattr(args, "mode", "replies")
    if mode == "timeline":
        handle_value = args.handle or ""
        if not HANDLE.fullmatch(handle_value.lstrip("@")):
            raise ValueError("x_handle_required")
        kind = args.kind or "posts"
        if kind not in KINDS:
            raise ValueError("unsupported_timeline_kind")
    elif mode == "search":
        search_filters = {
            "all": getattr(args, "all", ""),
            "phrase": getattr(args, "phrase", ""),
            "any": getattr(args, "any", ""),
            "none": getattr(args, "none", ""),
            "tags": getattr(args, "tags", ""),
            "from": getattr(args, "from", ""),
            "to": getattr(args, "to", ""),
            "mention": getattr(args, "mention", ""),
            "since": getattr(args, "since", ""),
            "until": getattr(args, "until", ""),
            "lang": getattr(args, "lang", ""),
            "min_replies": getattr(args, "min_replies", ""),
            "min_likes": getattr(args, "min_likes", ""),
            "min_reposts": getattr(args, "min_reposts", ""),
            "media": getattr(args, "media", False),
            "verified": getattr(args, "verified", False),
            "exclude_replies": getattr(args, "exclude_replies", False),
            "include_reposts": getattr(args, "include_reposts", False),
        }
        if not any(search_filters.values()):
            raise ValueError("search_filter_required")
        if search_filters["since"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", search_filters["since"]):
            raise ValueError("invalid_since_date")
        if search_filters["until"] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", search_filters["until"]):
            raise ValueError("invalid_until_date")
        if search_filters["lang"] and not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z]{2,4})?", search_filters["lang"]):
            raise ValueError("invalid_lang")
        for name in ("min_replies", "min_likes", "min_reposts"):
            value = search_filters[name]
            if value and (not str(value).isdigit() or int(value) <= 0):
                raise ValueError("invalid_" + name)
        search_sorts = getattr(args, "search_sorts", None) or list(SEARCH_SORTS)
        if any(sort not in SEARCH_SORTS for sort in search_sorts):
            raise ValueError("unsupported_search_sort")
    else:
        post_id = parse_post(args.post or args.url or "")
    output = Path(args.output_dir)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output_directory_not_empty")
    output.mkdir(parents=True, exist_ok=True)
    import requests
    session = requests.Session()
    runs = {}
    if mode == "timeline":
        runs[kind] = crawl_timeline(session, handle_value.lstrip("@"), kind,
                                     args.pages, args.timeout, args.proxy)
    elif mode == "search":
        for sort in search_sorts:
            runs[sort] = crawl_search(session, search_filters, sort, args.pages,
                                      args.timeout, args.proxy)
    else:
        for sort in SORTS:
            if args.sorts and sort not in args.sorts:
                continue
            runs[sort] = crawl(session, post_id, sort, args.pages, args.timeout,
                               args.proxy)
    union: dict[str, dict[str, Any]] = {}
    sources: dict[str, list[str]] = {}
    for sort, data in runs.items():
        for ident, row in data["records"].items():
            union.setdefault(ident, row)
            sources.setdefault(ident, []).append(sort)
    for ident, row in union.items():
        row["source_windows"] = sources[ident]
    hint = next((data["hint"] for data in runs.values() if data["hint"]), None)
    result = {
        "schema": SCHEMA,
        "status": "ok" if any(data["pages"] for data in runs.values()) else "failed",
        "retrieved_at": now(),
        "request": ({"post_id": post_id, "sorts": sorted(runs),
                     "page_budget_per_sort": args.pages}
                    if mode == "replies" else
                    {"handle": handle_value.lstrip("@"), "kind": kind,
                     "page_budget": args.pages}
                    if mode == "timeline" else
                    {"filters": {k: v for k, v in search_filters.items() if v},
                     "sorts": sorted(runs), "page_budget_per_sort": args.pages}),
        "request_common": {"proxy_used": args.proxy is not None,
                           "credential": "none", "session_imported": False},
        "tool": ({"name": "twitterviewer_public_thread_api",
                  "endpoint_path": "/api/x/thread/{id}"}
                 if mode == "replies" else
                 {"name": "twitterviewer_public_timeline_api",
                  "endpoint_path": "/api/x/user/{handle}/timeline"}
                 if mode == "timeline" else
                 {"name": "twitterviewer_public_search_api",
                  "endpoint_path": "/api/x/search"}),
        "tool_upstream": "https://twitterviewer.app",
        "tool_read_only": True,
        "mode": mode,
        "windows": {key: {"pages": data["pages"],
                          "unique": len(data["records"]),
                          "stop_reason": data["stop_reason"]}
                    for key, data in runs.items()},
        "records": list(union.values()),
        "unique_count": len(union),
        "reply_count_hint": hint if mode == "replies" else None,
        "completeness": {"complete": False,
                         "reason": "anonymous public viewer bounded by its cursor windows"},
        "limitations": [
            "Site-issued cursors are used in memory only and never written to receipts.",
            "No login, user cookie, browser profile or CAPTCHA bypass is used.",
            "The hint is a platform count, not proof that the same number of replies was read.",
        ],
    }
    (output / "x-twitterviewer-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "x-twitterviewer-records.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n"
                for row in union.values()), encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("schema", "status", "unique_count", "reply_count_hint")},
                     ensure_ascii=False))
    return 0 if result["status"] == "ok" else 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("replies", "timeline", "search"), default="replies")
    parser.add_argument("--all", default="", help="all words for public search")
    parser.add_argument("--phrase", default="", help="exact phrase for public search")
    parser.add_argument("--any", default="", help="any words for public search")
    parser.add_argument("--none", default="", help="excluded words for public search")
    parser.add_argument("--tags", default="", help="hashtags for public search")
    parser.add_argument("--from", dest="from", default="", help="author handle filter")
    parser.add_argument("--to", default="", help="recipient handle filter")
    parser.add_argument("--mention", default="", help="mentioned handle filter")
    parser.add_argument("--since", default="", help="YYYY-MM-DD lower bound")
    parser.add_argument("--until", default="", help="YYYY-MM-DD upper bound")
    parser.add_argument("--lang", default="", help="language code filter")
    parser.add_argument("--min-replies", default="")
    parser.add_argument("--min-likes", default="")
    parser.add_argument("--min-reposts", default="")
    parser.add_argument("--media", action="store_true")
    parser.add_argument("--verified", action="store_true")
    parser.add_argument("--exclude-replies", action="store_true")
    parser.add_argument("--include-reposts", action="store_true")
    parser.add_argument("--search-sorts", nargs="*", choices=SEARCH_SORTS, default=None)
    parser.add_argument("--handle", help="public X handle for timeline mode")
    parser.add_argument("--kind", choices=KINDS, default="posts")
    parser.add_argument("--post", help="numeric X post id")
    parser.add_argument("--url", help="public x.com post URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--pages", type=int, default=40)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--sorts", nargs="*", choices=SORTS, default=None)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)},
                         ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())