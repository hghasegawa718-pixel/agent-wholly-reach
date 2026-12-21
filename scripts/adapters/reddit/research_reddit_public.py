"""Bounded, credential-free attempt at Reddit's ordinary public JSON endpoint.

A network-security challenge is recorded as a platform boundary rather than
solved. Host-provided visible page text and Agent Reach public index remain
the documented fallback routes.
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
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


SCHEMA = "research-reddit-public-v1"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.reddit.com/",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_url(value):
    parsed = urlsplit(str(value or "").strip())
    if parsed.scheme not in {"https", "http"}:
        raise ValueError("https_reddit_post_url_required")
    if parsed.hostname not in {"www.reddit.com", "old.reddit.com", "reddit.com"}:
        raise ValueError("reddit_host_required")
    if parsed.path.endswith(".json"):
        raise ValueError("ordinary_post_url_required")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 5 or parts[0] != "r" or parts[2] != "comments":
        raise ValueError("reddit_post_path_required")
    return f"https://www.reddit.com{parsed.path}"


def classify(status, text):
    low = text[:200_000].lower()
    if "js_challenge" in low or "blocked by network security" in low:
        return {"code": "NETWORK_SECURITY_CHALLENGE"}
    if status in (301, 302, 303, 307, 308):
        return {"code": "VISITOR_REDIRECT"}
    if status in (401, 403):
        return {"code": "PLATFORM_BLOCKED"}
    if status == 429:
        return {"code": "RATE_LIMITED"}
    if status != 200:
        return {"code": "UPSTREAM_ERROR"}
    return None


def normalize_comment(row, limit):
    data = row.get("data") if isinstance(row, dict) else None
    if not isinstance(data, dict):
        return None
    children = (((data.get("replies") or {}).get("data") or {}).get("children") or [])
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "parent_id": data.get("parent_id"),
        "link_id": data.get("link_id"),
        "author": data.get("author"),
        "text": data.get("body"),
        "created_utc": data.get("created_utc"),
        "score": data.get("score"),
        "depth": data.get("depth"),
        "replies": [
            item for item in (
                normalize_comment(child, max(0, limit - 1)) for child in children[:limit]
            ) if item
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100 or not 5 <= args.timeout <= 120:
        parser.error("limit must be 1-100 and timeout 5-120")
    output = Path(args.output_dir).resolve()
    marker = output / "reddit-public-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    try:
        url = canonical_url(args.url)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed", "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    api_url = (
        "https://www.reddit.com" + urlsplit(url).path + ".json?"
        + urlencode({"raw_json": 1})
    )
    raw = b""
    status = None
    try:
        opener = build_opener(NoRedirect)
        with opener.open(Request(api_url, headers=HEADERS), timeout=args.timeout) as response:
            status = response.status
            raw = response.read(6_000_001)
    except HTTPError as exc:
        status = exc.code
        raw = exc.read(6_000_001)
    except (URLError, TimeoutError, OSError) as exc:
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "url": url,
            "attempted_url": api_url,
            "error": {"code": "UPSTREAM_ERROR", "error_type": type(exc).__name__},
            "automatic_retries": 0,
            "fallback": "public_index_or_host_visible_text",
        }
        marker.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result, ensure_ascii=True))
        return 2
    raw_path = output / "reddit-public-raw.txt"
    raw_path.write_bytes(raw[:6_000_000])
    text = raw.decode("utf-8", "replace")
    problem = classify(status, text)
    item = None
    comments = []
    if problem is None:
        try:
            listings = json.loads(text)
        except json.JSONDecodeError:
            problem = {"code": "INVALID_UPSTREAM_RESPONSE"}
        else:
            if not isinstance(listings, list) or len(listings) < 2:
                problem = {"code": "INVALID_UPSTREAM_RESPONSE"}
            else:
                post_rows = (((listings[0].get("data") or {}).get("children")) or [])
                comment_rows = (((listings[1].get("data") or {}).get("children")) or [])
                post = post_rows[0].get("data") if post_rows else {}
                item = {
                    "id": post.get("id"),
                    "title": post.get("title"),
                    "author": post.get("author"),
                    "text": post.get("selftext"),
                    "created_utc": post.get("created_utc"),
                    "score": post.get("score"),
                    "num_comments": post.get("num_comments"),
                    "url": url,
                }
                comments = [
                    value for value in (
                        normalize_comment(row, 5) for row in comment_rows[:args.limit]
                    ) if value
                ]
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if problem is None else "blocked",
        "url": url,
        "attempted_url": api_url,
        "http_status": status,
        "item": item,
        "comments": comments,
        "comments_returned": len(comments),
        "error": problem,
        "automatic_retries": 0,
        "cookie_browser": None,
        "tool": {"name": "reddit-public-json", "read_only": True},
        "files": [{
            "relative_path": raw_path.name,
            "bytes": min(len(raw), 6_000_000),
            "sha256": file_sha256(raw_path),
        }],
        "fallback": "public_index_or_host_visible_text",
        "limitations": [
            "Only one JSON listing window is read; a complete reply tree is not claimed.",
            "Network-security challenges, redirects and rate limits stop this route immediately.",
            "No login, client token or challenge-solving attempt is performed.",
        ],
    }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if problem is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
