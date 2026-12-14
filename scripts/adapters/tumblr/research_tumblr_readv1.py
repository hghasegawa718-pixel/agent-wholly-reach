"""Read a public Tumblr post through its first-party v1 read endpoint.

The v1 JSONP-style endpoint is served on a public blog subdomain and needs no
login, API key, user cookie or browser profile. It is a credential-free
fallback when the canonical SSR page shows a human-verification interstitial.
The receipt keeps only bounded post fields and stays complete=false: notes and
tags are public hints, not a full reblog/reply tree.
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
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-tumblr-readv1-v1"
PREFIX = "var tumblr_api_read = "
POST_ID = re.compile(r"^\d{1,25}$")
BLOG = re.compile(r"^[A-Za-z0-9-]{1,64}$")
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def select_url(url: str, blog: str | None, post_id: str | None) -> tuple[str, str]:
    if url:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold()
        parts = [part for part in parsed.path.split("/") if part]
        if host.endswith(".tumblr.com") and len(parts) >= 2 and POST_ID.fullmatch(parts[1]):
            resolved_blog = host[:-len(".tumblr.com")]
        elif "tumblr.com" in host and len(parts) >= 3 and POST_ID.fullmatch(parts[2]):
            resolved_blog = parts[1]
        else:
            raise ValueError("canonical_tumblr_post_url_required")
        resolved_id = parts[1] if resolved_blog == host[:-len(".tumblr.com")] else parts[2]
    elif blog and post_id:
        if not BLOG.fullmatch(blog) or not POST_ID.fullmatch(post_id):
            raise ValueError("invalid_blog_or_post_id")
        resolved_blog, resolved_id = blog, post_id
    else:
        raise ValueError("provide_url_or_blog_and_post_id")
    if not BLOG.fullmatch(resolved_blog):
        raise ValueError("invalid_blog_name")
    endpoint = (f"https://{resolved_blog}.tumblr.com/api/read/json?"
                + urlencode({"id": resolved_id, "num": 1}))
    return endpoint, resolved_id


def parse_read_payload(text: str) -> dict:
    stripped = text.strip()
    if not stripped.startswith(PREFIX):
        raise ValueError("v1_payload_prefix_missing")
    body = stripped[len(PREFIX):].rstrip().rstrip(";")
    data = json.loads(body)
    posts = data.get("posts")
    if not isinstance(posts, list) or not posts:
        raise ValueError("v1_no_posts")
    return data


def normalize(data: dict, post_id: str) -> dict:
    post = next((p for p in data["posts"] if str(p.get("id")) == post_id), None)
    if post is None:
        raise ValueError("requested_post_not_in_payload")
    body = ""
    for key, value in post.items():
        if key.endswith("-body") and isinstance(value, str):
            body = value
            break
    title = ""
    for key, value in post.items():
        if key.endswith("-title") and isinstance(value, str):
            title = value
            break
    return {
        "post_id": str(post.get("id")),
        "blog": ((post.get("tumblelog") or {}).get("name") if isinstance(post.get("tumblelog"), dict) else str(post.get("tumblelog") or "")),
        "type": str(post.get("type") or ""),
        "timestamp": post.get("unix-timestamp"),
        "date": str(post.get("date") or ""),
        "title": title,
        "body_html": body,
        "slug": str(post.get("slug") or ""),
        "canonical_url": str(post.get("url-with-slug") or post.get("url") or ""),
        "tags": post.get("tags") if isinstance(post.get("tags"), list) else [],
        "note_count_hint": post.get("note-count"),
        "format": str(post.get("format") or ""),
    }


def fetch(endpoint: str, proxy: str | None, timeout: int) -> tuple[int, str]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(endpoint, headers={"User-Agent": USER_AGENT,
                                         "Accept": "application/json, text/javascript"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except HTTPError as exc:
        return exc.code, exc.read(4096).decode("utf-8", "replace")
    except (URLError, TimeoutError, OSError):
        return 0, ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="canonical https://<blog>.tumblr.com/post/<id> URL")
    parser.add_argument("--blog", help="public blog name when --url is a bare /post/<id> URL")
    parser.add_argument("--post-id", help="post id with --blog")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args(argv)
    output = Path(args.output_dir).resolve()
    marker = output / "tumblr-readv1-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "failed",
        "authentication": "none", "cookies_read": False, "login_state_read": False,
        "browser_profile_used": False, "captcha_solved": False,
        "automatic_retries": 0, "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "one public post; notes are hints, not a reply tree"},
    }
    try:
        endpoint, post_id = select_url(args.url, args.blog, args.post_id)
        result["endpoint"] = endpoint
        result["post_id"] = post_id
        status, text = fetch(endpoint, args.proxy, args.timeout)
        result["http_status"] = status
        if status != 200:
            result["error"] = "v1_http_failure"
        else:
            (output / "v1-raw.js").write_text(text, encoding="utf-8")
            parsed = parse_read_payload(text)
            result["post"] = normalize(parsed, post_id)
            result["status"] = "ok"
    except (ValueError, json.JSONDecodeError) as exc:
        result["error"] = str(exc)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("post", "endpoint")},
                     ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
