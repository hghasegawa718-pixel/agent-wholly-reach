"""Bounded anonymous comment samples from ZocialComment's public guest export BFF.

The site's own export form posts a public post URL to /api/guest-export/count,
then /api/guest-export/start-free, polls the token and serves a bounded JSON
sample. No login, cookie, token, browser profile, email or payment is used.
The free sample is capped by the service (observed 100 rows) and never claims
a complete thread; platform counts are hints only.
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
import time
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-zocialcomment-comments-v1"
BASE = "https://zocialcomment.com"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/157.0.0.0 Safari/537.36"
URL_PATTERNS = {
    "facebook": r"(?:facebook\.com/[^/\s]+/(?:posts|videos|reels)/|fb\.watch/|facebook\.com/reel/)",
    "instagram": r"instagram\.com/(?:p|reel|reels)/[^/\s]+",
    "tiktok": r"tiktok\.com/@?[^/\s]+/video/\d+",
    "youtube": r"(?:youtube\.com/watch\?v=|youtu\.be/)[\w-]{6,}",
    "reddit": r"reddit\.com/r/[^/\s]+/comments/[^/\s]+",
    "x": r"(?:x|twitter)\.com/[^/\s]+/status/\d+",
    "threads": r"threads\.net/@?[^/\s]+/post/[^/\s]+",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def infer_platform(url: str) -> str | None:
    host = (urlparse(url).hostname or "").lower()
    for platform, pattern in URL_PATTERNS.items():
        if host.endswith("facebook.com") or host.endswith("fb.watch"):
            return "facebook"
        if host.endswith("instagram.com"):
            return "instagram"
        if host.endswith("tiktok.com"):
            return "tiktok"
        if host.endswith("youtube.com") or host.endswith("youtu.be"):
            return "youtube"
        if host.endswith("reddit.com") or host.endswith("redd.it"):
            return "reddit"
        if host.endswith("x.com") or host.endswith("twitter.com"):
            return "x"
        if host.endswith("threads.net"):
            return "threads"
        if re.search(pattern, url):
            return platform
    return None


def make_fetch(proxy: str | None, timeout: int) -> Callable[[str, str, dict[str, Any] | None], tuple[int, str]]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = build_opener(*handlers)

    def fetch(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, str]:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Origin": BASE,
            "Referer": BASE + "/",
        }
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        request = Request(BASE + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def call_json(fetch: Callable, method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any] | None, str]:
    status, text = fetch(method, path, payload)
    try:
        parsed = json.loads(text) if text else None
    except ValueError:
        parsed = None
    return status, parsed if isinstance(parsed, dict) else None, text


def normalize_comment(row: dict[str, Any], url: str, platform: str) -> dict[str, Any]:
    reactions = {key: row.get(key) for key in (
        "reactions_like", "reactions_love", "reactions_haha", "reactions_wow",
        "reactions_sad", "reactions_anger", "reactions_care",
    ) if key in row}
    user = row.get("user")
    if not isinstance(user, dict):
        user = {}
    return {
        "id": row.get("id") or row.get("pk") or row.get("strong_id__"),
        "body": row.get("text") or row.get("body"),
        "author": row.get("author_name") or row.get("author") or user.get("username"),
        "author_id": row.get("author_id") or user.get("id") or user.get("pk") or row.get("user_id"),
        "created_at": row.get("created_at"),
        "reply_to_id": row.get("reply_to_id") or "",
        "reply_count": row.get("reply_count", row.get("child_comment_count")),
        "child_preview_count": len(row.get("preview_child_comments") or []),
        "has_more_child_preview": bool(row.get("has_more_head_child_comments")),
        "reactions": reactions,
        "source_url": url,
        "platform": platform,
    }


def export(args: argparse.Namespace, platform: str, fetch: Callable) -> dict[str, Any]:
    code, count_body, count_text = call_json(fetch, "POST", "/api/guest-export/count", {"urls": [args.url]})
    if code != 200 or not count_body or count_body.get("status") != "success":
        return {"status": "failed", "stage": "count", "http_status": code,
                "error": (count_body or {}).get("statusMessage") or f"zocial_http_{code}",
                "raw": {"count": count_text}}
    data = count_body.get("data") or {}
    ids = data.get("ids") or []
    token = data.get("downloadToken")
    if not ids or not token:
        return {"status": "failed", "stage": "count", "error": "guest_export_identity_missing",
                "raw": {"count": count_text}}
    raw = {"count": count_text}
    code, start_body, start_text = call_json(
        fetch, "POST", "/api/guest-export/start-free", {"guestExportIds": ids}
    )
    raw["start_free"] = start_text
    if code != 200 or not start_body or start_body.get("status") != "success":
        return {"status": "failed", "stage": "start_free", "http_status": code,
                "error": (start_body or {}).get("statusMessage") or f"zocial_http_{code}",
                "download_token_value": token, "raw": raw}
    token = (start_body.get("data") or {}).get("downloadToken") or token
    status_body = None
    for attempt in range(max(1, args.poll_attempts)):
        code, status_body, status_text = call_json(fetch, "GET", f"/api/guest-export/{token}")
        raw[f"status_{attempt}"] = status_text
        if code != 200 or not status_body:
            return {"status": "failed", "stage": "status", "http_status": code,
                    "error": f"zocial_http_{code}",
                    "download_token_value": token, "raw": raw}
        state = (status_body.get("data") or {}).get("status")
        if state in {"COMPLETED", "FAILED"}:
            break
        if attempt + 1 < args.poll_attempts:
            time.sleep(max(0, args.poll_interval))
    else:
        state = "TIMEOUT"
    if state != "COMPLETED":
        return {"status": "failed", "stage": "status", "error": f"zocial_state_{state}",
                "download_token_value": token, "raw": raw}
    code, _, download_text = call_json(
        fetch, "GET",
        f"/api/guest-export/{token}/download?format=json&mode=raw&includeReplies=1",
    )
    raw["download"] = download_text
    if code != 200:
        return {"status": "failed", "stage": "download", "http_status": code,
                "error": f"zocial_http_{code}",
                "download_token_value": token, "raw": raw}
    try:
        rows = json.loads(download_text)
    except ValueError:
        return {"status": "failed", "stage": "download", "error": "zocial_invalid_json",
                "download_token_value": token, "raw": raw}
    if not isinstance(rows, list):
        return {"status": "failed", "stage": "download", "error": "zocial_rows_absent",
                "download_token_value": token, "raw": raw}
    comments = [normalize_comment(row, args.url, platform) for row in rows if isinstance(row, dict)]
    return {
        "status": "ok" if comments else "failed",
        "stage": "done",
        "comments": comments,
        "comments_returned": len(comments),
        "reported_count": data.get("totalComments"),
        "reported_reply_count": data.get("totalReplies"),
        "download_token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "download_token_value": token,
        "raw": raw,
    }


def redact_transient_token(text: str, token: str | None) -> str:
    """Remove a transient guest download token from a saved raw response."""
    if not token:
        return text
    return text.replace(token, "<redacted>")


def run(args: argparse.Namespace) -> dict[str, Any]:
    platform = args.platform or infer_platform(args.url)
    out = Path(args.output_dir).resolve()
    marker = out / "zocialcomment-result.json"
    if not args.send:
        return {
            "schema": SCHEMA, "status": "planned", "service": "zocialcomment_public_guest_export",
            "platform": platform, "url": args.url, "network_calls": 0,
            "endpoints": ["/api/guest-export/count", "/api/guest-export/start-free",
                          "/api/guest-export/{token}", "/api/guest-export/{token}/download"],
            "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                    "email_sent": False, "payment_used": False},
            "note": "Add --send to perform one anonymous guest export; free sample is bounded.",
        }
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    if platform is None:
        return {"schema": SCHEMA, "status": "failed", "error": "unsupported_public_url",
                "platform": platform, "url": args.url}
    result = export(args, platform, make_fetch(args.proxy, args.timeout))
    out.mkdir(parents=True, exist_ok=True)
    raw = result.pop("raw", {})
    transient = result.get("download_token_sha256")
    token = result.pop("download_token_value", None)
    for name, text in raw.items():
        (out / f"raw-{name}.json").write_text(redact_transient_token(text, token) + "\n", encoding="utf-8")
    payload = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "service": "zocialcomment_public_guest_export",
        "service_base": BASE,
        "status": result.get("status", "failed"),
        "stage": result.get("stage"),
        "error": result.get("error"),
        "platform": platform,
        "url": args.url,
        "comments": result.get("comments") or [],
        "comments_returned": result.get("comments_returned", 0),
        "reported_count_hint": result.get("reported_count"),
        "reported_reply_count_hint": result.get("reported_reply_count"),
        "download_token_sha256": result.get("download_token_sha256"),
        "proxy_used": bool(args.proxy),
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False, "email_sent": False,
                                "payment_used": False, "automatic_retries": 0},
        "pagination": {"complete": False,
                       "reason": "public service free sample; platform counts are hints only",
                       "sample_rows_observed": 100},
        "raw_files": sorted(f"raw-{name}.json" for name in raw),
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--platform", choices=tuple(URL_PATTERNS))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--poll-attempts", type=int, default=12)
    parser.add_argument("--poll-interval", type=int, default=5)
    parser.add_argument("--send", action="store_true")
    payload = run(parser.parse_args())
    print(json.dumps({key: value for key, value in payload.items() if key not in ("comments", "raw", "raw_files")},
                     ensure_ascii=True))


if __name__ == "__main__":
    main()
