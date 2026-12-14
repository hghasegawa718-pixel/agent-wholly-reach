"""Anonymous Instagram comment replies through IgWatcher's public widget API.

The site's own logged-out widget issues a short-lived public page token and
signs its same-origin reads. This adapter uses that token in memory, returns
bounded public comments and child replies, and never uses a user login,
cookie, browser profile, CAPTCHA or Turnstile pass. Counts are hints.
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
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-instagram-igwatcher-replies-v1"
BASE = "https://igwatcher.com"
WIDGET = BASE + "/instagram-comment-viewer/"
WIDGET_PATH = "/instagram-comment-viewer/"
POST_FULL_PATH = "/api/post-full"
COMMENTS_PATH = "/wp-json/igw/v1/comments"
REPLIES_PATH = "/api/comment-replies"
JS_VERSION = 483
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def shortcode(value: str) -> str:
    text = (value or "").strip()
    match = re.search(r"instagram\.com/(?:p|reel|reels)/([A-Za-z0-9_-]+)", text)
    candidate = match.group(1) if match else text
    if not re.fullmatch(r"[A-Za-z0-9_-]{5,30}", candidate):
        raise ValueError("instagram_shortcode_required")
    return candidate


def canonical(path: str) -> str:
    parts = urlsplit(path)
    params = sorted(parse_qsl(parts.query, keep_blank_values=True))
    return parts.path + "?" + urlencode(params)


def signature(page_token: str, path: str, timestamp_ms: str) -> str:
    payload = page_token + "\n" + timestamp_ms + "\n" + canonical(path)
    value = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"v=1;j={JS_VERSION};t={timestamp_ms};p={page_token};s={value}"


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str, dict[str, str] | None], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(path: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
        request = Request(BASE + path,
                          headers={"User-Agent": USER_AGENT, **(headers or {})},
                          method="GET")
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def json_fetch(fetch: Callable[[str, dict[str, str] | None], tuple[int, str]],
               token: str, path: str) -> tuple[int, dict[str, Any] | None]:
    stamp = str(int(time.time() * 1000))
    headers = {"Accept": "application/json", "Referer": WIDGET,
               "X-IGW-Sig": signature(token, path, stamp),
               "X-IGW-TS": "e=noload"}
    status, text = fetch(path, headers)
    try:
        payload = json.loads(text) if text else None
    except ValueError:
        payload = None
    return status, payload if isinstance(payload, dict) else None


def normalize_comment(row: dict[str, Any], medium: str) -> dict[str, Any]:
    user = row.get("user") or {}
    if not isinstance(user, dict):
        user = {}
    return {
        "id": str(row.get("pk") or row.get("id") or "") or None,
        "parent_id": str(row.get("parent_id") or "") or None,
        "body": row.get("text") or None,
        "author": row.get("username") or user.get("username") or None,
        "created_at": row.get("created_at") or row.get("taken_at_timestamp"),
        "reply_count_hint": row.get("reply_count") if medium == "top" else None,
        "like_count": row.get("like_count"),
        "medium": medium,
    }


def get_page_token(fetch: Callable[[str, dict[str, str] | None], tuple[int, str]]) -> str | None:
    status, html = fetch(WIDGET_PATH, {})
    if status != 200:
        return None
    match = re.search(r'data-igw-pt="([^"]+)"', html)
    return match.group(1) if match else None


def crawl(args: argparse.Namespace,
          fetch: Callable[[str, dict[str, str] | None], tuple[int, str]]) -> dict[str, Any]:
    token = get_page_token(fetch)
    if not token:
        return {"status": "failed", "error": "page_token_missing", "top": [], "replies": []}
    code = shortcode(args.url)
    kind = "reel" if "/reel" in (args.url or "") else "p"
    post_path = POST_FULL_PATH + "?" + urlencode({"code": code, "kind": kind})
    status, post = json_fetch(fetch, token, post_path)
    if status != 200 or not post or post.get("status") != "success":
        return {"status": "failed", "error": f"post_full_http_{status}", "top": [], "replies": []}
    data = post.get("data") or {}
    medium_id = str(data.get("id") or "")
    if not medium_id:
        return {"status": "failed", "error": "media_id_missing", "top": [], "replies": []}

    top: list[dict[str, Any]] = []
    seen_top: set[str] = set()
    cursor = ""
    top_receipts: list[dict[str, Any]] = []
    stop = "cursor_exhausted"
    for page in range(1, max(1, args.pages) + 1):
        params = {"media_id": medium_id}
        if cursor:
            params["maxId"] = cursor
        path = COMMENTS_PATH + "?" + urlencode(params)
        status, payload = json_fetch(fetch, token, path)
        if status != 200 or not payload:
            stop = f"http_{status}_page_{page}"
            break
        rows = payload.get("data") if isinstance(payload.get("data"), list) else []
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = normalize_comment(row, "top")
            if not item["id"] or item["id"] in seen_top:
                continue
            seen_top.add(item["id"])
            top.append(item)
        note = payload.get("note")
        next_cursor = str(payload.get("nextMaxId") or "")
        top_receipts.append({"page": page, "rows": len(rows), "unique": len(top),
                             "note": note, "has_more": bool(payload.get("has_more")),
                             "cursor_advanced": bool(next_cursor and next_cursor != cursor)})
        if not rows or not next_cursor or next_cursor == cursor or note in {"comments_unavailable", "comments_gated"}:
            stop = note or ("empty" if not rows else "cursor_stuck")
            break
        cursor = next_cursor
        if page < args.pages:
            time.sleep(max(0.0, args.pause_seconds))

    roots = [row for row in top if int(row.get("reply_count_hint") or 0) > 0][:max(0, args.max_reply_roots)]
    replies: list[dict[str, Any]] = []
    reply_receipts: list[dict[str, Any]] = []
    for root in roots:
        reply_cursor = ""
        seen_reply: set[str] = set()
        for page in range(1, max(1, args.reply_pages) + 1):
            params = {"media_id": medium_id, "comment_id": root["id"]}
            if reply_cursor:
                params["maxId"] = reply_cursor
            path = REPLIES_PATH + "?" + urlencode(params)
            status, payload = json_fetch(fetch, token, path)
            if status != 200 or not payload:
                reply_receipts.append({"root": root["id"], "page": page, "http": status,
                                       "stop": f"http_{status}"})
                break
            rows = payload.get("data") if isinstance(payload.get("data"), list) else []
            fresh = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                item = normalize_comment(row, "reply")
                item["parent_id"] = root["id"]
                if not item["id"] or item["id"] in seen_reply:
                    continue
                seen_reply.add(item["id"])
                replies.append(item)
                fresh += 1
            note = payload.get("note")
            next_cursor = str(payload.get("nextMaxId") or "")
            reply_receipts.append({"root": root["id"], "page": page, "rows": len(rows),
                                   "fresh": fresh, "note": note,
                                   "has_more": bool(payload.get("has_more")),
                                   "reply_count_hint": root.get("reply_count_hint")})
            if not rows or not next_cursor or next_cursor == reply_cursor or note == "replies_unavailable":
                break
            reply_cursor = next_cursor
            if page < args.reply_pages:
                time.sleep(max(0.0, args.pause_seconds))

    return {"status": "ok" if top else "failed", "stop": stop, "top": top, "replies": replies,
            "top_receipts": top_receipts, "reply_receipts": reply_receipts,
            "media_id": medium_id, "shortcode": code,
            "comment_count_hint": data.get("comment_count")}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "instagram-igwatcher-replies-result.json"
    if not args.send:
        return {"schema": SCHEMA, "status": "planned", "network_calls": 0,
                "note": "Add --send to perform one anonymous public read."}
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    try:
        result = crawl(args, make_fetch(args.proxy, args.timeout))
    except ValueError as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": result["status"],
        "service": "igwatcher_public_widget", "service_base": BASE,
        "error": result.get("error"), "stop_reason": result.get("stop"),
        "url": args.url, "shortcode": result.get("shortcode"),
        "media_id": result.get("media_id"),
        "comment_count_hint": result.get("comment_count_hint"),
        "comments": result.get("top") or [],
        "comments_returned": len(result.get("top") or []),
        "replies": result.get("replies") or [],
        "replies_returned": len(result.get("replies") or []),
        "top_receipts": result.get("top_receipts") or [],
        "reply_receipts": result.get("reply_receipts") or [],
        "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "anonymous public widget sample; counts are hints only"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False, "captcha_solved": False,
                                "turnstile_pass_requested": False,
                                "public_page_token_persisted": False,
                                "request_signature_persisted": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--pages", type=int, default=12)
    parser.add_argument("--max-reply-roots", type=int, default=60)
    parser.add_argument("--reply-pages", type=int, default=10)
    parser.add_argument("--pause-seconds", type=float, default=1.2)
    parser.add_argument("--send", action="store_true")
    payload = run(parser.parse_args())
    print(json.dumps({k: v for k, v in payload.items()
                      if k not in ("comments", "replies", "top_receipts", "reply_receipts")},
                     ensure_ascii=True))


if __name__ == "__main__":
    main()
