"""Read anonymous Instagram comments from the logged-out post SSR payload over plain HTTP.

The public post page ships a Relay __bbox JSON script containing a
comments_connection. This adapter requests that page with ordinary browser
headers and no credentials, then extracts the server-rendered comment nodes
and the page_info cursor. No user cookie, token, login state or browser
profile is read. GraphQL pagination still returns a logged-out shell, so the
result is a bounded first-page sample and is always marked complete=false.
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

SCHEMA = "research-instagram-http-comments-v1"
POST_RE = re.compile(r"https://(?:www\.)?instagram\.com/(?:p|reel|reels)/([A-Za-z0-9_-]+)")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,fa;q=0.8",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}
SCRIPT_RE = re.compile(
    r"<script[^>]*type=\"application/json\"[^>]*>([\s\S]*?)</script>", re.I
)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalize(node: dict[str, Any]) -> dict[str, Any] | None:
    if not isinstance(node, dict):
        return None
    identifier = str(node.get("pk") or node.get("id") or "").strip()
    text = node.get("text")
    if not identifier or not text:
        return None
    user = node.get("user") or node.get("owner") or {}
    author = user.get("username") if isinstance(user, dict) else None
    parent = node.get("parent_comment_id")
    return {
        "id": identifier,
        "text": text,
        "author": author,
        "author_id": str(user.get("pk") or user.get("id")) if isinstance(user, dict) and (user.get("pk") or user.get("id")) else None,
        "created_at": node.get("created_at"),
        "likes": node.get("comment_like_count"),
        "parent_id": str(parent) if parent else None,
        "reply_count_hint": node.get("child_comment_count"),
    }


def parse_ssr_html(html: str) -> dict[str, Any]:
    comments: list[dict[str, Any]] = []
    seen: set[str] = set()
    connections: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            connection = value.get("comments_connection")
            if isinstance(connection, dict) and isinstance(connection.get("edges"), list):
                page_info = connection.get("page_info")
                connections.append({
                    "edges": len(connection["edges"]),
                    "page_info": page_info if isinstance(page_info, dict) else None,
                })
                for edge in connection["edges"]:
                    row = normalize(edge.get("node") if isinstance(edge, dict) else None)
                    if row and row["id"] not in seen:
                        seen.add(row["id"])
                        comments.append(row)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    for raw_script in SCRIPT_RE.findall(html):
        if "comments_connection" not in raw_script:
            continue
        try:
            walk(json.loads(raw_script))
        except (ValueError, TypeError):
            continue
    return {"comments": comments, "connections": connections}


def fetch_html(url: str, proxy: str | None, timeout: int) -> tuple[int, bytes, str]:
    import requests

    proxies = {"http": proxy, "https": proxy} if proxy else None
    response = requests.get(url, headers=HEADERS, proxies=proxies, timeout=timeout)
    return response.status_code, response.content, response.url


def run(args: argparse.Namespace) -> int:
    match = POST_RE.search(args.url or "")
    if not match:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "public_instagram_post_url_required"}))
        return 2
    shortcode = match.group(1)
    output = Path(args.output_dir).resolve()
    marker = output / "instagram-http-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2

    status, body, final_url = fetch_html(args.url, args.proxy, args.timeout)
    parsed = parse_ssr_html(body.decode("utf-8", errors="replace"))
    output.mkdir(parents=True, exist_ok=True)
    html_file = output / "instagram-post.html"
    html_file.write_bytes(body)
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if parsed["comments"] else "failed",
        "shortcode": shortcode,
        "url": args.url,
        "final_url": final_url,
        "http_status": status,
        "comments": parsed["comments"],
        "comments_returned": len(parsed["comments"]),
        "connections": parsed["connections"],
        "proxy_used": bool(args.proxy),
        "complete": False,
        "cookies_read": False,
        "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "The Relay SSR payload is a bounded logged-out comment window.",
            "Anonymous GraphQL pagination returns a logged-out shell; cursor values are evidence, not proof of more readable comments.",
            "No user cookie, token, login state or browser profile is read.",
        ],
        "files": [{"relative_path": html_file.name, "bytes": html_file.stat().st_size, "sha256": sha256(body)}],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("schema", "status", "shortcode", "http_status", "comments_returned", "complete")}))
    return 0 if result["status"] == "ok" else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=45)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
