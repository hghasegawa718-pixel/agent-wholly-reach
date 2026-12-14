"""Read bounded public Instagram post metadata from the anonymous embed page.

No login, cookies, browser profile or platform token is used. The embed page is
a public, first-party HTML surface. It exposes post identity, owner, media type
and a media preview when the ordinary post page or yt-dlp extractor fails. It
does not expose a complete comment or reply tree.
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
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-instagram-embed-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SHORTCODE = re.compile(r"^[A-Za-z0-9_-]{5,}$")
UA = "Mozilla/5.0"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def parse_post(value):
    parsed = urlsplit(str(value or "").strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("credential_free_https_instagram_url_required")
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in {"instagram.com", "www.instagram.com", "instagr.am", "www.instagr.am"}:
        raise ValueError("instagram_host_required")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2 or parts[0] not in {"p", "reel", "tv"}:
        raise ValueError("instagram_post_path_required")
    if not SHORTCODE.fullmatch(parts[1]):
        raise ValueError("instagram_shortcode_required")
    return {"shortcode": parts[1], "kind": parts[0]}


def fetch(url, proxy, timeout):
    if proxy and not PROXY.fullmatch(proxy):
        raise ValueError("proxy_must_be_http_host_port")
    request = Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else build_opener()
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(3_000_001)
            return {"url": url, "http_status": response.status, "raw": raw[:3_000_000], "error": None}
    except HTTPError as exc:
        return {"url": url, "http_status": exc.code, "raw": b"", "error": {"type": "http_error", "code": exc.code}}
    except (URLError, TimeoutError, OSError) as exc:
        return {"url": url, "http_status": None, "raw": b"", "error": {"type": type(exc).__name__}}


def safe_media_url(value):
    if not value:
        return None
    parsed = urlsplit(html.unescape(value))
    return f"{parsed.scheme}://{parsed.hostname}{parsed.path}" if parsed.hostname else None


def parse_embed(text, shortcode):
    attr_pattern = re.compile(r'<div class="Embed"([^>]*)>', re.S)
    match = attr_pattern.search(text)
    if not match:
        return None
    attributes = match.group(1)
    def attr(name):
        found = re.search(rf'{name}="([^"]*)"', attributes)
        return html.unescape(found.group(1)) if found else None
    owner = None
    owner_match = re.search(
        r'<a class="Avatar" href="https://www\.instagram\.com/([A-Za-z0-9._]+)/', text)
    if not owner_match:
        owner_match = re.search(r'Instagram post shared by @([A-Za-z0-9._]+)', text)
    if owner_match:
        owner = owner_match.group(1)
    image_match = re.search(r'<img class="EmbeddedMediaImage"[^>]*src="([^"]+)"', text)
    permalink = attr("data-permalink")
    if not (attr("data-media-id") or owner or permalink):
        return None
    return {
        "shortcode": shortcode,
        "media_id": attr("data-media-id"),
        "owner_id": attr("data-owner-id"),
        "owner_username": owner,
        "media_type": attr("data-media-type"),
        "permalink": urlsplit(html.unescape(permalink or "")).path.rstrip("/") if permalink else None,
        "preview_media_url": safe_media_url(image_match.group(1) if image_match else None),
        "comments": [],
        "comments_status": "no_comments_in_public_embed",
    }


def run(args):
    parsed = parse_post(args.url)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    attempts = []
    post = None
    for suffix in ("embed/captioned", "embed"):
        url = f"https://www.instagram.com/p/{parsed['shortcode']}/{suffix}/"
        response = fetch(url, args.proxy, args.timeout)
        raw_path = output / f"instagram-{suffix.replace('/', '-')}.html"
        raw_path.write_bytes(response["raw"])
        attempts.append({
            "url": url, "http_status": response["http_status"],
            "bytes": len(response["raw"]), "sha256": sha256(response["raw"]),
            "proxy_used": bool(args.proxy), "error": response["error"],
            "relative_path": raw_path.name,
        })
        text = response["raw"].decode("utf-8", "replace")
        post = parse_embed(text, parsed["shortcode"])
        if post:
            break
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "ok" if post else "failed",
        "route": "instagram_public_embed", "authentication": "none",
        "proxy_used": bool(args.proxy), "post": post, "attempts": attempts,
        "complete": False, "automatic_retries": 0,
        "tool": {"name": "instagram-public-embed", "read_only": True},
        "limitations": [
            "Public embed HTML exposes bounded post metadata, not a complete comment or reply tree.",
            "Media preview URLs are reduced to scheme, host and path; query tokens and signatures are discarded.",
            "No cookies, tokens, browser profiles or login state are read.",
        ],
    }
    marker = output / "instagram-embed-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "shortcode": parsed["shortcode"],
                      "owner": (post or {}).get("owner_username")}, ensure_ascii=True))
    return 0 if post else 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 180:
        parser.error("timeout 5-180 required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
