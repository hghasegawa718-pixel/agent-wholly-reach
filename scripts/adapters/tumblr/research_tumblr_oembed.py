"""Read bounded Tumblr oEmbed metadata for one known public post URL.

Tumblr bare /post/<id> links may show verification and first-party oEmbed
rejects them. A canonical /<blog>/<post_id> link has a public oEmbed endpoint
that returns canonical URL, display author and an embed token without login.
This adapter never reads cookies, tokens or browser profiles, and keeps the
raw response with its SHA-256. It is metadata only: body, notes and replies
must be read with the existing first-party adapters.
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
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-tumblr-oembed-v1"
CANONICAL = re.compile(r"^/(?:[A-Za-z0-9-]{1,64})/[0-9]{1,25}(?:/[^/]+)?/?$")
BARE = re.compile(r"^/post/[0-9]{1,25}/?$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def classify_url(value: str) -> tuple[str, str]:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("expected an HTTPS URL without credentials or fragment")
    host = (parsed.hostname or "").casefold()
    path = parsed.path
    blog_host = host.endswith(".tumblr.com") and host not in {"www.tumblr.com", "tumblr.com"}
    if blog_host and BARE.fullmatch(path):
        parts = [part for part in path.split("/") if part]
        return "canonical", f"https://www.tumblr.com/{host[:-len('.tumblr.com')]}/{parts[1]}"
    if blog_host and CANONICAL.fullmatch(path):
        parts = [part for part in path.split("/") if part]
        return "canonical", f"https://www.tumblr.com/{parts[0]}/{parts[1]}"
    if host in {"www.tumblr.com", "tumblr.com"} and BARE.fullmatch(path):
        return "bare", f"https://www.tumblr.com{path}"
    raise ValueError("expected a canonical https://<blog>.tumblr.com/post/<id> or bare /post/<id> URL")


def parse_oembed(payload: dict[str, Any], canonical: str) -> dict[str, Any]:
    html = payload.get("html") if isinstance(payload.get("html"), str) else ""
    data_href = re.search(r'data-href="([^"]+)"', html)
    data_did = re.search(r'data-did="([^"]+)"', html)
    return {
        "canonical": canonical,
        "resolved_url": payload.get("url") if isinstance(payload.get("url"), str) else "",
        "author_name": payload.get("author_name") if isinstance(payload.get("author_name"), str) else "",
        "author_url": payload.get("author_url") if isinstance(payload.get("author_url"), str) else "",
        "provider_name": payload.get("provider_name") if isinstance(payload.get("provider_name"), str) else "",
        "type": payload.get("type") if isinstance(payload.get("type"), str) else "",
        "cache_age": payload.get("cache_age") if isinstance(payload.get("cache_age"), int) else None,
        "embed_href": data_href.group(1) if data_href else "",
        "embed_did": data_did.group(1) if data_did else "",
    }


def run(args: argparse.Namespace) -> int:
    try:
        url_kind, canonical = classify_url(args.url)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2
    output = Path(args.output_dir).resolve()
    marker = output / "tumblr-oembed-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    endpoint = "https://www.tumblr.com/oembed/1.0?" + urlencode({"url": canonical, "format": "json"})
    handlers = []
    if args.proxy:
        handlers.append(ProxyHandler({"http": args.proxy, "https": args.proxy}))
    opener = build_opener(*handlers)
    request = Request(endpoint, headers={"User-Agent": "Mozilla/5.0 (research oEmbed reader)"})
    response: dict[str, Any] = {"endpoint": endpoint, "url_kind": url_kind, "proxy_used": bool(args.proxy)}
    raw = b""
    try:
        with opener.open(request, timeout=args.timeout) as handle:
            raw = handle.read(2 * 1024 * 1024 + 1)
            response.update(http_status=handle.status, final_url=handle.geturl())
    except HTTPError as exc:
        response.update(http_status=exc.code, result="http_error")
        raw = exc.read(2 * 1024 * 1024 + 1)
    except (URLError, TimeoutError, OSError) as exc:
        response.update(result=type(exc).__name__)
    if raw:
        path = output / "oembed-response.raw"
        path.write_bytes(raw)
        response.update(raw_file=path.name, raw_bytes=len(raw), raw_sha256=sha256(raw))
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "failed",
        "source_url": canonical,
        "url_kind": url_kind,
        "route": "tumblr_first_party_oembed",
        "response": response,
        "authentication": "none",
        "credentials_used": False,
        "cookies_read": False,
        "complete": False,
        "automatic_retries": 0,
        "limitations": [
            "oEmbed returns bounded metadata and an embed token, not the post body, notes or reply tree.",
            "Bare /post/<id> URLs are recorded as rejected by first-party oEmbed; no identity is guessed.",
        ],
    }
    if response.get("http_status") == 200:
        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict) or not payload.get("url"):
                raise ValueError("empty_oembed")
            result["status"] = "ok"
            result["metadata"] = parse_oembed(payload, canonical)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            result["error"] = "invalid_oembed_json:" + type(exc).__name__
    elif response.get("http_status"):
        result["error"] = "http_" + str(response["http_status"])
    else:
        result["error"] = response.get("result", "no_response")
    if url_kind == "bare" and result["status"] != "ok":
        result["boundary"] = "bare_post_id_not_resolved_by_oembed"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "url_kind", "source_url", "error", "boundary") if result.get(k) is not None}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("--timeout must be between 5 and 120 seconds")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
