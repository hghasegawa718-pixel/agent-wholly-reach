"""Anonymous TikTok signed comment/reply reader with a vendored MIT scraper.

Uses the site's own signed web API through one fixed caller-supplied proxy.
No login, user cookie, token, browser profile, CAPTCHA bypass, identity
rotation or proxy rotation. All results are bounded samples (complete=false).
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
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
VENDOR = SKILL_ROOT / "assets" / "vendor" / "omkar-tiktok-scraper-1.0"
WHEEL = (SKILL_ROOT / "assets" / "agent-reach" / "wheels" /
         "curl_cffi-0.17.0-cp310-abi3-win_amd64.whl")
SCHEMA = "research-tiktok-signed-comments-v1"
VIDEO_ID = re.compile(r"(?<!\d)(\d{15,25})(?!\d)")
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def bootstrap_curl() -> None:
    try:
        import curl_cffi  # noqa: F401
        return
    except ImportError:
        pass
    awr_vendor = SKILL_ROOT / "vendor"
    if (awr_vendor / "curl_cffi" / "__init__.py").is_file():
        sys.path.insert(0, str(awr_vendor))
        return
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("curl-cffi-0170")
    if not (base / "curl_cffi" / "__init__.py").is_file():
        wheel = WHEEL
        if not wheel.is_file():
            for cand in (
                SKILL_ROOT.parent / "deep-research-loop" / "assets" / "agent-reach" / "wheels" / WHEEL.name,
                Path.home() / ".codex" / "skills" / "deep-research-loop" / "assets" / "agent-reach" / "wheels" / WHEEL.name,
            ):
                if cand.is_file():
                    wheel = cand
                    break
        if not wheel.is_file():
            raise SystemExit("bundled curl_cffi wheel is required")
        safe_extract_zip(wheel, base, ready_marker="curl_cffi/__init__.py")
    sys.path.insert(0, str(base))


def import_scraper(proxy: str | None):
    if not VENDOR.is_dir():
        raise SystemExit("vendored omkar-tiktok-scraper is required")
    # The upstream config reads this variable at import time. A single fixed
    # proxy is passed straight through; the adapter never rotates it.
    os.environ["TIKTOK_PROXY"] = proxy or ""
    sys.path.insert(0, str(VENDOR))
    import config
    import tiktok.videos as videos
    config.SESSIONS_PER_COUNTRY = 1
    return videos


def project(row: dict[str, Any]) -> dict[str, Any]:
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    return {
        "id": str(row.get("id") or ""),
        "text": row.get("text") or "",
        "created_at": row.get("created_at"),
        "like_count": row.get("like_count"),
        "reply_count": row.get("reply_count"),
        "parent_comment_id": str(row.get("parent_comment_id") or ""),
        "replied_to_comment_id": str(row.get("replied_to_comment_id") or ""),
        "language": row.get("language"),
        "author": {
            "id": str(user.get("id") or ""),
            "unique_id": user.get("unique_id") or user.get("uniqueId") or "",
            "nickname": user.get("nickname") or "",
        },
    }


def video_ref(value: str, videos) -> dict[str, str]:
    match = VIDEO_ID.search(value)
    if match and len(match.group(1)) >= 18:
        return {"id": match.group(1)}
    return {"short_link": value}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY_RE.fullmatch(args.proxy):
        print(json.dumps({"status": "failed", "error": "bad_proxy"}, ensure_ascii=True))
        return 2
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "result.json"
    if marker.exists():
        print(json.dumps({"status": "failed", "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    bootstrap_curl()
    videos = import_scraper(args.proxy)
    ref = video_ref(args.video, videos)
    video_id = str(videos.video_id(ref, country=args.country))
    lines: list[str] = []
    comments: dict[str, dict[str, Any]] = {}
    replies: dict[str, dict[str, Any]] = {}
    root_hint = 0
    cursor: Any = None
    comment_pages = 0
    comments_error = None
    last_nonempty_cursor: Any = None
    empty_streak = 0
    if args.no_sweep:
        visits = [None] * args.max_comment_pages
    else:
        visits = list(range(0, args.max_cursor + 1, args.stride))[:args.max_comment_pages]
    for cursor in visits:
        request_cursor = cursor or 0
        try:
            page = videos.get_comments(ref, cursor=request_cursor, country=args.country)
        except Exception as exc:
            comments_error = f"{type(exc).__name__}: {exc}"
            break
        rows = [project(row) for row in page.get("comments", [])]
        fresh = 0
        for row in rows:
            if row["id"] and row["id"] not in comments:
                fresh += 1
                comments[row["id"]] = row
        root_hint = int(page.get("total_count") or root_hint or 0)
        comment_pages += 1
        if rows:
            last_nonempty_cursor = request_cursor
            empty_streak = 0
        else:
            empty_streak += 1
        lines.append(json.dumps({"kind": "comments", "page": comment_pages,
                                 "request_cursor": request_cursor,
                                 "returned": len(rows), "fresh": fresh,
                                 "total_hint": root_hint,
                                 "endpoint_next_cursor": page.get("next_cursor"),
                                 "endpoint_has_more": page.get("has_more"),
                                 "rows": rows}, ensure_ascii=False, sort_keys=True))
        if args.no_sweep:
            if not rows or not page.get("has_more"):
                break
            nxt = page.get("next_cursor")
            if not nxt or nxt == cursor:
                break
            cursor = nxt
        elif empty_streak >= args.empty_stop:
            break
    reply_targets = [row for row in comments.values() if int(row.get("reply_count") or 0) > 0]
    reply_targets.sort(key=lambda row: int(row.get("reply_count") or 0), reverse=True)
    reply_errors = 0
    reply_pages = 0
    targeted = 0
    for root in reply_targets[:args.max_reply_roots]:
        root_id = root["id"]
        targeted += 1
        r_cursor: Any = None
        seen_here: set[str] = set()
        for page_no in range(args.max_reply_pages):
            try:
                page = videos.get_comment_replies(ref, root_id, cursor=r_cursor, country=args.country)
            except Exception as exc:
                reply_errors += 1
                lines.append(json.dumps({"kind": "replies", "root_id": root_id, "page": page_no + 1,
                                         "status": "failed", "error": type(exc).__name__},
                                        ensure_ascii=False, sort_keys=True))
                break
            rows = [project(row) for row in page.get("replies", [])]
            reply_pages += 1
            fresh = 0
            for row in rows:
                if row["id"] and row["id"] not in seen_here:
                    fresh += 1
                    seen_here.add(row["id"])
                    replies[row["id"]] = row
            lines.append(json.dumps({"kind": "replies", "root_id": root_id, "page": page_no + 1,
                                     "returned": len(rows), "fresh": fresh,
                                     "total_hint": page.get("total_count"),
                                     "rows": rows}, ensure_ascii=False, sort_keys=True))
            if not rows or not fresh or not page.get("has_more"):
                break
            nxt = page.get("next_cursor")
            if not nxt or nxt == r_cursor:
                break
            r_cursor = nxt
    receipt_path = out / "pages.ndjson"
    receipt_path.write_text("\n".join(lines) + "\n" if lines else "", encoding="utf-8")
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "video_id": video_id,
        "route": "vendored-omkar-tiktok-scraper-signed-web-api",
        "proxy_used": bool(args.proxy),
        "proxy_rotation": False,
        "authentication": "anonymous",
        "cookie_file_read": False,
        "token_read": False,
        "browser_profile_read": False,
        "captcha_solved": False,
        "identity_rotation": False,
        "automatic_retries": 0,
        "root_hint": root_hint,
        "comment_pages": comment_pages,
        "comment_scan": {
            "mode": "legacy_has_more" if args.no_sweep else "fixed_cursor_sweep",
            "stride": None if args.no_sweep else args.stride,
            "max_cursor": None if args.no_sweep else args.max_cursor,
            "empty_stop": None if args.no_sweep else args.empty_stop,
            "last_nonempty_cursor": last_nonempty_cursor,
            "empty_streak_at_stop": empty_streak,
        },
        "comments_read": len(comments),
        "reply_roots_with_hint": len(reply_targets),
        "reply_roots_targeted": targeted,
        "reply_pages": reply_pages,
        "replies_read": len(replies),
        "comments_error": comments_error,
        "reply_errors": reply_errors,
        "complete": False,
        "comments": list(comments.values()),
        "replies": list(replies.values()),
        "limitations": [
            "The site's total is a hint; anonymous signed endpoints expose a bounded window, not a full tree.",
            "Only one fixed caller-supplied egress is used; no proxy rotation or user identity is involved.",
            "Signed query values and site-issued session values are kept in memory and are not written to receipts.",
            "Reply-to-reply and hidden or deleted nodes remain unknown.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema": "research-tiktok-signed-comments-manifest-v1",
        "adapter_sha256": sha_bytes(HERE.joinpath(Path(__file__).name).read_bytes()),
        "vendored_scraper": {
            "path": "assets/vendor/omkar-tiktok-scraper-1.0",
            "files": sorted(p.relative_to(VENDOR).as_posix() for p in VENDOR.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"),
            "sha256": sha_bytes(b"".join(sorted(p.read_bytes() for p in VENDOR.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"))),
        },
        "receipt": {"path": "pages.ndjson", "bytes": receipt_path.stat().st_size,
                    "sha256": sha_bytes(receipt_path.read_bytes())},
        "result": {"path": "result.json", "sha256": sha_bytes(marker.read_bytes())},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("video_id", "root_hint", "comment_pages", "comments_read",
                                            "reply_roots_targeted", "reply_pages", "replies_read",
                                            "comments_error", "reply_errors")} | {"manifest_receipt_sha256": manifest["receipt"]["sha256"]}, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True, help="TikTok URL or numeric video id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--country", default="us")
    parser.add_argument("--max-comment-pages", type=int, default=60)
    parser.add_argument("--no-sweep", action="store_true", help="use the older has_more cursor loop")
    parser.add_argument("--stride", type=int, default=50)
    parser.add_argument("--max-cursor", type=int, default=3000)
    parser.add_argument("--empty-stop", type=int, default=5)
    parser.add_argument("--max-reply-roots", type=int, default=200)
    parser.add_argument("--max-reply-pages", type=int, default=10)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())

