"""Read a public X profile timeline from the site's anonymous syndication embed.

No login, user cookie, browser profile or token is used. The endpoint is the
regular public widget used by embedded timelines; it returns a bounded window
of full public posts with engagement counts. Coverage is never claimed complete.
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
from html import unescape
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-x-syndication-timeline-v1"
BASE = "https://syndication.twitter.com/srv/timeline-profile/screen-name/"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def screen_name(value: str) -> str:
    text = (value or "").strip()
    if "x.com/" in text or "twitter.com/" in text:
        text = re.split(r"(?:x|twitter)\.com/", text, maxsplit=1)[1]
        text = text.split("/", 1)[0].split("?", 1)[0]
    text = text.lstrip("@").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", text):
        raise ValueError("x_screen_name_required")
    return text


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(url: str) -> tuple[int, str]:
        try:
            with opener.open(Request(url, headers={"User-Agent": USER_AGENT}), timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def normalize(entry: dict[str, Any]) -> dict[str, Any] | None:
    if entry.get("type") != "tweet":
        return None
    tweet = ((entry.get("content") or {}).get("tweet") or {})
    identifier = tweet.get("id_str") or ""
    if not identifier:
        return None
    author = tweet.get("user") or {}
    permalink = tweet.get("permalink") or ""
    return {
        "id": identifier,
        "url": "https://x.com" + permalink if permalink.startswith("/") else permalink,
        "text": unescape(tweet.get("full_text") or tweet.get("text") or ""),
        "created_at": tweet.get("created_at"),
        "author_screen_name": author.get("screen_name"),
        "author_name": author.get("name"),
        "reply_count": tweet.get("reply_count"),
        "retweet_count": tweet.get("retweet_count"),
        "favorite_count": tweet.get("favorite_count"),
        "quote_count": tweet.get("quote_count"),
        "language": tweet.get("lang"),
        "in_reply_to_status_id": tweet.get("in_reply_to_status_id_str") or None,
        "conversation_id": tweet.get("conversation_id_str"),
        "media": [m.get("media_url_https") or m.get("media_url") for m in
                  ((tweet.get("entities") or {}).get("media") or [])],
    }


def parse_html(html: str) -> dict[str, Any]:
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
    if not match:
        return {"posts": [], "error": "next_data_missing"}
    try:
        data = json.loads(match.group(1))
    except ValueError:
        return {"posts": [], "error": "next_data_invalid_json"}
    page = (((data.get("props") or {}).get("pageProps")) or {})
    entries = ((page.get("timeline") or {}).get("entries")) or []
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in entries:
        post = normalize(entry)
        if post and post["id"] not in seen:
            seen.add(post["id"])
            posts.append(post)
    return {"posts": posts, "error": None, "latest_tweet_id": page.get("latest_tweet_id")}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "x-syndication-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    try:
        user = screen_name(args.screen_name)
    except ValueError as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}
    status, html = make_fetch(args.proxy, args.timeout)(BASE + user)
    if status != 200:
        result = {"status": "failed", "error": f"syndication_http_{status}", "posts": []}
    else:
        result = parse_html(html)
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "ok" if result.get("posts") else "failed",
        "screen_name": user, "source_url": BASE + user,
        "posts": result.get("posts") or [], "posts_returned": len(result.get("posts") or []),
        "latest_tweet_id": result.get("latest_tweet_id"),
        "error": result.get("error"), "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "syndication SSR exposes a bounded public profile window; no following feed"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen-name", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=40)
    parser.add_argument("--output-dir", required=True)
    print(json.dumps(run(parser.parse_args()), ensure_ascii=True))


if __name__ == "__main__":
    main()

