"""Read bounded public TikTok comments through the site's anonymous JSON API.

The 1.4.8 proxy exit passed the public page JS challenge, and the same public
comment endpoints returned status_code=0 with real comment objects. This
adapter reads only those anonymous endpoints; no cookies, tokens, signatures,
browser profiles or login state are used. Replies are a bounded sample.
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
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-tiktok-comments-v2"
LIST = "https://www.tiktok.com/api/comment/list/"
REPLY = "https://www.tiktok.com/api/comment/list/reply/"
MIRROR_DETAIL = "https://www.tikwm.com/api/"
MIRROR_LIST = "https://www.tikwm.com/api/comment/list"
MIRROR_REPLY = "https://www.tikwm.com/api/comment/reply"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
VIDEO_ID = re.compile(r"^[0-9]{1,25}$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_video(value: str) -> str:
    text = value.strip()
    if VIDEO_ID.fullmatch(text):
        return text
    parsed = urlsplit(text)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("public_https_tiktok_url_required")
    if (parsed.hostname or "").casefold() not in {"tiktok.com", "www.tiktok.com"}:
        raise ValueError("tiktok_host_required")
    parts = [part for part in parsed.path.split("/") if part]
    for index, part in enumerate(parts):
        if part == "video" and index + 1 < len(parts) and VIDEO_ID.fullmatch(parts[index + 1]):
            return parts[index + 1]
    raise ValueError("video_id_not_found_in_url")


def fetch(url: str, video_id: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    if proxy and not PROXY.fullmatch(proxy):
        raise ValueError("proxy_must_be_http_host_port")
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": f"https://www.tiktok.com/video/{video_id}",
        "Accept-Language": "en-US,en;q=0.8",
    })
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000],
                    "error": None, "url": url}
    except HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(4096), "url": url,
                "error": {"type": "http_error", "code": exc.code}}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"", "url": url,
                "error": {"type": type(exc).__name__, "detail": str(exc)[:200]}}


def classify(response: dict[str, Any], payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if response["error"]:
        return {"code": "UPSTREAM_ERROR", "message": response["error"]}
    if response["http_status"] != 200:
        return {"code": "UPSTREAM_ERROR", "message": f"http_{response['http_status']}"}
    if not isinstance(payload, dict):
        return {"code": "INVALID_UPSTREAM_RESPONSE"}
    if payload.get("status_code") not in (0, None):
        return {"code": "UPSTREAM_ERROR",
                "message": {"status_code": payload.get("status_code"),
                            "status_msg": payload.get("status_msg")}}
    return None


def payload_from(response: dict[str, Any]) -> dict[str, Any] | None:
    try:
        value = json.loads(response["raw"].decode("utf-8"))
        return value if isinstance(value, dict) else None
    except (ValueError, UnicodeDecodeError):
        return None


def normalize_mirror_comment(row: Any, video_id: str) -> dict[str, Any]:
    if not isinstance(row, dict):
        return {}
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    return {
        "id": str(row.get("id") or ""),
        "video_id": str(row.get("video_id") or video_id),
        "text": row.get("text"),
        "created_at": row.get("create_time"),
        "likes": row.get("digg_count"),
        "reply_total": row.get("reply_total") or row.get("reply_count"),
        "author": {
            "unique_id": user.get("unique_id") or user.get("uniqueId"),
            "nickname": user.get("nickname"),
            "id": str(user.get("id")) if user.get("id") is not None else None,
            "region": user.get("region"),
        },
    }


def read_mirror_metadata(output: Path, video_id: str, proxy: str | None,
                         timeout: int) -> dict[str, Any] | None:
    """Public third-party detail fallback; no cookies or login state."""
    url = MIRROR_DETAIL + "?" + urlencode({"url": f"https://www.tiktok.com/video/{video_id}", "hd": 0})
    response = fetch(url, video_id, proxy, timeout)
    payload = payload_from(response)
    saved = save_raw(output, "tikwm-detail.json", response["raw"])
    if response["error"] or response["http_status"] != 200 or not isinstance(payload, dict) or payload.get("code") != 0:
        return {"route": "tikwm_public_mirror", "stage": "detail",
                "http_status": response["http_status"], "classification": "detail_upstream_error", **saved}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    author = data.get("author") if isinstance(data.get("author"), dict) else {}
    return {
        "route": "tikwm_public_mirror", "stage": "detail",
        "http_status": response["http_status"], "classification": "detail_read",
        "id": str(data.get("id") or video_id),
        "title": data.get("title"), "region": data.get("region"),
        "duration": data.get("duration"), "create_time": data.get("create_time"),
        "play_count": data.get("play_count"), "digg_count": data.get("digg_count"),
        "comment_count": data.get("comment_count"), "share_count": data.get("share_count"),
        "author": {"unique_id": author.get("unique_id") or author.get("uniqueId"),
                   "nickname": author.get("nickname"), "id": str(author.get("id") or "")},
        **saved,
    }


def read_mirror(output: Path, video_id: str, proxy: str | None, timeout: int,
                count: int, total_limit: int, pages: int = 2,
                resume_transient: bool = True, max_transient_errors: int = 2,
                pause_seconds: float = 1.0, *, start_cursor: int = 0,
                checkpoint: bool = False,
                max_cursor_skips: int = 0) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any] | None]:
    """Read the public TikWM window; pause and retry transient transport errors.

    A transport error (TLS EOF, timeout, 429 or 5xx) is not a statement that the
    comment tree ended. We keep the cursor, record the event and retry within a
    caller-selected budget instead of returning a misleading small sample.
    """
    page_receipts: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    cursor = 0
    total = None
    duplicates = 0
    transient_errors = 0
    total_transient_errors = 0
    interrupted: dict[str, Any] | None = None
    skipped_cursors: list[dict[str, Any]] = []
    page_number = 1
    cursor = max(0, int(start_cursor))
    checkpoint_path = output / "tikwm-checkpoint.json"
    if checkpoint and checkpoint_path.exists():
        try:
            saved = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            if (saved.get("schema") == "tikwm-checkpoint-v1" and
                    saved.get("video_id") == video_id and
                    isinstance(saved.get("cursor"), int)):
                cursor = max(0, saved["cursor"])
                page_number = max(1, int(saved.get("next_page", 1)))
                rows = [row for row in saved.get("rows", []) if isinstance(row, dict)][:total_limit]
                seen_ids = {str(row.get("id")) for row in rows if row.get("id")}
                page_receipts = [row for row in saved.get("page_receipts", []) if isinstance(row, dict)]
                skipped_cursors = [row for row in saved.get("skipped_cursors", []) if isinstance(row, dict)]
                total = saved.get("total_hint")
        except (OSError, ValueError, TypeError):
            pass

    def write_checkpoint():
        if not checkpoint:
            return
        payload = {"schema": "tikwm-checkpoint-v1", "video_id": video_id,
                   "cursor": cursor, "next_page": page_number,
                   "rows": rows[-total_limit:], "page_receipts": page_receipts,
                   "skipped_cursors": skipped_cursors, "total_hint": total,
                   "retrieved_at": utc_now()}
        checkpoint_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                   encoding="utf-8")

    while page_number <= pages:
        page = page_number
        url = MIRROR_LIST + "?" + urlencode({"url": f"https://www.tiktok.com/video/{video_id}",
                                              "cursor": cursor, "count": count})
        response = fetch(url, video_id, proxy, timeout)
        payload = payload_from(response)
        transient = (bool(response.get("error")) and
            (response.get("http_status") is None or response.get("http_status") >= 500)) or \
            response.get("http_status") in (429, 500, 502, 503, 504)
        rate_limited = (isinstance(payload, dict) and payload.get("code") not in (0, None)
                        and "limit" in str(payload.get("msg") or "").lower())
        if rate_limited:
            transient = True
        saved = save_raw(output, f"tikwm-comment-page-{page}.json", response["raw"])
        classification = ("transient_upstream_error" if transient else
                          "comments_read" if isinstance(payload, dict) and payload.get("code") == 0 else
                          "upstream_error")
        entry = {"page": page, "url": url, "cursor": cursor,
                 "http_status": response["http_status"],
                 "has_more_hint": ((payload or {}).get("data") or {}).get("hasMore"),
                 "classification": classification, "transient": transient,
                 "proxy_used": bool(proxy), **saved}
        page_receipts.append(entry)
        if transient:
            transient_errors += 1
            total_transient_errors += 1
            if not resume_transient or transient_errors > max_transient_errors:
                if max_cursor_skips > len(skipped_cursors) and isinstance(cursor, int):
                    skipped_cursors.append({"from": cursor, "to": cursor + count,
                                            "after_errors": transient_errors})
                    cursor += count
                    transient_errors = 0
                    page_number += 1
                    write_checkpoint()
                    continue
                interrupted = {"code": "MIRROR_TRANSIENT_LIMIT", "page": page,
                               "transient_errors": transient_errors}
                break
            time.sleep(max(pause_seconds, 1.2) if rate_limited else pause_seconds)
            page_number += 1
            continue
        transient_errors = 0
        if not isinstance(payload, dict) or payload.get("code") != 0:
            return rows[:total_limit], {"route": "tikwm_public_mirror", "pages": page_receipts,
                                        "error": {"code": "MIRROR_UPSTREAM_ERROR"}}, {"code": "MIRROR_UPSTREAM_ERROR"}
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        total = data.get("total", total)
        batch = data.get("comments") or []
        for row in batch:
            item = normalize_mirror_comment(row, video_id)
            key = item.get("id")
            if key and key in seen_ids:
                duplicates += 1
                continue
            if key:
                seen_ids.add(key)
            rows.append(item)
        page_number += 1
        write_checkpoint()
        if not batch:
            break
        next_cursor = data.get("cursor")
        if not isinstance(next_cursor, int) or next_cursor <= cursor:
            break
        cursor = next_cursor
    write_checkpoint()
    receipt = {"route": "tikwm_public_mirror", "pages": page_receipts,
               "total_hint": total, "authentication": "none",
               "duplicate_rows_skipped": duplicates,
               "transient_errors": transient_errors,
               "total_transient_errors": total_transient_errors,
               "interrupted": interrupted,
               "skipped_cursors": skipped_cursors,
               "start_cursor": max(0, int(start_cursor)),
               "checkpoint_written": bool(checkpoint),
               "last_cursor": cursor}
    return rows[:total_limit], receipt, interrupted


def read_mirror_replies(output: Path, video_id: str, comment_id: str, proxy: str | None,
                        timeout: int, count: int, pages: int = 1,
                        max_transient_errors: int = 1) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read public reply pages and report whether the platform hint was met."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    receipts: list[dict[str, Any]] = []
    cursor = 0
    total_hint = None
    error = None
    last_has_more = True
    stop_reason = "PAGE_BUDGET"
    transient_errors = 0
    for page in range(1, pages + 1):
        url = MIRROR_REPLY + "?" + urlencode({
            "video_id": video_id, "comment_id": comment_id, "cursor": cursor, "count": count,
        })
        response = fetch(url, video_id, proxy, timeout)
        payload = payload_from(response)
        saved = save_raw(output, f"tikwm-replies-{comment_id}-{page}.json", response["raw"])
        ok = isinstance(payload, dict) and payload.get("code") == 0
        transient = (bool(response.get("error")) and
            (response.get("http_status") is None or response.get("http_status") >= 500)) or \
            response.get("http_status") in (429, 500, 502, 503, 504)
        if isinstance(payload, dict) and payload.get("code") not in (0, None) and \
                "limit" in str(payload.get("msg") or "").lower():
            transient = True
        classification = ("transient_upstream_error" if transient else "replies_read" if ok else "upstream_error")
        receipts.append({
            "page": page, "comment_id": comment_id, "url": url, "cursor": cursor,
            "http_status": response["http_status"], "classification": classification,
            "transient": transient, "proxy_used": bool(proxy), "has_more": last_has_more, **saved,
        })
        if transient:
            transient_errors += 1
            if transient_errors > max_transient_errors:
                error = {"code": "MIRROR_REPLY_TRANSIENT_LIMIT", "page": page}
                break
            continue
        if not ok:
            error = {"code": "MIRROR_REPLY_ERROR"}
            break
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        total_hint = data.get("total", total_hint)
        batch = data.get("comments") or []
        for row in batch:
            item = normalize_mirror_comment(row, video_id)
            key = item.get("id")
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            rows.append(item)
        last_has_more = bool(data.get("hasMore"))
        if not batch:
            stop_reason = "EMPTY_BATCH"
            break
        next_cursor = data.get("cursor")
        if not isinstance(next_cursor, int) or next_cursor <= cursor:
            stop_reason = "CURSOR_EXHAUSTED"
            break
        cursor = next_cursor
        # The mirror reports hasMore=false on pages that still have a usable
        # next cursor (measured 2026-11-18: cursor 0 -> 9 replies, cursor 9 ->
        # 13 more, hasMore=false on both). Follow the cursor until a batch is
        # empty or the cursor stops advancing; keep hasMore per page as a hint.
    bounded = rows[:count * pages]
    complete = (error is None and stop_reason in ("EMPTY_BATCH", "CURSOR_EXHAUSTED") and
                (not isinstance(total_hint, int) or len(bounded) >= total_hint))
    receipt = {
        "route": "tikwm_public_mirror_reply", "comment_id": comment_id,
        "pages": receipts, "total_hint": total_hint, "error": error,
        "returned": len(bounded), "complete": complete,
        "stop_reason": stop_reason, "transient_errors": transient_errors,
    }
    return bounded, receipt


def normalize_comment(row: Any, video_id: str) -> dict[str, Any]:
    if not isinstance(row, dict):
        return {}
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    preview = [normalize_comment(child, video_id)
               for child in (row.get("reply_comment") or [])
               if isinstance(child, dict)]
    return {
        "id": str(row.get("cid") or row.get("reply_id") or ""),
        "video_id": video_id,
        "text": row.get("text"),
        "created_at": row.get("create_time"),
        "likes": row.get("digg_count"),
        "reply_total": row.get("reply_comment_total"),
        "author": {
            "unique_id": user.get("uniqueId") or user.get("unique_id"),
            "nickname": user.get("nickname"),
            "id": str(user.get("id")) if user.get("id") is not None else None,
        },
        "reply_preview": preview[:5],
    }


def save_raw(output: Path, name: str, raw: bytes) -> dict[str, Any]:
    path = output / name
    path.write_bytes(raw)
    return {"relative_path": path.name, "bytes": path.stat().st_size,
            "sha256": sha256(path.read_bytes())}


def _int_arg(args: argparse.Namespace, name: str, default: int) -> int:
    value = getattr(args, name, None)
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def run(args: argparse.Namespace) -> int:
    video_id = parse_video(args.url)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    opener_args = (video_id, args.proxy, args.timeout)
    cursor = 0
    rows: list[dict[str, Any]] = []
    page_receipts: list[dict[str, Any]] = []
    error = None
    total = None
    mirror = None
    mirror_metadata = None
    mirror_rows: list[dict[str, Any]] = []
    max_transient = _int_arg(args, "max_transient_errors", 2)
    pause = _int_arg(args, "pause_seconds", 1)

    def read_mirror_window():
        return read_mirror(output, video_id, args.proxy, args.timeout, args.count,
                           args.total_limit, args.pages,
                           resume_transient=getattr(args, "resume_transient", True) is not False,
                           max_transient_errors=max_transient,
                           pause_seconds=pause,
                           start_cursor=_int_arg(args, "start_cursor", 0),
                           checkpoint=bool(getattr(args, "checkpoint", False)),
                           max_cursor_skips=_int_arg(args, "max_cursor_skips", 0))

    if getattr(args, "mirror_first", None) is True:
        mirror_metadata = read_mirror_metadata(output, video_id, args.proxy, args.timeout)
        mirror_rows, mirror_receipt, mirror_error = read_mirror_window()
        mirror = mirror_receipt
        if mirror_rows:
            rows = mirror_rows
            total = mirror_receipt.get("total_hint")
        else:
            error = mirror_error

    if not rows:
        for page in range(1, args.pages + 1):
            url = LIST + "?" + urlencode({
                "aid": 1988, "aweme_id": video_id, "cursor": cursor, "count": args.count,
            })
            response = fetch(url, *opener_args)
            payload = payload_from(response)
            problem = classify(response, payload)
            saved = save_raw(output, f"tiktok-comments-page-{page}.json", response["raw"])
            page_receipts.append({"page": page, "url": url, "cursor": cursor,
                                  "http_status": response["http_status"],
                                  "classification": problem["code"] if problem else "comments_read",
                                  "proxy_used": bool(args.proxy), **saved})
            if problem:
                error = problem
                break
            assert payload is not None
            total = payload.get("total", total)
            batch = payload.get("comments") or []
            rows.extend(normalize_comment(row, video_id) for row in batch)
            if not payload.get("has_more") or not batch:
                break
            next_cursor = payload.get("cursor")
            if not isinstance(next_cursor, int) or next_cursor <= cursor:
                break
            cursor = next_cursor
        if not rows and mirror is None:
            mirror_metadata = read_mirror_metadata(output, video_id, args.proxy, args.timeout)
            mirror_rows, mirror_receipt, mirror_error = read_mirror_window()
            mirror = mirror_receipt
            if mirror_error:
                error = error or mirror_error
            if mirror_rows:
                rows = mirror_rows
                total = mirror_receipt.get("total_hint")
                error = None

    using_mirror = bool(mirror_rows)
    reply_requests: list[dict[str, Any]] = []
    if args.include_replies:
        reply_candidates = sorted(
            (row for row in rows if row.get("id") and row.get("reply_total")),
            key=lambda row: int(row.get("reply_total") or 0), reverse=True)
        for row in reply_candidates[:args.max_reply_roots]:
            cid = row.get("id")
            if not cid or not row.get("reply_total"):
                continue
            if using_mirror:
                child_rows, reply_receipt = read_mirror_replies(
                    output, video_id, str(cid), args.proxy, args.timeout,
                    args.reply_count, args.reply_pages)
                reply_requests.append(reply_receipt)
                if child_rows:
                    row["replies"] = child_rows
                row["replies_complete"] = bool(reply_receipt.get("complete"))
                continue
            url = REPLY + "?" + urlencode({
                "aid": 1988, "item_id": video_id, "comment_id": cid,
                "cursor": 0, "count": args.reply_count,
            })
            response = fetch(url, *opener_args)
            payload = payload_from(response)
            problem = classify(response, payload)
            saved = save_raw(output, f"tiktok-replies-{cid}.json", response["raw"])
            reply_requests.append({
                "comment_id": cid, "http_status": response["http_status"],
                "classification": problem["code"] if problem else "replies_read",
                "proxy_used": bool(args.proxy), **saved,
            })
            if problem or payload is None:
                continue
            children = payload.get("comments") or []
            row["replies"] = [normalize_comment(child, video_id)
                              for child in children[:args.reply_count]]
            row["reply_page"] = {"cursor": payload.get("cursor"),
                                 "has_more": bool(payload.get("has_more"))}

    reply_total_hint = sum(int(r["total_hint"]) for r in reply_requests
                           if isinstance(r.get("total_hint"), int))
    replies_returned = sum(len(row.get("replies") or []) for row in rows)
    coverage = {
        "roots_returned": len(rows),
        "roots_total_hint": total,
        "roots_meet_platform_hint": isinstance(total, int) and len(rows) >= total,
        "mirror_interrupted": bool((mirror or {}).get("interrupted")),
        "mirror_skipped_cursors": (mirror or {}).get("skipped_cursors") or [],
        "resume_checkpoint": bool((mirror or {}).get("checkpoint_written")),
        "reply_threads_attempted": len(reply_requests),
        "reply_threads_complete": sum(1 for r in reply_requests if r.get("complete")),
        "replies_returned": replies_returned,
        "replies_total_hint": reply_total_hint,
        "replies_meet_platform_hint": bool(reply_total_hint) and replies_returned >= reply_total_hint,
        "complete": False,
    }
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else ("no_gain" if error is None else "failed"),
        "video_id": video_id,
        "route": ("tikwm_public_mirror" if using_mirror else "tiktok_public_comment_api"),
        "reply_route": "tikwm_public_mirror_reply" if using_mirror and args.include_replies else None,
        "authentication": "none",
        "proxy_used": bool(args.proxy),
        "total_hint": total,
        "comments_returned": len(rows),
        "replies_returned": replies_returned,
        "coverage": coverage,
        "comments": rows[:args.total_limit],
        "pages": page_receipts,
        "mirror": mirror,
        "mirror_metadata": mirror_metadata,
        "reply_requests": reply_requests,
        "error": error,
        "complete": False,
        "automatic_retries": max_transient if using_mirror else 0,
        "tool": {"name": "tiktok-public-comments", "read_only": True},
        "limitations": [
            "Public anonymous endpoints only; no cookies, signatures or login state are read.",
            "Region and JS-challenge outcomes depend on the caller-selected proxy exit.",
            "Transient transport errors and public mirror rate-limit replies are retried at the same cursor within a fixed budget; a rate-limit reply sleeps at least 1.2 seconds. An optional bounded cursor jump records the skipped range and never presents it as read.",
            "With --checkpoint, each completed mirror page is saved locally for a later resume; the checkpoint holds no credential or login state.",
            "Comment paging stops on an empty batch or the configured page budget; an intermittent hasMore=false hint is recorded but does not end the bounded window.",
            "Reply threads are selected by the largest public reply_total hints; nested reply-to-reply chains are not claimed.",
            "A public total and a bounded page are not a complete comment tree even when the current hint is met.",
        ],
    }
    marker = output / "tiktok-comments-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": result["status"], "video_id": video_id,
        "comments_returned": result["comments_returned"],
        "replies_returned": result["replies_returned"],
        "total_hint": total,
        "coverage": coverage,
    }, ensure_ascii=True))
    return 0 if result["status"] in {"ok", "no_gain"} else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public TikTok video URL or numeric id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--pages", type=int, default=100)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--total-limit", type=int, default=4000)
    parser.add_argument("--include-replies", action="store_true")
    parser.add_argument("--max-reply-roots", type=int, default=5)
    parser.add_argument("--reply-count", type=int, default=20)
    parser.add_argument("--reply-pages", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--mirror-first", action="store_true", help="use the public TikWM mirror before the native TikTok API")
    parser.add_argument("--max-transient-errors", type=int, default=2)
    parser.add_argument("--pause-seconds", type=int, default=1)
    parser.add_argument("--reply-transient-errors", type=int, default=1)
    parser.add_argument("--start-cursor", type=int, default=0,
                        help="Resume a TikWM mirror window at this public cursor")
    parser.add_argument("--checkpoint", action="store_true",
                        help="Write a resumable checkpoint after each mirror page")
    parser.add_argument("--max-cursor-skips", type=int, default=0,
                        help="Bounded forward cursor jumps after persistent transient errors")
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 1000 or not 1 <= args.count <= 50:
        parser.error("pages 1-1000 and count 1-50 required")
    if not 1 <= args.total_limit <= 10000 or not 1 <= args.max_reply_roots <= 100:
        parser.error("total_limit 1-10000 and max_reply_roots 1-100 required")
    if not 1 <= args.reply_count <= 30 or not 5 <= args.timeout <= 120:
        parser.error("reply_count 1-30 and timeout 5-120 required")
    if not 1 <= args.reply_pages <= 50:
        parser.error("reply_pages must be 1-50")
    if not 0 <= args.max_transient_errors <= 5 or not 0 <= args.pause_seconds <= 30:
        parser.error("max_transient_errors 0-5 and pause_seconds 0-30 required")
    if not 0 <= args.start_cursor <= 1_000_000_000:
        parser.error("start_cursor must be 0-1000000000")
    if not 0 <= args.max_cursor_skips <= 20:
        parser.error("max_cursor_skips must be 0-20")
    output = Path(args.output_dir).resolve()
    if (output / "tiktok-comments-result.json").exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

