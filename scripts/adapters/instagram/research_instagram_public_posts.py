"""Anonymous Instagram public profile posts through IgWatcher's signed public API.

Uses only a site-issued anonymous page token issued to its own public widget.
No Instagram login, user cookie, browser profile, token value or human action is
used. The token and request signature live only in memory and are never saved.
Results are bounded public samples; comment trees are not claimed.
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
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-instagram-public-posts-v1"
BASE = "https://igwatcher.com"
WIDGET = BASE + "/instagram-comment-viewer/"
POSTS_PATH = "/wp-json/igw/v1/posts"
JS_VERSION = 483
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def username(value: str) -> str:
    text = (value or "").strip()
    if "instagram.com/" in text:
        parts = [p for p in text.split("instagram.com/", 1)[1].split("/") if p]
        text = parts[0].lstrip("@") if parts else ""
    text = text.lstrip("@").strip().lower()
    if not re.fullmatch(r"[a-z0-9._]{1,30}", text):
        raise ValueError("instagram_username_required")
    return text


def canonical(path: str) -> str:
    parts = urlsplit(path)
    params = sorted(parse_qsl(parts.query, keep_blank_values=True))
    return parts.path + "?" + urlencode(params)


def signature(page_token: str, path: str, timestamp_ms: str) -> str:
    payload = page_token + "\n" + timestamp_ms + "\n" + canonical(path)
    value = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"v=1;j={JS_VERSION};t={timestamp_ms};p={page_token};s={value}"


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str, dict[str, str]], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(url: str, headers: dict[str, str]) -> tuple[int, str]:
        request = Request(url, headers={"User-Agent": USER_AGENT, **headers}, method="GET")
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def normalize(item: dict[str, Any]) -> dict[str, Any]:
    shortcode = str(item.get("shortcode") or "").strip()
    return {
        "id": str(item.get("id") or "") or None,
        "shortcode": shortcode or None,
        "url": f"https://www.instagram.com/p/{shortcode}/" if shortcode else None,
        "caption": item.get("caption") or None,
        "taken_at": item.get("taken_at_timestamp"),
        "like_count": item.get("like_count"),
        "comment_count": item.get("comment_count"),
        "view_count": item.get("view_count"),
        "media_type": item.get("media_type"),
        "is_video": bool(item.get("is_video")),
        "video_url": item.get("video_url") or None,
        "image_url": item.get("image_url") or None,
        "carousel_count": item.get("carousel_count"),
        "location": item.get("location") or None,
    }


def crawl(user: str, limit: int, pages: int, fetch: Callable[[str, dict[str, str]], tuple[int, str]]) -> dict[str, Any]:
    status, html = fetch(WIDGET, {})
    if status != 200:
        return {"status": "failed", "error": f"widget_http_{status}", "posts": []}
    match = re.search(r'data-igw-pt="([^"]+)"', html)
    if not match:
        return {"status": "failed", "error": "page_token_missing", "posts": []}
    token = match.group(1)
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    cursor: str | None = None
    receipts: list[dict[str, Any]] = []
    error = None
    for page in range(1, max(1, pages) + 1):
        params = {"username": user, "limit": str(limit)}
        if cursor:
            params["maxId"] = cursor
        path = POSTS_PATH + "?" + urlencode(params)
        timestamp_ms = str(int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000))
        headers = {"X-IGW-Sig": signature(token, path, timestamp_ms), "Accept": "application/json",
                   "Referer": WIDGET}
        status, text = fetch(BASE + path, headers)
        if status != 200:
            error = f"posts_http_{status}"
            break
        try:
            payload = json.loads(text)
        except ValueError:
            error = "posts_invalid_json"
            break
        rows = payload.get("data") if isinstance(payload.get("data"), list) else []
        fresh = 0
        for row in rows:
            item = normalize(row)
            key = item.get("id") or item.get("shortcode")
            if not key or key in seen:
                continue
            seen.add(key)
            posts.append(item)
            fresh += 1
        next_cursor = payload.get("nextMaxId") or None
        receipts.append({"page": page, "rows": len(rows), "fresh": fresh,
                         "has_more": bool(payload.get("has_more")), "advanced": bool(next_cursor)})
        if not next_cursor or next_cursor == cursor or not rows:
            break
        cursor = str(next_cursor)
    return {"status": "ok" if posts else "failed", "error": error, "posts": posts,
            "pages_read": len(receipts), "page_receipts": receipts,
            "next_cursor_pending": cursor if receipts and receipts[-1].get("advanced") else None}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "instagram-public-posts-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    try:
        user = username(args.username)
    except ValueError as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}
    result = crawl(user, args.limit, args.pages, make_fetch(args.proxy, args.timeout))
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": result["status"],
        "service": "igwatcher_public_widget", "username": user,
        "posts": result["posts"], "posts_returned": len(result["posts"]),
        "pages_read": result["pages_read"], "page_receipts": result["page_receipts"],
        "next_cursor_pending": result.get("next_cursor_pending"),
        "error": result.get("error"), "proxy_used": bool(args.proxy),
        "pagination": {"complete": False, "reason": "anonymous public sample; site may cap the window"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "token_value_persisted": False, "browser_profile_used": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", required=True)
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output-dir", required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=True))


if __name__ == "__main__":
    main()

