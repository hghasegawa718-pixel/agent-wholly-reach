"""Read one public Tumblr post from its first-party server-rendered page.

A bare /post/<id> URL may show a human-verification challenge. When a public
blog name is known, /<blog>/<post_id> can expose the post in the page's
___INITIAL_STATE___ JSON without credentials. This adapter reads only that
public SSR state, records the exact route, and refuses to invent content when
the challenge or a profile fallback is returned.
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
import html
import json
import re
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, ProxyHandler

SCHEMA = "research-tumblr-post-ssr-v1"
MAX_BYTES = 4 * 1024 * 1024
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
STATE = re.compile(
    r'<script\s+type="application/json"\s+id="___INITIAL_STATE___"\s*>(.*?)</script>',
    re.I | re.S,
)
CHALLENGE_MARKERS = ("Confirm you are human", "Checking your browser", "Just a moment")
BLOG = re.compile(r"^[a-z0-9-]{1,64}$", re.I)
POST_ID = re.compile(r"^[0-9]{1,25}$")
PROXY = re.compile(r"^https?://[^\s/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_post_url(value: str, blog_override: str | None = None) -> dict[str, Any]:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("public_https_tumblr_url_required")
    host = (parsed.hostname or "").casefold()
    parts = [part for part in parsed.path.split("/") if part]
    blog = None
    post_id = None
    if host == "www.tumblr.com" or host == "tumblr.com":
        if len(parts) == 2 and parts[0] == "post" and POST_ID.fullmatch(parts[1]):
            post_id = parts[1]
        elif len(parts) >= 2 and POST_ID.fullmatch(parts[1]):
            blog, post_id = parts[0], parts[1]
    elif host.endswith(".tumblr.com"):
        blog = host[:-len(".tumblr.com")]
        if len(parts) == 2 and parts[0] == "post" and POST_ID.fullmatch(parts[1]):
            post_id = parts[1]
    if blog_override:
        if not BLOG.fullmatch(blog_override):
            raise ValueError("invalid_blog_name")
        blog = blog_override
    if not post_id:
        raise ValueError("post_id_not_found_in_tumblr_url")
    if blog and not BLOG.fullmatch(blog):
        raise ValueError("invalid_blog_name")
    return {"blog": blog, "post_id": post_id}


def candidate_urls(blog: str | None, post_id: str) -> list[str]:
    routes = []
    if blog:
        routes.append(f"https://www.tumblr.com/{quote(blog, safe='')}/{post_id}")
        routes.append(f"https://{quote(blog, safe='')}.tumblr.com/post/{post_id}")
    else:
        routes.append(f"https://www.tumblr.com/post/{post_id}")
    return routes


def fetch_page(url: str, timeout: int, proxy: str | None) -> dict[str, Any]:
    if proxy and not PROXY.fullmatch(proxy):
        raise ValueError("proxy_must_be_http_host_port")
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)
    request = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.8",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_BYTES + 1)
            return {
                "url": url,
                "final_url": response.geturl(),
                "http_status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "raw": raw[:MAX_BYTES],
                "truncated": len(raw) > MAX_BYTES,
                "error": None,
            }
    except HTTPError as exc:
        return {
            "url": url, "final_url": url, "http_status": exc.code,
            "content_type": exc.headers.get("Content-Type") if exc.headers else None,
            "raw": b"", "truncated": False,
            "error": {"type": "http_error", "code": exc.code},
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "url": url, "final_url": url, "http_status": None,
            "content_type": None, "raw": b"", "truncated": False,
            "error": {"type": type(exc).__name__, "detail": str(exc)[:200]},
        }


def classify_page(raw: bytes, content_type: str | None) -> str | None:
    text = raw.decode("utf-8", "replace")
    if any(marker in text for marker in CHALLENGE_MARKERS):
        return "human_verification_challenge"
    if not STATE.search(text):
        if "html" not in (content_type or "").casefold() and not text.lstrip().startswith("<!DOCTYPE"):
            return "unexpected_content_type"
        return "initial_state_not_found"
    return None


def find_post_object(state: dict[str, Any], post_id: str) -> dict[str, Any] | None:
    route = (((state.get("PeeprRoute") or {}).get("initialTimeline") or {}).get("objects") or [])
    for item in route:
        if isinstance(item, dict) and str(item.get("idString") or item.get("id")) == post_id:
            return item
    return None


def clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return html.unescape(value).replace("\xa0", " ").strip() or None


def normalize_block(block: Any) -> dict[str, Any] | None:
    if not isinstance(block, dict):
        return None
    kind = block.get("type")
    if kind == "text":
        text = clean_text(block.get("text"))
        if not text:
            return None
        return {"type": "text", "text": text, "subtype": block.get("subtype")}
    if kind == "image":
        return {
            "type": "image",
            "url": block.get("url") or block.get("media") or None,
            "alt_text": clean_text(block.get("alt_text")),
        }
    if kind == "quote":
        return {
            "type": "quote",
            "text": clean_text(block.get("text")),
            "source": clean_text(block.get("source")),
            "attribution": clean_text(block.get("attribution")),
        }
    if kind in {"link", "video", "audio"}:
        return {
            "type": kind,
            "url": block.get("url") or block.get("media") or None,
            "title": clean_text(block.get("title")),
            "description": clean_text(block.get("description")),
        }
    return {"type": kind or "unknown", "raw_keys": sorted(block.keys())[:12]}


def normalize_trail(trail: Any) -> list[dict[str, Any]]:
    rows = []
    if not isinstance(trail, list):
        return rows
    for item in trail[:20]:
        if not isinstance(item, dict):
            continue
        blog = item.get("blog")
        name = item.get("blogName")
        if isinstance(blog, dict):
            name = blog.get("name") or name
        blocks = [normalize_block(block) for block in (item.get("content") or [])[:80]]
        rows.append({
            "blog": name,
            "post_url": item.get("postUrl"),
            "blocks": [block for block in blocks if block],
        })
    return rows


def normalize_post(obj: dict[str, Any], requested_id: str) -> dict[str, Any]:
    own = [normalize_block(block) for block in (obj.get("content") or [])[:80]]
    trail = normalize_trail(obj.get("trail"))
    own = [block for block in own if block]
    body_blocks = own or [block for row in trail for block in row["blocks"]]
    body_text = "\n\n".join(
        block["text"] for block in body_blocks
        if isinstance(block, dict) and block.get("type") == "text" and block.get("text")
    )
    return {
        "requested_post_id": requested_id,
        "post_id": str(obj.get("idString") or obj.get("id") or ""),
        "blog": obj.get("blogName"),
        "post_url": obj.get("postUrl"),
        "canonical_url": obj.get("canonicalUrl"),
        "date": obj.get("date"),
        "timestamp": obj.get("timestamp"),
        "title": clean_text(obj.get("summary")),
        "tags": [tag for tag in (obj.get("tags") or []) if isinstance(tag, str)],
        "metrics": {
            "notes": obj.get("noteCount"),
            "likes": obj.get("likeCount"),
            "reblogs": obj.get("reblogCount"),
            "replies": obj.get("replyCount"),
        },
        "body_text": body_text[:100_000],
        "body_source": "post_content" if own else ("reblog_trail" if trail else "none"),
        "blocks": body_blocks[:120],
        "reblog_trail": trail,
        "reblogged_from": obj.get("rebloggedFromName") or None,
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    parsed = parse_post_url(args.url, args.blog)
    urls = candidate_urls(parsed["blog"], parsed["post_id"])
    attempts = []
    content = None
    selected = None
    for url in urls:
        response = fetch_page(url, args.timeout, args.proxy)
        problem = classify_page(response["raw"], response["content_type"])
        state = None
        obj = None
        if problem is None:
            text = response["raw"].decode("utf-8", "replace")
            try:
                state = json.loads(STATE.search(text).group(1))
                obj = find_post_object(state, parsed["post_id"])
            except (ValueError, AttributeError, TypeError):
                problem = "invalid_initial_state"
        if obj is not None:
            content = normalize_post(obj, parsed["post_id"])
            selected = response
        attempt = {
            "url": url,
            "final_url": response["final_url"],
            "http_status": response["http_status"],
            "content_type": response["content_type"],
            "bytes": len(response["raw"]),
            "sha256": sha256(response["raw"]) if response["raw"] else None,
            "proxy_used": bool(args.proxy),
            "classification": problem or ("post_read" if obj else "post_not_in_state"),
            "error": response["error"],
        }
        attempts.append(attempt)
        if content is not None or problem != "human_verification_challenge":
            break

    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    receipt_path = output / "tumblr-post-receipt.json"
    receipt = {
        "requested_url": args.url,
        "resolved_blog": parsed["blog"],
        "post_id": parsed["post_id"],
        "route": "tumblr_peepr_ssr",
        "attempts": attempts,
        "authentication": "none",
        "cookies_read": False,
        "requested_at": utc_now(),
    }
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    status = "ok" if content else "failed"
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "post": content,
        "receipt": receipt,
        "automatic_retries": 0,
        "complete": False,
        "tool": {"name": "tumblr-public-post-ssr", "read_only": True},
        "limitations": [
            "Reads one first-party SSR post object only; no notes, reblog graph or reply tree is claimed.",
            "A bare /post/<id> URL can trigger human verification; a public /<blog>/<id> URL is the credential-free fallback.",
            "If the state does not contain the exact requested post id, content stays null and the route is classified.",
            "No cookies, tokens, login state or browser profiles are read or retained.",
        ],
        "files": [{
            "relative_path": receipt_path.name,
            "bytes": receipt_path.stat().st_size,
            "sha256": sha256(receipt_path.read_bytes()),
        }],
    }
    marker = output / "tumblr-post-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": status, "post_id": parsed["post_id"],
        "route": selected["final_url"] if selected else None,
        "classification": attempts[-1]["classification"] if attempts else None,
    }, ensure_ascii=True))
    return 0 if status == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Tumblr post URL")
    parser.add_argument("--blog", help="Optional public blog name for /post/<id> URLs")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")
    output = Path(args.output_dir).resolve()
    if (output / "tumblr-post-result.json").exists():
        print(json.dumps({
            "schema": SCHEMA, "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed", "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
