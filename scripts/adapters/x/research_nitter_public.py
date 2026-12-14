"""Read bounded public X pages through an anonymous Nitter instance.

This adapter is credential-free: it reads public HTML/RSS from a Nitter
mirror, follows only the site's own public "Load more" cursor, and never
reads cookies, tokens, browser profiles or logged-in content. Bot checks,
rate limits and region redirects stop the run and are recorded as boundary
evidence; they are never bypassed. Results stay complete=false because a
public mirror cannot prove hidden or deleted statuses are absent.

Live 2026-11-18 via a user-provided local proxy: nitter.mie.foundation
returned 20 timeline items, 29 search items on page 1, and 138 unique
status IDs over five search cursor pages. HTML status pages also exposed
a main tweet plus bounded replies. Other checked instances returned 403,
429, SSL EOF or bot checks.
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
import ssl
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlparse
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener


SCHEMA = "research-nitter-public-v1"
DEFAULT_INSTANCE = "nitter.mie.foundation"
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_PAGES = 20
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
RSS_USER_AGENT = "Miniflux/2.0.42 (+https://miniflux.app)"
INSTANCE = re.compile(r"^[A-Za-z0-9.-]+$")
PROXY = re.compile(r"^https?://[^\s/:]+:\d+$")
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
POST_ID = re.compile(r"^[0-9]{1,25}$")
BOT_MARKERS = (
    "making sure you're not a bot",
    "just a moment",
    "cf-challenge",
    "__cf$cv$params",
    "enable javascript and cookies to continue",
    "gandalf is checking your connection",
    "protected by gandalf",
    "please wait while gandalf decides",
    "anubis",
    "cf-please-wait",
)
FEED_DISABLED_MARKERS = (
    "rss feed is disabled",
    "feed readers are not whitelisted",
    "rss has been disabled",
)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_proxy(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not PROXY.fullmatch(value):
        raise ValueError("proxy_must_be_http_or_https_host_port_without_credentials")
    return value


def make_opener(proxy: str | None, insecure_tls: bool):
    handlers: list[Any] = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    if insecure_tls:
        handlers.append(HTTPSHandler(context=ssl._create_unverified_context()))
    return build_opener(*handlers)


def user_agent_for(response_format: str, ua_family: str) -> str:
    if ua_family == "reader":
        return RSS_USER_AGENT
    if ua_family == "browser":
        return USER_AGENT
    return RSS_USER_AGENT if response_format == "rss" else USER_AGENT


def fetch(
    url: str, opener, timeout: int,
    ua_family: str = "auto", response_format: str = "html",
) -> dict[str, Any]:
    request = Request(url, headers={
        "User-Agent": user_agent_for(response_format, ua_family),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.8",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            status = response.status
            content_type = response.headers.get("Content-Type", "")
    except HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", "replace")
        return {
            "url": url, "status": exc.code, "content_type": "",
            "raw": b"", "error": {
                "type": "http_error", "code": exc.code,
                "detail": detail[:300],
            },
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "url": url, "status": None, "content_type": "", "raw": b"",
            "error": {"type": type(exc).__name__, "detail": str(exc)[:300]},
        }
    if len(raw) > MAX_RESPONSE_BYTES:
        return {
            "url": url, "status": status, "content_type": content_type,
            "raw": b"", "error": {"type": "response_too_large"},
        }
    return {
        "url": url, "status": status, "content_type": content_type,
        "raw": raw, "error": None,
    }


def classify_error(fetched: dict[str, Any], text: str) -> str | None:
    error = fetched.get("error") or {}
    if error.get("code") == 429 or fetched.get("status") == 429:
        return "RATE_LIMITED"
    if error.get("code") in (401, 403) or fetched.get("status") in (401, 403):
        return "ACCESS_DENIED"
    lowered = html.unescape(text).casefold()
    if any(marker in lowered for marker in BOT_MARKERS):
        return "BOT_CHECK"
    if any(marker in lowered for marker in FEED_DISABLED_MARKERS):
        return "FEED_DISABLED"
    if error:
        return str(error.get("type", "TRANSPORT_ERROR")).upper()
    if fetched.get("status") not in (200, None):
        return f"HTTP_{fetched.get('status')}"
    return None


def strip_tags(value: str) -> str:
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    value = re.sub(r"</p\s*>", "\n", value, flags=re.I)
    value = re.sub(r"<[^>]+>", "", value)
    value = html.unescape(value)
    value = re.sub(r"[ \t\r\f\v]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n", value)
    return value.strip()


def stat_value(block: str, icon: str) -> int | None:
    match = re.search(r"icon-" + re.escape(icon) + r"[^\"]*\"[^>]*>", block)
    if not match:
        return None
    tail = strip_tags(block[match.end():match.end() + 180])
    numbers = re.findall(r"\d[\d,]*", tail)
    if not numbers:
        return None
    try:
        return int(numbers[0].replace(",", ""))
    except ValueError:
        return None


def parse_tweet_block(block: str) -> dict[str, Any]:
    id_match = re.search(r"/status/(\d+)", block)
    if not id_match:
        return {}
    status_id = id_match.group(1)
    author_match = re.search(r'data-username="([^"]+)"', block)
    if not author_match:
        author_match = re.search(r'class="username"[^>]*>@?([^<]+)</a>', block)
    author = (author_match.group(1).strip().lstrip("@") if author_match else "")
    fullname_match = re.search(r'class="fullname"[^>]*>([^<]+)</a>', block)
    content_match = re.search(
        r'<div class="tweet-content[^"]*"[^>]*>(.*?)</div>', block, re.S
    )
    date_match = re.search(r'<span class="tweet-date">\s*<a[^>]+title="([^"]*)"', block)
    return {
        "id": status_id,
        "author": author,
        "fullname": html.unescape(fullname_match.group(1).strip()) if fullname_match else None,
        "text": strip_tags(content_match.group(1)) if content_match else None,
        "created_at": date_match.group(1) if date_match else None,
        "metrics": {
            "replies": stat_value(block, "comment"),
            "reposts": stat_value(block, "retweet"),
            "likes": stat_value(block, "heart"),
            "views": stat_value(block, "views"),
        },
        "media_count": len(re.findall(r'class="attachment', block)),
        "retweeted": "retweet-header" in block,
        "nitter_url": f"/{quote(author) if author else 'i'}/status/{status_id}" if author else f"/status/{status_id}",
        "x_url": f"https://x.com/{quote(author)}/status/{status_id}" if author else None,
    }


def parse_html(text: str, include_main: bool = False) -> list[dict[str, Any]]:
    blocks = re.split(r'(?=<div class="timeline-item)', text)[1:]
    items = [parse_tweet_block(block) for block in blocks]
    items = [item for item in items if item]
    if include_main:
        position = text.find('class="main-tweet"')
        if position >= 0:
            chunk = text[max(0, position - 300):position + 12000]
            main = parse_tweet_block('<div class="timeline-item">' + chunk)
            if main:
                main["is_main_tweet"] = True
                items.insert(0, main)
    return items


def parse_rss(raw: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(raw.decode("utf-8", "replace"))
    items: list[dict[str, Any]] = []
    for element in root.findall(".//item"):
        title = (element.findtext("title") or "").strip()
        description = strip_tags(element.findtext("description") or "")
        link = (element.findtext("link") or "").strip()
        guid = (element.findtext("guid") or "").strip()
        id_match = re.search(r"/status/(\d+)", link)
        if not id_match and guid.isdigit():
            id_match = re.match(r"(\d+)", guid)
        if not id_match:
            continue
        creator = element.findtext("{http://purl.org/dc/elements/1.1/}creator") or ""
        items.append({
            "id": id_match.group(1),
            "author": creator.strip().lstrip("@"),
            "fullname": None,
            "text": description or html.unescape(title),
            "title": html.unescape(title),
            "created_at": (element.findtext("pubDate") or "").strip() or None,
            "metrics": {},
            "media_count": 0,
            "retweeted": title.startswith("RT by "),
            "nitter_url": urlparse(link).path if link else None,
            "x_url": f"https://x.com/{creator.strip().lstrip('@')}/status/{id_match.group(1)}" if creator else None,
        })
    return items


def extract_cursor(text: str) -> str | None:
    match = re.search(
        r'<div class="show-more">\s*<a href="([^"]+)"[^>]*>\s*Load more\s*</a>',
        text, re.I,
    )
    if not match:
        return None
    return html.unescape(match.group(1))


def initial_url(args: argparse.Namespace) -> tuple[str, dict[str, Any]]:
    base = f"https://{args.instance}"
    rss = args.format == "rss"
    if args.mode == "timeline":
        if not args.handle or not HANDLE.fullmatch(args.handle):
            raise ValueError("timeline mode requires a valid --handle")
        path = f"/{quote(args.handle)}"
        if rss:
            path += "/rss"
        return f"{base}{path}", {"handle": args.handle}
    if args.mode == "search":
        if not args.query:
            raise ValueError("search mode requires --query")
        route = "/search/rss" if rss else "/search"
        value = f"{base}{route}?f={quote(args.filter)}&q={quote(args.query)}"
        return value, {"query": args.query, "filter": args.filter}
    if not args.post_id or not POST_ID.fullmatch(args.post_id):
        raise ValueError("status mode requires a numeric --post-id")
    if not args.handle or not HANDLE.fullmatch(args.handle):
        raise ValueError("status mode requires a valid --handle from the status URL")
    return f"{base}/{quote(args.handle)}/status/{args.post_id}", {
        "handle": args.handle, "post_id": args.post_id,
    }


def parse_status_url(value: str) -> tuple[str, str]:
    match = re.search(r"(?:x\.com|twitter\.com|nitter\.[^/]+)/([A-Za-z0-9_]{1,15})/status/(\d+)", value)
    if not match:
        raise ValueError("status URL must contain /<handle>/status/<numeric-id>")
    return match.group(1), match.group(2)


def run(args: argparse.Namespace) -> int:
    if args.mode == "status" and args.status_url:
        args.handle, args.post_id = parse_status_url(args.status_url)
    proxy = parse_proxy(args.proxy)
    output = Path(args.output_dir)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output_dir must be absent or empty to avoid replay")
    discovery_result = None
    ua_family = args.ua_family
    if ua_family == "auto":
        ua_family = "reader" if args.format == "rss" else "browser"
    if args.instance == "auto":
        import research_nitter_readiness as nr
        if args.handle and HANDLE.fullmatch(args.handle):
            discovery_handle, discovery_query = args.handle, None
        elif args.query and args.query.strip():
            discovery_handle, discovery_query = None, args.query
        else:
            raise ValueError("auto instance requires a valid --handle or --query")
        args.instance, selected_ua, discovery_result = nr.pick_instance(
            args.mode, discovery_handle, proxy, args.insecure_tls, args.timeout,
            output / "instance-discovery",
            query=discovery_query, post_id=args.post_id,
            ua_family=ua_family, response_format=args.format,
        )
        if not args.instance:
            raise ValueError("no_usable_public_nitter_instance")
        if args.ua_family == "auto":
            ua_family = selected_ua
    elif not INSTANCE.fullmatch(args.instance):
        raise ValueError("instance must be a bare hostname or auto")
    opener = make_opener(proxy, args.insecure_tls)
    url, selector = initial_url(args)
    output.mkdir(parents=True, exist_ok=True)

    pages: list[dict[str, Any]] = []
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    stop_reason = "PAGE_LIMIT"
    next_url: str | None = None
    for index in range(1, args.pages + 1):
        if index > 1 and args.page_delay:
            time.sleep(args.page_delay)
        fetched = fetch(
            url, opener, args.timeout,
            ua_family=ua_family, response_format=args.format,
        )
        text = fetched["raw"].decode("utf-8", "replace")
        classification = classify_error(fetched, text)
        suffix = "xml" if args.format == "rss" else "html"
        raw_name = f"page-{index:03d}.{suffix}"
        (output / raw_name).write_bytes(fetched["raw"])
        page_items = []
        if classification is None:
            try:
                page_items = (
                    parse_rss(fetched["raw"]) if args.format == "rss"
                    else parse_html(text, include_main=(args.mode == "status"))
                )
            except (ET.ParseError, UnicodeDecodeError):
                classification = "PARSE_ERROR"
            else:
                if (
                    args.format == "rss"
                    and "html" in (fetched.get("content_type") or "").lower()
                    and classification is None
                ):
                    classification = "UNEXPECTED_CONTENT_TYPE"
        new_items = []
        for item in page_items:
            if item.get("id") and item["id"] not in seen:
                seen.add(item["id"])
                clone = dict(item)
                clone["page"] = index
                new_items.append(clone)
        items.extend(new_items)
        cursor = extract_cursor(text) if args.format == "html" else None
        page_receipt = {
            "page": index,
            "url": url,
            "http_status": fetched.get("status"),
            "content_type": fetched.get("content_type"),
            "raw_file": raw_name,
            "raw_sha256": sha256(fetched["raw"]),
            "raw_bytes": len(fetched["raw"]),
            "items_found": len(page_items),
            "items_new": len(new_items),
            "next_cursor": cursor,
            "classification": classification,
        }
        (output / f"page-{index:03d}.json").write_text(
            json.dumps(page_receipt, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        pages.append(page_receipt)
        if classification:
            stop_reason = classification
            break
        if not page_items:
            stop_reason = "NO_PUBLIC_ITEMS"
            break
        if not cursor:
            stop_reason = "END_OF_PUBLIC_WINDOW"
            break
        next_url = urljoin(url, cursor)
        url = next_url
    else:
        stop_reason = "PAGE_LIMIT"

    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "mode": args.mode,
        "selector": selector,
        "instance": args.instance,
        "instance_selected_automatically": discovery_result is not None,
        "instance_discovery_receipt": (
            "instance-discovery/result.json" if discovery_result is not None else None
        ),
        "format": args.format,
        "pages_requested": args.pages,
        "pages_read": len(pages),
        "items_returned": len(items),
        "unique_status_ids": len(seen),
        "complete": False,
        "stop_reason": stop_reason,
        "next_url": next_url,
        "proxy_used": proxy,
        "proxy_tls_verification_disabled": bool(args.insecure_tls),
        "user_agent_family": ua_family,
        "pages": pages,
        "items": items,
        "limitations": [
            "A public mirror cannot prove that hidden, deleted or rate-limited statuses are absent.",
            "The public cursor window is bounded; counts from the site are hints only.",
            "No cookies, tokens, browser profiles, logged-in pages or captcha bypasses are used.",
        ],
    }
    (output / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output / "items.json").write_text(
        json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "ok": True, "schema": SCHEMA, "mode": args.mode,
        "instance": args.instance, "pages_read": len(pages),
        "unique_status_ids": len(seen), "complete": False,
        "stop_reason": stop_reason, "output_dir": str(output),
    }, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True,
                        choices=("timeline", "search", "status"))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--instance", default=DEFAULT_INSTANCE,
                        help="bare hostname, or auto to probe the audited candidate set")
    parser.add_argument("--format", default="html", choices=("html", "rss"))
    parser.add_argument("--handle")
    parser.add_argument("--query")
    parser.add_argument("--filter", default="tweets",
                        choices=("tweets", "top", "media"))
    parser.add_argument("--post-id")
    parser.add_argument("--status-url",
                        help="x.com/twitter.com/Nitter status URL for --mode status")
    parser.add_argument("--pages", type=int, default=20)
    parser.add_argument("--page-delay", type=float, default=1.5)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", help="optional local http(s) host:port, no credentials")
    parser.add_argument("--ua-family", default="auto", choices=("auto", "reader", "browser"),
                        help="RSS requests default to a public feed-reader UA; HTML uses a browser UA")
    parser.add_argument("--insecure-tls", action="store_true",
                        help="only for a local intercepting proxy; recorded in the receipt")
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= MAX_PAGES:
        parser.error(f"--pages must be between 1 and {MAX_PAGES}")
    if args.page_delay < 0 or args.page_delay > 60:
        parser.error("--page-delay must be between 0 and 60")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT",
                                                 "detail": str(exc)}}))
        return 2


if __name__ == "__main__":
    sys.exit(main())


