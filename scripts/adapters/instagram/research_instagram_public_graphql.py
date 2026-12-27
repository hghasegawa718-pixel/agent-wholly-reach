"""Anonymous public Instagram GraphQL reader (comments, post, search).

Derived from the MIT-licensed single-file route published at
https://github.com/toolzerhub/instagram-scraper (verified 2026-11-22).
No account, no user cookies and no browser profile are used. The client only
uses site-issued anonymous homepage values in memory; they are never saved.
curl_cffi is vendored beside the plugin so the route is reproducible offline.
Every result is a bounded public sample with complete=false.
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

import os

import argparse
import datetime
import hashlib
import json
import re
import secrets
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit, urlunsplit

HERE = Path(__file__).resolve().parent
MEDIA_READER = _ROOT / "runtime" / "research_media_full_read.py"
VENDOR = _SKILL_ROOT / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))
try:
    from curl_cffi import requests as cffi_requests
    _CFFI_IMPORT_ERROR: Exception | None = None
except Exception as exc:  # pragma: no cover - explicit environment failure
    cffi_requests = None  # type: ignore[assignment]
    _CFFI_IMPORT_ERROR = exc

SCHEMA = "research-instagram-public-graphql-v1"
APP_ID = "936619743392459"
ASBD_ID = "359341"
DOC_POST = "25951076901259180"
DOC_COMMENTS = "27261273046856309"
DOC_SEARCH = "26300727659606513"
SHORTCODE = re.compile(r"instagram\.com/(?:[^/]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
SENSITIVE_QUERY = {
    "token", "xsec_token", "signature", "sign", "sig", "auth", "access_token",
    "refresh_token", "session", "cookie", "key", "credential", "secret",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def find(pattern: str, text: str) -> str:
    match = re.search(pattern, text)
    return next((group for group in match.groups() if group), "") if match else ""


def shortcode_of(value: str) -> str:
    match = SHORTCODE.search(value)
    return match.group(1) if match else value.strip("/")


def media_id_of(shortcode: str) -> str:
    number = 0
    for char in shortcode:
        number = number * 64 + ALPHABET.index(char)
    return str(number)


def iso(timestamp: Any) -> str | None:
    if not timestamp:
        return None
    return datetime.datetime.fromtimestamp(int(timestamp), datetime.timezone.utc).isoformat()


def collect_media_urls(node: Any, shortcode: str | None = None) -> list[dict[str, Any]]:
    """Collect public CDN media URLs from a raw GraphQL node without keeping them."""
    found: list[dict[str, Any]] = []

    def walk(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for name, item in value.items():
                walk(name, "")
                walk(item, str(name))
        elif isinstance(value, list):
            for item in value:
                walk(item, key)
        elif isinstance(value, str) and value.startswith(("http://", "https://")):
            host = urlsplit(value).netloc.lower()
            if host.endswith("cdninstagram.com") and (
                key.endswith("url") or key in {"src", "uri"}
            ):
                found.append({"shortcode": shortcode, "kind": key, "url": value})

    walk(node)
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in found:
        marker = sha_bytes(row["url"].encode("utf-8"))
        if marker not in seen:
            seen.add(marker)
            deduped.append(row)
    return deduped


def sanitize(value: Any) -> Any:
    """Keep only host+path and a digest for any URL; never persist signed values."""
    if isinstance(value, dict):
        return {key: sanitize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if isinstance(value, str) and value.startswith(("http://", "https://")):
        parts = urlsplit(value)
        if any(term in parts.path.lower() for term in SENSITIVE_QUERY):
            return "[redacted_path]"
        return {
            "host": parts.netloc,
            "path": parts.path,
            "sha256": sha_bytes(value.encode("utf-8")),
        }
    return value


class AnonymousInstagram:
    def __init__(self, proxy: str | None, timeout: int):
        if cffi_requests is None:
            raise RuntimeError(f"vendored curl_cffi is required: {_CFFI_IMPORT_ERROR}")
        proxies = {"http": proxy, "https": proxy} if proxy else None
        self.http = cffi_requests.Session(impersonate="chrome", proxies=proxies)
        self.timeout = timeout
        # Fresh anonymous values generated locally. They are not user secrets
        # and are never written to disk or included in the result.
        self.http.cookies.update({
            "csrftoken": secrets.token_hex(16),
            "ig_did": str(uuid.uuid4()).upper(),
            "mid": secrets.token_urlsafe(21)[:28],
        })
        page = self._send("GET", "https://www.instagram.com/").text
        self.tokens = {
            "lsd": find(r'"LSD",\s*\[\],\s*\{"token":"([^"]+)"\}', page),
            "jazoest": find(r'"jazoest"\s*:\s*"(\d+)"', page) or find(r"jazoest=(\d+)", page),
            "__hs": find(r'"haste_session"\s*:\s*"([^"]+)"', page),
            "__hsi": find(r'"hsi"\s*:\s*"([^"]+)"', page),
            "__rev": find(r'"__spin_r"\s*:\s*(?:"([^"]+)"|(\d+))', page),
            "__spin_b": find(r'"__spin_b"\s*:\s*"([^"]+)"', page),
            "__spin_t": find(r'"__spin_t"\s*:\s*(?:"([^"]+)"|(\d+))', page),
        }

    def _send(self, method: str, url: str, **kwargs):
        response = self.http.request(method, url, timeout=self.timeout,
                                     allow_redirects=False, **kwargs)
        if response.status_code in {301, 302, 401, 403, 429}:
            raise RuntimeError(f"instagram_http_{response.status_code}")
        if response.status_code != 200:
            raise RuntimeError(f"instagram_http_{response.status_code}")
        return response

    def _headers(self, referer: str) -> dict[str, str]:
        return {
            "x-ig-app-id": APP_ID,
            "x-asbd-id": ASBD_ID,
            "x-csrftoken": self.http.cookies.get("csrftoken") or "",
            "x-fb-lsd": self.tokens["lsd"],
            "x-ig-www-claim": "0",
            "x-requested-with": "XMLHttpRequest",
            "referer": referer,
        }

    def graphql(self, doc_id: str, name: str, route: str,
                variables: dict[str, Any], referer: str) -> dict[str, Any]:
        body: dict[str, Any] = {
            "av": "0", "__d": "www", "__user": "0", "__a": "1", "__req": "1",
            "__comet_req": "7", "dpr": "1", "__ccg": "EXCELLENT", "__crn": route,
            "lsd": self.tokens["lsd"], "fb_api_caller_class": "RelayModern",
            "fb_api_req_friendly_name": name, "server_timestamps": "true",
            "doc_id": doc_id,
            "variables": json.dumps(variables, separators=(",", ":")),
        }
        body.update({key: value for key, value in self.tokens.items()
                     if value and key.startswith("__")})
        body["jazoest"] = self.tokens["jazoest"] or "2" + str(
            sum(map(ord, self._headers("")["x-csrftoken"])))
        if self.tokens["__rev"]:
            body["__spin_r"] = self.tokens["__rev"]
        headers = {**self._headers(referer),
                   "content-type": "application/x-www-form-urlencoded",
                   "origin": "https://www.instagram.com",
                   "x-fb-friendly-name": name}
        response = self._send("POST", "https://www.instagram.com/api/graphql",
                              data=urlencode(body), headers=headers)
        data = response.json()
        if not data.get("data"):
            raise RuntimeError("instagram_no_data:" + str(data.get("errors"))[:120])
        return data


def comments(client: AnonymousInstagram, target: str, limit: int, pages_budget: int):
    code = shortcode_of(target)
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    cursor = None
    pages = 0
    exhausted = False
    raw_pages: list[dict[str, Any]] = []
    stop_reason = "page_budget"
    terminated = False
    while len(items) < limit and pages < pages_budget:
        data = client.graphql(
            DOC_COMMENTS, "PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery",
            "comet.igweb.PolarisLoggedOutDesktopWWWPostRoute",
            {"after": cursor, "first": min(50, limit - len(items)),
             "media_id": media_id_of(code)},
            f"https://www.instagram.com/p/{code}/",
        )
        raw_pages.append(sanitize(data))
        pages += 1
        media = data.get("data", {}).get("xig_polaris_media") or {}
        connection = media.get("comments_connection") or {}
        edges = connection.get("edges") or []
        if not edges:
            exhausted = True
            stop_reason = "empty_page"
            terminated = True
            break
        for edge in edges:
            node = edge.get("node") or {}
            key = str(node.get("pk") or node.get("id") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            items.append({
                "id": key,
                "text": node.get("text"),
                "created_at": iso(node.get("created_at")),
                "like_count": node.get("comment_like_count"),
                "reply_count_hint": node.get("child_comment_count"),
                "username": (node.get("user") or {}).get("username"),
                "user_is_verified": (node.get("user") or {}).get("is_verified"),
            })
        page_info = connection.get("page_info") or {}
        next_cursor = page_info.get("end_cursor")
        if not next_cursor or not page_info.get("has_next_page"):
            stop_reason = "cursor_exhausted"
            exhausted = True
            terminated = True
            break
        if next_cursor == cursor:
            stop_reason = "repeated_cursor"
            exhausted = True
            terminated = True
            break
        cursor = next_cursor
    if not terminated:
        stop_reason = "item_budget" if len(items) >= limit else "page_budget"
    return items, {"pages": pages, "cursor_exhausted": exhausted,
                   "stop_reason": stop_reason}, raw_pages, []


def post(client: AnonymousInstagram, target: str):
    code = shortcode_of(target)
    data = client.graphql(
        DOC_POST, "PolarisPostRootQuery", "comet.igweb.PolarisPostRoute",
        {"shortcode": code, "__relay_internal__pv__PolarisIsLoggedInrelayprovider": False},
        f"https://www.instagram.com/p/{code}/",
    )
    payload = sanitize(data)
    items = (((data.get("data") or {}).get("xdt_api__v1__media__shortcode__web_info") or {})
             .get("items") or [])
    normalized = []
    pending_media = []
    for item in items:
        pending_media.extend(collect_media_urls(item, code))
        normalized.append({
            "id": str(item.get("id")) if item.get("id") is not None else None,
            "shortcode": item.get("shortcode"),
            "media_type": item.get("media_type"),
            "product_type": item.get("product_type"),
            "caption": (item.get("caption") or {}).get("text"),
            "taken_at": iso(item.get("taken_at")),
            "like_count": item.get("like_count"),
            "comment_count": item.get("comment_count"),
            "username": (item.get("user") or {}).get("username"),
            "location": item.get("location"),
            "media_urls_redacted": sanitize({
                key: item.get(key) for key in ("thumbnail_url", "video_url")
                if item.get(key)
            }),
            "carousel_count": len(item.get("carousel_media") or []),
        })
    return normalized, {"pages": 1, "cursor_exhausted": True}, [payload], pending_media


def search(client: AnonymousInstagram, keyword: str, limit: int):
    items: list[dict[str, Any]] = []
    pending_media: list[dict[str, Any]] = []
    cursor = None
    pages = 0
    exhausted = False
    raw_pages: list[dict[str, Any]] = []
    while len(items) < limit and pages < 20:
        variables = {"debug": None, "include_description": True, "keyword": keyword,
                     "media_count": 12, "related_keywords_count": 10}
        if cursor:
            variables["after"] = cursor
        data = client.graphql(
            DOC_SEARCH, "PolarisSearchQuery", "comet.igweb.PolarisSearchRoute",
            variables, "https://www.instagram.com/explore/",
        )
        raw_pages.append(sanitize(data))
        pages += 1
        media = (((data.get("data") or {}).get("xdt_api__v1__discover_search") or {})
                 .get("media") or {})
        edges = media.get("edges") or []
        if not edges:
            exhausted = True
            break
        for edge in edges:
            node = edge.get("node") or {}
            pending_media.extend(collect_media_urls(node, node.get("code")))
            items.append({
                "shortcode": node.get("code"),
                "id": str(node.get("id")) if node.get("id") is not None else None,
                "caption": (node.get("caption") or {}).get("text"),
                "username": (node.get("user") or {}).get("username"),
                "media_urls_redacted": sanitize({
                    key: node.get(key) for key in ("thumbnail_src", "video_url")
                    if node.get(key)
                }),
            })
        page_info = media.get("page_info") or {}
        cursor = page_info.get("end_cursor")
        if not page_info.get("has_next_page") or not cursor:
            exhausted = True
            break
    return items[:limit], {"pages": pages, "cursor_exhausted": exhausted}, raw_pages, pending_media


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    if out.exists() and any(out.iterdir()):
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_not_empty"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    client = AnonymousInstagram(args.proxy or None, args.timeout)
    if args.mode == "comments":
        items, paging, raw_pages, pending_media = comments(client, args.target, args.limit, args.pages)
    elif args.mode == "post":
        items, paging, raw_pages, pending_media = post(client, args.target)
    else:
        items, paging, raw_pages, pending_media = search(client, args.target, args.limit)
    raw_hashes = []
    for index, payload in enumerate(raw_pages):
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        payload_bytes = raw + b"\n"
        (out / f"raw-{index:02d}.json").write_bytes(payload_bytes)
        raw_hashes.append(sha_bytes(payload_bytes))
    media_reads: list[dict[str, Any]] = []
    if args.read_media and pending_media:
        for index, media in enumerate(pending_media[:args.max_media]):
            if not isinstance(media.get("url"), str):
                media_reads.append({"shortcode": media.get("shortcode"),
                                    "kind": media.get("kind"), "ok": False,
                                    "reason": "url_not_a_string"})
                continue
            media_dir = out / f"media-{index:02d}"
            media_dir.mkdir(exist_ok=True)
            command = [sys.executable, str(MEDIA_READER), "--url", media["url"],
                       "--output-dir", str(media_dir), "--proxy", args.proxy,
                       "--max-filesize-mb", str(args.max_media_mb),
                       "--max-duration-seconds", str(args.max_media_seconds),
                       "--frame-count", str(args.frame_count),
                       "--asr-seconds", str(args.asr_seconds)]
            try:
                proc = subprocess.run(command, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace",
                                      timeout=args.timeout + 240)
                summary = json.loads(proc.stdout) if proc.stdout.strip() else None
                if isinstance(summary, dict):
                    summary.pop("url", None)
                media_reads.append({"shortcode": media.get("shortcode"),
                                    "kind": media.get("kind"),
                                    "output_dir": media_dir.name,
                                    "ok": proc.returncode == 0 and bool(summary),
                                    "summary": summary})
            except Exception as exc:
                media_reads.append({"shortcode": media.get("shortcode"),
                                    "kind": media.get("kind"), "ok": False,
                                    "reason": type(exc).__name__})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "mode": args.mode,
        "target_sha256": sha_bytes(args.target.encode("utf-8")),
        "target_host_path_only": True, "items": items, "item_count": len(items),
        "paging": paging, "raw_sha256": raw_hashes,
        "media_reads": media_reads, "media_discovered": len(pending_media),
        "media_read_budget": args.max_media,
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Anonymous logged-out GraphQL returns a bounded public sample; no full-tree claim is made.",
            "Site-issued anonymous homepage values live in memory only and are never written to disk.",
            "Signed media URLs are replaced by host, path and SHA-256; their query values are not persisted.",
            "child_comment_count is present but null in every observed logged-out comment node; REST child-comments requests redirect to the login page, so reply trees are not reconstructed.",
            "The earlier fixed 30-page budget was an adapter limit, not an endpoint limit; the explicit --pages budget now records the real stop reason.",
            "Discovered media is downloaded by the bundled reader under an explicit budget; visual and audio semantics still require direct model review, so complete=false.",
        ],
    }
    marker = out / "instagram-public-graphql-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "ok": True, "mode": args.mode,
                      "item_count": len(items), "raw_sha256": raw_hashes,
                      "result_sha256": sha_bytes(marker.read_bytes()),
                      "complete": False}))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["comments", "post", "search"], required=True)
    parser.add_argument("--target", required=True,
                        help="shortcode/post URL for comments or post, keyword for search")
    parser.add_argument("--limit", type=int, default=5000)
    parser.add_argument("--pages", type=int, default=160,
                        help="Maximum anonymous comment pages before stopping; the endpoint may end earlier.")
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--read-media", action="store_true",
                        help="Download discovered post/search media with the bundled reader")
    parser.add_argument("--max-media", type=int, default=2)
    parser.add_argument("--max-media-mb", type=int, default=100)
    parser.add_argument("--max-media-seconds", type=int, default=600)
    parser.add_argument("--frame-count", type=int, default=6)
    parser.add_argument("--asr-seconds", type=int, default=60)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
