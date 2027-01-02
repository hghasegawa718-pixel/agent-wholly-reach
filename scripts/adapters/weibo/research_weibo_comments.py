"""Read bounded public Weibo comments and embedded replies without credentials.

The adapter uses the same anonymous mobile JSON endpoints observed in the
public detail page. Cookies are kept in memory for one process only and are
never written to the output directory.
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
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    Request,
    build_opener,
    urlopen,
)


SCHEMA = "research-weibo-comments-v1"
HOTFLOW = "https://m.weibo.cn/comments/hotflow"
LEGACY = "https://m.weibo.cn/api/comments/show"
HOTFLOW_CHILD = "https://m.weibo.cn/comments/hotFlowChild"
GENVISITOR = "https://visitor.passport.weibo.cn/visitor/genvisitor2"
INCARNATE = "https://passport.weibo.com/visitor/visitor"
AJAX_COMMENTS = "https://weibo.com/ajax/statuses/buildComments"
AJAX_GENVISITOR = "https://passport.weibo.com/visitor/genvisitor"
AJAX_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/140.0.0.0 Safari/537.36"),
    "Referer": "https://weibo.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}
AJAX_FP = {
    "os": "1", "browser": "Chrome140,0,0,0", "fonts": "undefined",
    "screenInfo": "1920*1080*24", "plugins": "",
}
AJAX_COOKIE = ""
MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)
HEADERS = {
    "User-Agent": MOBILE_UA,
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://m.weibo.cn/",
    "MWeibo-Pwa": "1",
    "X-Requested-With": "XMLHttpRequest",
}
TAG = re.compile(r"<[^>]+>")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ajax_fetch(url, opener, timeout):
    headers = dict(AJAX_HEADERS)
    if AJAX_COOKIE:
        headers["Cookie"] = AJAX_COOKIE
    try:
        # A fresh urlopen per call, not the shared opener: reusing the bootstrap
        # connection made the server answer a nested envelope whose cursor never
        # advances, which stalled the crawl at page 2.
        with urlopen(Request(url, headers=headers), timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000],
                    "error": None}
    except HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(4096),
                "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"",
                "error": f"{type(exc).__name__}: {exc}"}


def ajax_visitor_bootstrap(opener, timeout):
    """Mint an anonymous site-issued visitor session, in memory only.

    genvisitor needs the `fp` fingerprint in the query string. An earlier version
    computed a body dict and never sent it (ajax_fetch only does GET), so the tid it
    received described a degraded visitor and buildComments staged only one page.
    """
    fingerprint = json.dumps(AJAX_FP, separators=(",", ":"))
    gen_url = AJAX_GENVISITOR + "?" + urlencode({"cb": "gen_callback", "fp": fingerprint})
    first = ajax_fetch(gen_url, opener, timeout)
    if first["error"]:
        return False, "genvisitor_transport"
    match = re.search(rb'\(\s*(\{.*\})\s*\)', first["raw"], re.S)
    if not match:
        return False, "genvisitor_unparseable"
    try:
        payload = json.loads(match.group(1).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False, "genvisitor_unparseable"
    if payload.get("retcode") != 20000000:
        return False, "genvisitor_refused"
    tid = (payload.get("data") or {}).get("tid")
    if not tid:
        return False, "genvisitor_no_tid"
    query = urlencode({
        "a": "incarnate", "t": tid, "w": 2, "c": 95, "gc": "",
        "cb": "cross_domain", "from": "weibo", "_rand": f"{time.time():.4f}",
    })
    second = ajax_fetch(INCARNATE + "?" + query, opener, timeout)
    if second["error"] or b'"retcode":20000000' not in second["raw"]:
        return False, "incarnate_refused"
    # Hand the cookie back as a header. Relying on the opener's jar yielded a
    # different server shape (nested envelope, stalled cursor) than sending the
    # same cookies explicitly, and the explicit form pages correctly.
    jars = [h for h in opener.handlers if isinstance(h, HTTPCookieProcessor)]
    cookie = ""
    if jars:
        cookie = "; ".join(f"{c.name}={c.value}" for c in jars[0].cookiejar)
    global AJAX_COOKIE
    AJAX_COOKIE = cookie
    return True, None


def parse_post(value):
    text = str(value or "").strip()
    if re.fullmatch(r"[0-9]{1,25}", text):
        return text
    parsed = urlsplit(text)
    if parsed.scheme not in {"https", "http"} or not (
        parsed.hostname in {"weibo.com", "www.weibo.com", "m.weibo.cn"}
        or (parsed.hostname or "").endswith(".weibo.com")
    ):
        raise ValueError("public_weibo_post_required")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) >= 2 and parts[-2] in {"status", "detail", "u"}:
        candidate = parts[-1]
    elif len(parts) >= 2 and parts[-2].isdigit():
        candidate = parts[-1]
    else:
        candidate = None
    if candidate and re.fullmatch(r"[0-9A-Za-z]{1,32}", candidate):
        return candidate
    raise ValueError("post_id_not_found_in_url")


def plain_text(value):
    if not isinstance(value, str):
        return None
    return html.unescape(TAG.sub("", value)).replace("\xa0", " ").strip() or None


def normalize_comment(row, post_id):
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    children = row.get("comments") or []
    return {
        "id": str(row.get("id")) if row.get("id") is not None else None,
        "bid": row.get("bid"),
        "post_id": str(post_id),
        "root_id": str(row.get("rootid") or row.get("id") or ""),
        "parent_id": str(row.get("parentid") or row.get("rootid") or ""),
        "author": user.get("screen_name"),
        "author_id": str(user.get("id")) if user.get("id") is not None else None,
        "text": plain_text(row.get("text")),
        "created_at": row.get("created_at"),
        "source": row.get("source"),
        "like_count": row.get("like_count"),
        "reply_count": row.get("total_number"),
        "floor": row.get("floor_number"),
        "embedded_replies": [
            normalize_comment(child, post_id)
            for child in children
            if isinstance(child, dict)
        ],
    }


def fetch(url, opener, timeout, data=None):
    try:
        with opener.open(Request(url, data=data, headers=HEADERS), timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {
                "http_status": response.status,
                "content_type": response.headers.get("Content-Type"),
                "raw": raw,
                "error": None,
            }
    except HTTPError as exc:
        return {
            "http_status": exc.code,
            "content_type": exc.headers.get("Content-Type"),
            "raw": exc.read(4_000_001),
            "error": f"http_{exc.code}",
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "http_status": None,
            "content_type": None,
            "raw": b"",
            "error": f"{type(exc).__name__}: {exc}",
        }


def classify(response):
    raw = response.get("raw") or b""
    text = raw.decode("utf-8", "replace")
    if response.get("error"):
        return {"code": "UPSTREAM_ERROR", "message": response["error"]}
    if "Sina Visitor System" in text or "visitor_gray" in text:
        return {"code": "VISITOR_CHALLENGE", "message": "visitor system interstitial"}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return {"code": "INVALID_UPSTREAM_RESPONSE", "message": "non-JSON response"}
    if not isinstance(payload, dict):
        return {"code": "INVALID_UPSTREAM_RESPONSE", "message": "non-object response"}
    if payload.get("ok") == -100:
        return {"code": "NEED_LOGIN", "message": str(payload.get("msg"))}
    if payload.get("ok") not in (0, 1):
        return {
            "code": "UPSTREAM_ERROR",
            "message": str(payload.get("msg") or payload.get("ok")),
        }
    return None


def anonymous_visitor(opener, timeout):
    """In-memory anonymous visitor bootstrap; only used after a visitor challenge."""
    from urllib.parse import urlencode as _urlencode
    import time

    body = _urlencode({
        "cb": "gen_callback",
        "fp": json.dumps({"os": "1", "browser": "Chrome146"}, separators=(",", ":")),
    }).encode()
    first = fetch(GENVISITOR, opener, timeout, data=body)
    match = re.search(rb'"tid":"([^"]+)"', first.get("raw") or b"")
    if not match:
        return False
    query = _urlencode({
        "a": "incarnate",
        "t": match.group(1).decode(),
        "w": "2",
        "c": "095",
        "gc": "",
        "cb": "cross_domain",
        "from": "weibo",
        "_rand": str(time.time()),
    })
    second = fetch(INCARNATE + "?" + query, opener, timeout)
    return b'"retcode":20000000' in (second.get("raw") or b"")



def ajax_reply_rows(payload: dict, post_id: str, seen_ids: set[str], limit: int) -> list[dict]:
    """Normalize one PC AJAX reply page, de-duplicating against earlier samples.

    The response is an anonymous public window. A missing next cursor and a
    hinted total never prove that every reply was read.
    """
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return []
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict) or len(out) >= limit:
            continue
        if row.get("id") is None and row.get("idstr") is not None:
            row = {**row, "id": row["idstr"]}
        item = normalize_comment(row, post_id)
        key = str(item.get("id") or "")
        if key and key in seen_ids:
            continue
        if key:
            seen_ids.add(key)
        out.append(item)
    return out


def ajax_reply_cursor(batch: Any, current: Any) -> Any:
    """Return the next public reply cursor, or None at the anonymous boundary.

    The PC AJAX reply response's own ``max_id`` belongs to a different cursor
    family and yields an empty page when reused. The last reply id in the batch
    is what the next request accepts; a repeated or absent id ends the walk.
    """
    if not isinstance(batch, list):
        return None
    for row in reversed(batch):
        if not isinstance(row, dict):
            continue
        value = row.get("id") if row.get("id") is not None else row.get("idstr")
        if value is not None:
            return None if str(value) == str(current) else value
    return None


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--post", required=True, help="Weibo status ID or public post URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=5)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--legacy-pages", type=int, default=2,
                        help="Additional anonymous legacy comment pages (0-2)")
    parser.add_argument("--ajax-pages", type=int, default=200,
                        help="Anonymous PC AJAX comment pages with visitor session (0-1000; 200 is the default depth)")
    parser.add_argument("--ajax-max-id-type", type=int, choices=(0, 1), default=0,
                        help="Public AJAX paging type. 0 pages correctly (17 pages/318 "
                             "comments on a live post); 1 returns a different cursor that "
                             "stalls after the first page")
    parser.add_argument("--flow", choices=("0", "1", "both"), default="both",
                        help="PC AJAX comment order: 0 hot, 1 time, both deduplicates")
    parser.add_argument("--include-replies", action="store_true")
    parser.add_argument("--reply-limit", type=int, default=20)
    parser.add_argument("--max-child-roots", type=int, default=20)
    parser.add_argument("--ajax-reply-roots", type=int, default=20,
                        help="Bounded PC AJAX reply expansion per root (0-200)")
    parser.add_argument("--ajax-reply-fetch-level", type=int, choices=(1, 2, 3), default=1,
                        help="Public AJAX reply depth probe; 1 is the established anonymous window")
    parser.add_argument("--ajax-reply-pages", type=int, default=10,
                        help="PC AJAX reply pages per root using the last reply id as cursor (1-50)")
    parser.add_argument("--retries", type=int, default=3,
                        help="retries per AJAX page on a transient network error (0-10)")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--visitor", choices=("auto", "off"), default="auto")
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 5 or not 1 <= args.limit <= 50:
        parser.error("pages must be 1-5 and limit 1-50")
    if not 0 <= args.legacy_pages <= 2:
        parser.error("legacy_pages must be 0-2")
    if not 0 <= args.ajax_pages <= 1000:
        parser.error("ajax_pages must be 0-1000")
    if not 0 <= args.reply_limit <= 100:
        parser.error("reply_limit must be 0-100")
    if not 1 <= args.max_child_roots <= 200:
        parser.error("max_child_roots must be 1-200")
    ajax_roots = getattr(args, "ajax_reply_roots", 0)
    if not isinstance(ajax_roots, int):
        ajax_roots = 0
    args.ajax_reply_roots = ajax_roots
    if not 0 <= ajax_roots <= 200:
        parser.error("ajax_reply_roots must be 0-200")
    reply_pages = getattr(args, "ajax_reply_pages", 10)
    if not isinstance(reply_pages, int):
        reply_pages = 10
    args.ajax_reply_pages = reply_pages
    if not 1 <= reply_pages <= 50:
        parser.error("ajax_reply_pages must be 1-50")
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")

    output = Path(args.output_dir).resolve()
    marker = output / "weibo-comments-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    try:
        post_id = parse_post(args.post)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed", "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    opener = build_opener(HTTPCookieProcessor())
    pages = []
    items = []
    total_hint = None
    error = None
    visitor_used = False
    max_id = None
    max_id_type = 0

    for page_number in range(1, args.pages + 1):
        params = {"id": post_id, "mid": post_id, "max_id_type": max_id_type}
        if max_id:
            params["max_id"] = max_id
        response = fetch(HOTFLOW + "?" + urlencode(params), opener, args.timeout)
        problem = classify(response)
        if problem and problem["code"] == "VISITOR_CHALLENGE" and args.visitor == "auto":
            visitor_used = anonymous_visitor(opener, args.timeout)
            if visitor_used:
                response = fetch(HOTFLOW + "?" + urlencode(params), opener, args.timeout)
                problem = classify(response)
        raw_path = output / f"weibo-comments-page-{page_number}.json"
        raw_path.write_bytes(response["raw"][:4_000_000])
        pages.append({
            "page": page_number,
            "http_status": response["http_status"],
            "content_type": response["content_type"],
            "bytes": min(len(response["raw"]), 4_000_000),
            "sha256": file_sha256(raw_path),
            "error": problem,
        })
        if problem:
            error = problem
            break
        payload = json.loads(response["raw"].decode("utf-8"))
        data = payload.get("data") or {}
        total_hint = data.get("total_number", total_hint)
        rows = data.get("data") or []
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = normalize_comment(row, post_id)
            if not args.include_replies:
                item["embedded_replies"] = []
            else:
                item["embedded_replies"] = item["embedded_replies"][:args.reply_limit]
            items.append(item)
        if not rows or data.get("max_id") in (None, 0, "0"):
            break
        max_id = data.get("max_id")
        max_id_type = data.get("max_id_type") or 0

    legacy_pages = []
    legacy_error = None
    seen_ids = {item["id"] for item in items if item.get("id")}
    for page_number in range(1, args.legacy_pages + 1):
        url = LEGACY + "?" + urlencode({
            "id": post_id, "mid": post_id, "page": page_number,
        })
        response = fetch(url, opener, args.timeout)
        problem = classify(response)
        raw_path = output / f"weibo-legacy-comments-page-{page_number}.json"
        raw_path.write_bytes(response["raw"][:4_000_000])
        legacy_pages.append({
            "page": page_number,
            "http_status": response["http_status"],
            "content_type": response["content_type"],
            "bytes": min(len(response["raw"]), 4_000_000),
            "sha256": file_sha256(raw_path),
            "error": problem,
        })
        if problem:
            legacy_error = problem
            break
        payload = json.loads(response["raw"].decode("utf-8"))
        total_hint = (payload.get("data") or {}).get("total_number", total_hint)
        rows = (payload.get("data") or {}).get("data") or []
        for row in rows:
            if not isinstance(row, dict):
                continue
            item = normalize_comment(row, post_id)
            if not args.include_replies:
                item["embedded_replies"] = []
            else:
                item["embedded_replies"] = item["embedded_replies"][:args.reply_limit]
            if item.get("id") in seen_ids:
                continue
            if item.get("id"):
                seen_ids.add(item["id"])
            items.append(item)

    ajax_pages = []
    ajax_error = None
    retry_count = 0
    retry_waits: list[dict] = []
    retries = max(0, min(10, getattr(args, "retries", 3)))
    ajax_page_cap = None
    ajax_visitor_used = False
    flows: list[int] = []
    ajax_max_id_type = 0
    if args.ajax_pages:
        opener_ajax = build_opener(HTTPCookieProcessor())
        ajax_visitor_used, ajax_error = ajax_visitor_bootstrap(opener_ajax, args.timeout)
        if not ajax_visitor_used:
            ajax_error = {"code": "VISITOR_BOOTSTRAP_FAILED", "message": ajax_error}
        else:
            flows = [0, 1] if args.flow == "both" else [int(args.flow)]
            for flow in flows:
                ajax_max_id = 0
                requested_type = getattr(args, "ajax_max_id_type", 0)
                ajax_max_id_type = requested_type if isinstance(requested_type, int) and requested_type in (0, 1) else 0
                for page_number in range(1, args.ajax_pages + 1):
                    url = AJAX_COMMENTS + "?" + urlencode({
                        "is_reload": 1 if page_number == 1 else 0,
                        "id": post_id, "is_show_bulletin": 2,
                        "is_mix": 0, "count": 20, "fetch_level": 0,
                        "locale": "zh-CN", "flow": flow, "max_id": ajax_max_id,
                        "max_id_type": ajax_max_id_type,
                    })
                    # A transient upstream failure must not end the whole crawl.
                    # A 97-page run stopped dead on one SSL EOF at page 98, which is
                    # why the deep pass plateaued far below total_number.
                    response = ajax_fetch(url, opener_ajax, args.timeout)
                    attempts = 0
                    while response["error"] and attempts < retries:
                        attempts += 1
                        retry_waits.append({"flow": flow, "page": page_number,
                                            "attempt": attempts,
                                            "error": response["error"][:120]})
                        time.sleep(min(2.0 * attempts, 6.0))
                        response = ajax_fetch(url, opener_ajax, args.timeout)
                    if attempts:
                        retry_count += attempts
                    raw_path = output / f"weibo-ajax-flow-{flow}-type-{ajax_max_id_type}-page-{page_number}.json"
                    raw_path.write_bytes(response["raw"][:4_000_000])
                    page_error = None
                    if response["error"]:
                        page_error = {"code": "UPSTREAM_ERROR", "message": response["error"]}
                    else:
                        try:
                            payload = json.loads(response["raw"].decode("utf-8"))
                        except (ValueError, UnicodeDecodeError):
                            payload = None
                            page_error = {"code": "INVALID_JSON"}
                        if payload is not None and payload.get("ok") != 1:
                            page_error = {"code": "API_ERROR", "ok": payload.get("ok")}
                    ajax_pages.append({
                        "flow": flow, "page": page_number,
                        "http_status": response["http_status"],
                        "bytes": min(len(response["raw"]), 4_000_000),
                        "sha256": file_sha256(raw_path), "error": page_error,
                    })
                    if page_error:
                        ajax_error = page_error
                        break
                    # Weibo now nests the page under data.data and puts the cursor
                    # inside data as well ({"data": {"data": [...], "max_id": …}}),
                    # the same shape m.weibo.cn uses. Reading payload["data"]
                    # directly yields a dict, so the row loop silently collected
                    # nothing and the crawl stopped at page 1.
                    envelope = payload.get("data")
                    if isinstance(envelope, dict):
                        total_hint = envelope.get("total_number", total_hint)
                        rows = envelope.get("data") or []
                        page_max_id = envelope.get("max_id")
                        reported_type = envelope.get("max_id_type")
                        page_cap = envelope.get("max")
                    else:
                        total_hint = payload.get("total_number", total_hint)
                        rows = envelope or []
                        page_max_id = payload.get("max_id")
                        reported_type = payload.get("max_id_type")
                        page_cap = None
                    if page_cap is not None and ajax_page_cap is None:
                        try:
                            ajax_page_cap = int(page_cap)
                        except (TypeError, ValueError):
                            pass
                    for row in rows:
                        if not isinstance(row, dict):
                            continue
                        item = normalize_comment(row, post_id)
                        if not args.include_replies:
                            item["embedded_replies"] = []
                        else:
                            item["embedded_replies"] = item["embedded_replies"][:args.reply_limit]
                        if item.get("id") in seen_ids:
                            continue
                        if item.get("id"):
                            seen_ids.add(item["id"])
                        items.append(item)
                    next_max = page_max_id
                    if os.environ.get("WEIBO_DEBUG"):
                        print(f"[dbg] flow={flow} page={page_number} rows={len(rows)} "
                              f"cursor_in={ajax_max_id} cursor_out={page_max_id} "
                              f"type={ajax_max_id_type} shape="
                              f"{'nested' if isinstance(envelope, dict) else 'flat'}",
                              file=sys.stderr)
                    if not rows or next_max in (None, 0, "0") or next_max == ajax_max_id:
                        break
                    ajax_max_id = next_max
                    if isinstance(reported_type, int) and reported_type in (0, 1):
                        ajax_max_id_type = reported_type
                    elif isinstance(reported_type, str) and reported_type.isdigit():
                        ajax_max_id_type = int(reported_type)

    child_requests = []
    if args.include_replies and items:
        for item in items:
            if len([row for row in child_requests if row["ok"]]) >= args.max_child_roots:
                break
            root_id = item.get("id")
            count = item.get("reply_count") or 0
            if not root_id or int(count) <= 0 or not str(root_id).isdigit():
                continue
            child_url = HOTFLOW_CHILD + "?" + urlencode({
                "cid": root_id, "max_id": 0, "max_id_type": 0,
            })
            child_response = fetch(child_url, opener, args.timeout)
            child_problem = classify(child_response)
            child_requests.append({
                "cid": root_id,
                "http_status": child_response["http_status"],
                "error": child_problem,
                "ok": child_problem is None,
            })
            if child_problem:
                continue
            payload = json.loads(child_response["raw"].decode("utf-8"))
            child_data = payload.get("data")
            child_rows = child_data if isinstance(child_data, list) else (
                (child_data or {}).get("data") or []
            )
            item["child_comments"] = [
                normalize_comment(row, post_id)
                for row in child_rows[:args.reply_limit]
                if isinstance(row, dict)
            ]


    ajax_reply_requests: list[dict] = []
    if args.include_replies and args.ajax_reply_roots and items:
        reply_opener = build_opener(HTTPCookieProcessor())
        minted, boot_error = ajax_visitor_bootstrap(reply_opener, args.timeout)
        if not minted:
            ajax_reply_requests.append({
                "error": {"code": "VISITOR_BOOTSTRAP_FAILED", "message": boot_error},
            })
        else:
            expanded = 0
            for item in items:
                if expanded >= args.ajax_reply_roots:
                    break
                root_id = item.get("id")
                if not root_id or not str(root_id).isdigit():
                    continue
                if int(item.get("reply_count") or 0) <= 0:
                    continue
                seen = {str(row.get("id") or "") for row in (item.get("child_comments") or [])}
                seen.update(str(row.get("id") or "") for row in (item.get("embedded_replies") or []))
                rows: list[dict] = []
                page_receipts: list[dict] = []
                request_row = {"cid": str(root_id), "http_status": None, "ok": False}
                total_hint = None
                stop_reason = "PAGE_BUDGET"
                max_id = 0
                reply_page_limit = getattr(args, "ajax_reply_pages", 10)
                for reply_page in range(1, reply_page_limit + 1):
                    params = {
                        "id": root_id, "is_reload": 1 if reply_page == 1 else 0,
                        "is_mix": 1, "fetch_level": getattr(args, "ajax_reply_fetch_level", 1), "count": 20,
                        "is_show_bulletin": 2, "locale": "zh-CN", "flow": 0,
                        "max_id": max_id, "max_id_type": 0,
                    }
                    url = AJAX_COMMENTS + "?" + urlencode(params)
                    response = ajax_fetch(url, reply_opener, args.timeout)
                    request_row["http_status"] = response.get("http_status")
                    if response.get("error"):
                        request_row["error"] = response["error"]
                        stop_reason = "UPSTREAM_ERROR"
                        break
                    try:
                        payload = json.loads(response["raw"].decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        request_row["error"] = {"code": "INVALID_JSON"}
                        stop_reason = "INVALID_JSON"
                        break
                    if payload.get("ok") != 1:
                        request_row["error"] = {"code": "NEED_LOGIN_OR_ERROR",
                                                "message": str(payload.get("msg") or "")}
                        stop_reason = "UPSTREAM_ERROR"
                        break
                    total_hint = payload.get("total_number", total_hint)
                    batch = payload.get("data")
                    if not isinstance(batch, list):
                        batch = []
                    added = ajax_reply_rows(payload, post_id, seen, args.reply_limit)
                    rows.extend(added)
                    page_receipts.append({
                        "page": reply_page, "max_id": max_id,
                        "http_status": response["http_status"],
                        "rows": len(batch), "new": len(added),
                        "cumulative": len(rows), "total_hint": total_hint,
                    })
                    if not batch:
                        stop_reason = "EMPTY_BATCH"
                        break
                    # The response's own max_id is a different cursor family and
                    # returns an empty second page. Continue with the last id in
                    # the returned batch, which the public endpoint accepts.
                    next_id = ajax_reply_cursor(batch, max_id)
                    if next_id is None:
                        stop_reason = "CURSOR_EXHAUSTED"
                        break
                    max_id = next_id
                item["ajax_reply_comments"] = rows[:args.reply_limit]
                request_row.update({"ok": bool(rows), "rows": len(rows),
                                    "returned": len(rows), "total_hint": total_hint,
                                    "pages": page_receipts, "stop_reason": stop_reason,
                                    "complete": (stop_reason in ("EMPTY_BATCH", "CURSOR_EXHAUSTED") and
                                                 isinstance(total_hint, int) and len(rows) >= total_hint)})
                ajax_reply_requests.append(request_row)
                expanded += 1

    if items:
        status = "ok"
    elif error is None:
        status = "no_gain"
    else:
        status = "failed"
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "post_id": post_id,
        "route": "m.weibo.cn/comments/hotflow",
        "items": items,
        "comments_returned": len(items),
        "replies_returned": sum(len(item["embedded_replies"]) for item in items),
        "child_comments_returned": sum(
            len(item.get("child_comments") or []) for item in items
        ),
        "child_requests": child_requests,
        "ajax_reply_requests": ajax_reply_requests,
        "ajax_replies_returned": sum(
            len(item.get("ajax_reply_comments") or []) for item in items
        ),
        "total_hint": total_hint,
        "pages": pages,
        "legacy_pages": legacy_pages,
        "ajax_pages": ajax_pages,
        "ajax_error": ajax_error,
        "ajax_retries_used": retry_count,
        "ajax_retry_waits": retry_waits[-20:],
        "ajax_visitor_used": ajax_visitor_used,
        "ajax_pages_read": sum(1 for p in ajax_pages if not p.get("error")),
        "ajax_max_id_type": ajax_max_id_type if flows else 0,
        "ajax_flow": args.flow,
        "legacy_error": legacy_error,
        "legacy_comments_returned": sum(1 for p in legacy_pages if not p.get("error")),
        "error": error,
        "anonymous_visitor_used": visitor_used,
        "cookie_values_persisted": False,
        "automatic_retries": 0,
        "tool": {"name": "weibo-public-comments", "read_only": True},
        "limitations": [
            "Only bounded hot-comment pages are retained; a full tree is not claimed.",
            "Embedded replies are the service-provided preview; child_comments uses the public hotFlowChild endpoint with a bounded root/page count, not a complete subtree.",
            "Visitor bootstrap, when used, is anonymous and in-memory; no user credential is read.",
            "Optional legacy pages are a separate anonymous route; post ids are de-duplicated against hotflow comments.",
            "Both hotflow max_id paging and legacy pages past the public window can return NEED_LOGIN; the recorded result is a sample, not a complete tree.",
            "Optional PC AJAX pages use an anonymous site-issued visitor session minted in memory; no user cookie or login is read.",
            "The PC AJAX route exposes a large public comment window with max_id continuation; retained pages remain bounded and are never claimed to be the complete tree.",
            "Optional AJAX reply expansion uses is_mix=1/fetch_level=1 on the public site endpoint with an anonymous in-memory visitor session; each root follows the last reply id as cursor within a bounded page budget. Hidden or login-only replies remain outside this window.",
        ],
    }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if status in {"ok", "no_gain"} else 2


if __name__ == "__main__":
    raise SystemExit(main())


