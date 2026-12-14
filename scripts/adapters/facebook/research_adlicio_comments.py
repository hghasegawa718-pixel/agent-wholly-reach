"""Anonymous public comment samples from Adlicio's public tool API.

One POST to the site's own public BFF per call. No login, cookie, token, browser
profile or user account is used. The service itself caps the visible window;
hasMore and totalComments are hints, never proof of a complete tree.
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
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-adlicio-comments-v1"
BASE = "https://tryadlicio.com/api/tools/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"
TOOLS = {
    "instagram": "instagram-comment-viewer",
    "tiktok": "tiktok-comment-viewer",
    "youtube": "youtube-comment-viewer",
    "facebook": "facebook-comment-viewer",
    "reddit": "reddit-viewer",
    "x": "twitter-viewer",
}
URL_PATTERNS = {
    "instagram": r"instagram\.com/(?:p|reel)/[\w-]+",
    "tiktok": r"tiktok\.com/@?[^/\s]+/video/\d+",
    "youtube": r"(?:youtube\.com/watch\?v=|youtu\.be/)[\w-]{6,}",
    "facebook": r"facebook\.com/[^/\s]+/posts/\d+",
    "reddit": r"reddit\.com/r/[^/\s]+/comments/[\w]+",
    "x": r"(?:x|twitter)\.com/[^/\s]+/status/\d+",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def normalize_comment(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "body": row.get("body"),
        "author": row.get("author"),
        "score": row.get("score"),
        "created_at": row.get("createdAt"),
        "is_reply": bool(row.get("isReply")),
        "permalink": row.get("permalink"),
    }


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str, dict[str, Any]], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(path: str, payload: dict[str, Any]) -> tuple[int, str]:
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json",
                   "Accept": "application/json", "Origin": "https://tryadlicio.com",
                   "Referer": "https://tryadlicio.com/"}
        request = Request(BASE + path, data=json.dumps(payload).encode("utf-8"),
                          headers=headers, method="POST")
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def request(platform: str, url: str, fetch: Callable[[str, dict[str, Any]], tuple[int, str]]) -> dict[str, Any]:
    if platform not in TOOLS:
        return {"status": "failed", "error": "unsupported_platform", "comments": []}
    if not re.search(URL_PATTERNS[platform], url):
        return {"status": "failed", "error": "public_url_pattern_mismatch", "comments": []}
    status, text = fetch(TOOLS[platform], {"url": url})
    if status != 200:
        return {"status": "failed", "error": f"adlicio_http_{status}", "comments": []}
    try:
        payload = json.loads(text)
    except ValueError:
        return {"status": "failed", "error": "adlicio_invalid_json", "comments": []}
    if not payload.get("ok") or not isinstance(payload.get("result"), dict):
        return {"status": "failed", "error": "adlicio_service_error", "comments": []}
    result = payload["result"]
    rows = result.get("comments")
    if not isinstance(rows, list):
        return {"status": "failed", "error": "comments_absent", "comments": []}
    comments = [normalize_comment(row) for row in rows]
    return {
        "status": "ok" if comments else "failed", "comments": comments,
        "comments_returned": len(comments),
        "total_comments_hint": result.get("totalComments"),
        "has_more": bool(result.get("hasMore")),
        "service_title": result.get("title"),
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "adlicio-comments-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    result = request(args.platform, args.url, make_fetch(args.proxy, args.timeout))
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": result["status"],
        "service": "adlicio_public_tool_bff", "platform": args.platform, "url": args.url,
        "comments": result.get("comments") or [],
        "comments_returned": result.get("comments_returned", 0),
        "total_comments_hint": result.get("total_comments_hint"),
        "has_more": result.get("has_more"), "service_title": result.get("service_title"),
        "error": result.get("error"), "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "public service window; hasMore/totalComments are hints only"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", required=True, choices=tuple(TOOLS))
    parser.add_argument("--url", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--output-dir", required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=True))


if __name__ == "__main__":
    main()
