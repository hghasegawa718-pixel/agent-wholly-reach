"""Record the anonymous Tumblr bare-post embed boundary without keeping tokens.

A bare /post/<id> URL has no anonymous canonical resolver. The embed shell is
publicly readable, but its static HTML only bootstraps the site runtime; post
body and comments are loaded later through site-owned client state. This
adapter records HTTP status, original hash, a token-redacted copy and the
absence of static post data. It never reads cookies, user tokens or a browser
profile, and it never presents the shell as post content.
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
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-tumblr-bare-embed-boundary-v1"
POST_ID = re.compile(r"/post/([0-9]{1,25})")
TOKEN_KEYS = ("API_TOKEN", "token", "csrfToken")
STATIC_POST_MARKERS = ("data-href=", "data-did=", "author_name", "<article")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def redact(raw: bytes) -> bytes:
    text = raw.decode("utf-8", "replace")
    for key in TOKEN_KEYS:
        pattern = '("' + key + '"\\s*:\\s*")[^"]+(")'
        text = re.sub(pattern, lambda match: match.group(1) + "<REDACTED>" + match.group(2), text)
    return text.encode("utf-8")


def fetch(url: str, opener: Any, timeout: int) -> dict[str, Any]:
    request = Request(url, headers={
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"),
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"status": response.status,
                    "content_type": response.headers.get("Content-Type", ""),
                    "raw": raw, "error": None}
    except HTTPError as exc:
        return {"status": exc.code, "content_type": "", "raw": exc.read(4_000_001),
                "error": "http_error"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"status": None, "content_type": "", "raw": b"",
                "error": type(exc).__name__}


def post_id_of(value: str) -> str:
    match = POST_ID.search(value)
    if match:
        return match.group(1)
    if value.strip().isdigit():
        return value.strip()
    raise ValueError("url_or_id_must_contain_numeric_post_id")


def run(args: argparse.Namespace) -> int:
    post_id = post_id_of(args.url)
    out = Path(args.output_dir).resolve()
    marker = out / "tumblr-bare-embed-boundary.json"
    if marker.exists():
        raise ValueError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    opener = build_opener(ProxyHandler(
        {"http": args.proxy, "https": args.proxy}
    )) if args.proxy else build_opener()
    embed_url = f"https://embed.tumblr.com/embed/post/{quote(post_id)}/v2"
    got = fetch(embed_url, opener, args.timeout)
    raw = got["raw"]
    clean = redact(raw)
    (out / "embed-v2-redacted.html").write_bytes(clean)
    lowered = clean.decode("utf-8", "replace").casefold()
    static_markers = [marker for marker in STATIC_POST_MARKERS if marker.casefold() in lowered]
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "boundary",
        "barrier": "BARE_POST_ID_NEEDS_CANONICAL_OR_RUNTIME",
        "post_id": post_id,
        "embed_url": embed_url,
        "http_status": got["status"],
        "content_type": got["content_type"],
        "raw_bytes": len(raw),
        "raw_sha256": sha(raw),
        "redacted_file": "embed-v2-redacted.html",
        "redacted_bytes": len(clean),
        "redacted_sha256": sha(clean),
        "token_redacted": clean != raw,
        "token_persisted": False,
        "static_post_markers": static_markers,
        "static_post_data_present": bool(static_markers),
        "observed_route": "/v2/blog/<blogIdentifier>/posts/<postId>/permalink on api.tumblr.com",
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "identity_rotated": False,
        "limitations": [
            "The embed shell is public runtime bootstrap HTML; it is not the post body, notes or reply tree.",
            "A canonical <blog>/<post_id> URL remains the supported first-party oEmbed route.",
            "Site-issued token values are redacted before writing and are never used as credentials.",
        ],
    }
    if got["error"]:
        result["error"] = got["error"]
    if args.canonical_url:
        oembed_url = "https://www.tumblr.com/oembed/1.0?" + urlencode({"url": args.canonical_url})
        oembed = fetch(oembed_url, opener, args.timeout)
        (out / "oembed-canonical.json").write_bytes(oembed["raw"])
        try:
            body = json.loads(oembed["raw"].decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = None
        result["oembed"] = {
            "url": oembed_url,
            "http_status": oembed["status"],
            "raw_bytes": len(oembed["raw"]),
            "raw_sha256": sha(oembed["raw"]),
            "resolved_url": body.get("url") if isinstance(body, dict) else None,
            "author_name": body.get("author_name") if isinstance(body, dict) else None,
            "author_url": body.get("author_url") if isinstance(body, dict) else None,
            "provider_name": body.get("provider_name") if isinstance(body, dict) else None,
        }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "barrier", "post_id", "http_status",
        "static_post_data_present", "complete")}, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="bare post URL or numeric post id")
    parser.add_argument("--canonical-url", help="optional known <blog>/<post_id> URL for oEmbed metadata")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="optional local http(s) host:port, no credentials")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
