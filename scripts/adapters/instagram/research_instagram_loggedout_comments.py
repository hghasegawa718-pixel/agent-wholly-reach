"""Read public Instagram comments through a fresh logged-out web session.

The bundled MIT ``instagram_scraper`` opens a brand-new anonymous visitor
session, extracts only site-issued page tokens in memory, and follows the
site's own logged-out GraphQL comment cursor. This adapter never reads a user
cookie, token, browser profile or login state, never solves a challenge, and
never stores the visitor tokens. Every GraphQL page is retained as a SHA-256
receipt plus bounded metadata; results are samples with complete=false.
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
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-instagram-loggedout-comments-v1"
HERE = Path(__file__).resolve().parent
ASSET = _SKILL_ROOT / "assets" / "instagram-loggedout-1.6.154" / "instagram_scraper.py"
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")
POST_RE = re.compile(r"^(?:https?://(?:www\.)?instagram\.com/(?:p|reel|reels)/)?([A-Za-z0-9_-]{5,30})/?$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_vendor() -> Any:
    if not ASSET.is_file():
        raise SystemExit("bundled instagram_scraper asset missing")
    spec = importlib.util.spec_from_file_location("ig_loggedout_vendor", ASSET)
    if spec is None or spec.loader is None:
        raise SystemExit("bundled instagram_scraper cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def build_result(post: str, limit: int, rows: list[dict[str, Any]], receipts: list[dict[str, Any]],
                 proxy_used: bool) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "failed",
        "post": post,
        "limit": limit,
        "unique_comments": len({str(row.get("id") or "") for row in rows if row.get("id")}),
        "comments_returned": len(rows),
        "pages": len(receipts),
        "proxy_used": proxy_used,
        "authentication": "none",
        "user_credentials_read": False,
        "cookies_read": False,
        "browser_profile_read": False,
        "captcha_solved": False,
        "licensed_route": False,
        "complete": False,
        "receipts": receipts,
        "comments": rows,
        "limitations": [
            "Logged-out GraphQL exposes a public anonymous window; platform totals and hidden replies are not proven.",
            "Site-issued visitor values exist only in the fresh session and are never written to the receipt.",
            "Child replies are not requested; a reply_count of zero in the page payload is not global proof.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", required=True, help="public Instagram /p/ or /reel/ URL, or shortcode")
    parser.add_argument("--limit", type=int, default=100, help="maximum root comments (1-5000)")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None, help="optional anonymous http(s) proxy host:port")
    args = parser.parse_args(argv)
    match = POST_RE.match(args.post.strip())
    if not match:
        parser.error("--post must be a public Instagram post URL or shortcode")
    if not 1 <= args.limit <= 5000:
        parser.error("--limit must be between 1 and 5000")
    if args.proxy and not PROXY_RE.match(args.proxy):
        parser.error("--proxy must be http://host:port or https://host:port without credentials")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "instagram-loggedout-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    vendor = load_vendor()
    try:
        client = vendor.Instagram(proxy=args.proxy)
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "anonymous_session_unavailable",
                          "detail": type(exc).__name__}))
        return 2
    receipts: list[dict[str, Any]] = []
    original_graphql = client.graphql

    def traced_graphql(doc_id: str, name: str, route: str, variables: dict[str, Any], referer: str):
        payload = original_graphql(doc_id, name, route, variables, referer)
        media = (payload or {}).get("xig_polaris_media") or {}
        conn = media.get("comments_connection") or {}
        page = conn.get("page_info") or {}
        edges = conn.get("edges") or []
        receipts.append({
            "name": name,
            "route": route,
            "first": variables.get("first"),
            "media_id_present": bool(variables.get("media_id")),
            "edges": len(edges),
            "has_next_page": bool(page.get("has_next_page")),
            "cursor_sha256": sha256(str(page.get("end_cursor") or "")),
            "response_sha256": sha256(json.dumps(payload or {}, ensure_ascii=False, sort_keys=True)),
        })
        return payload

    client.graphql = traced_graphql
    try:
        rows = client.comments(match.group(1), args.limit)
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "comments_unavailable", "detail": type(exc).__name__}))
        return 2
    result = build_result(match.group(1), args.limit, rows, receipts, bool(args.proxy))
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "comments_returned",
                                            "unique_comments", "pages", "complete")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
