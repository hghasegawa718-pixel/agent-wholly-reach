"""Fast anonymous weibo comments: direct buildComments paging, no browser, no login.

The heavyweight adapter and this one hit the same endpoint, but this module keeps the
whole request path in one flat loop: mint an anonymous visitor, then page with
`is_reload=0` + the string cursor. Measured 298 comments over 15 pages on a live post
whose total_number is 13,651.

Why a separate module: the older adapter's AJAX loop reliably received a nested
envelope (`{"data": {"data": [...], "max_id": …}}`) whose cursor never advanced, while
the identical request built here returns a flat list that pages correctly. Rather than
keep chasing that difference, this module carries the path that is known to work.

No cookie file, no login, no browser profile. The visitor session is minted in memory
and never written to disk.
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
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-weibo-light-v1"
BASE = "https://weibo.com/ajax/statuses/buildComments"
CHILD = "https://m.weibo.cn/comments/hotFlowChild"
GEN = "https://passport.weibo.com/visitor/genvisitor"
INCARNATE = "https://passport.weibo.com/visitor/visitor"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/140.0.0.0 Safari/537.36"),
    "Referer": "https://weibo.com/",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}
FP = {"os": "1", "browser": "Chrome140,0,0,0", "fonts": "undefined",
      "screenInfo": "1920*1080*24", "plugins": ""}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def post_id(value: str) -> str:
    text = str(value or "").strip()
    match = re.search(r"(?:detail|status|/)(\d{10,25})", text)
    if match:
        return match.group(1)
    if re.fullmatch(r"\d{10,25}", text):
        return text
    raise SystemExit("a weibo post URL or numeric mid is required")


def call(url: str, cookie: str, timeout: int, attempts: int = 3) -> str:
    headers = dict(HEADERS)
    if cookie:
        headers["Cookie"] = cookie
    last = ""
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as exc:
            last = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < attempts:
                time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"transport failed: {last}")


def visitor(timeout: int) -> str:
    """Mint an anonymous visitor cookie pair in memory."""
    fingerprint = json.dumps(FP, separators=(",", ":"))
    text = call(GEN + "?" + urllib.parse.urlencode(
        {"cb": "gen_callback", "fp": fingerprint}), "", timeout)
    start, end = text.find("{"), text.rfind("}")
    if start < 0:
        raise SystemExit("genvisitor returned no payload")
    try:
        tid = json.loads(text[start:end + 1])["data"]["tid"]
    except (ValueError, KeyError):
        raise SystemExit("genvisitor payload unreadable")
    req = urllib.request.Request(INCARNATE + "?" + urllib.parse.urlencode({
        "a": "incarnate", "t": tid, "w": 2, "c": 95, "gc": "",
        "cb": "cross_domain", "from": "weibo", "_rand": f"{time.time():.4f}"}),
        headers={"User-Agent": HEADERS["User-Agent"],
                 "Referer": "https://passport.weibo.com/visitor/visitor"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.headers.get_all("Set-Cookie") or []
    pairs = []
    for item in raw:
        head = item.split(";", 1)[0]
        if "=" in head:
            name, value = head.split("=", 1)
            pairs.append(f"{name.strip()}={value.strip()}")
    return "; ".join(pairs)


def project(row: dict, pid: str) -> dict:
    user = row.get("user") or {}
    return {
        "id": str(row.get("id") or ""),
        "bid": row.get("bid"),
        "post_id": pid,
        "root_id": str(row.get("rootid") or row.get("id") or ""),
        "parent_id": str(row.get("rootid") or row.get("id") or ""),
        "author": user.get("screen_name"),
        "author_id": str(user.get("id") or ""),
        "text": re.sub(r"<[^>]+>", "", str(row.get("text") or "")),
        "created_at": row.get("created_at"),
        "source": row.get("source"),
        "like_count": row.get("like_count"),
        "reply_count": row.get("total_number") or row.get("comments_count"),
        "floor": row.get("floor_number"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", default="",
                        help="weibo post URL or numeric mid (optional when "
                             "--merge-from is used)")
    parser.add_argument("--merge-from", default="",
                        help="comma separated result directories from earlier "
                             "batches; unions them by comment id instead of crawling")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=40, help="max pages (1-700)")
    parser.add_argument("--count", type=int, default=20, help="rows per page (10-50)")
    parser.add_argument("--flow", choices=("0", "1", "both"), default="both",
                        help="0 hot order (shallow: 317 comments), 1 time order "
                             "(deep: 3,934+ comments), both merges them")
    parser.add_argument("--max-items", type=int, default=0, help="stop after N rows (0=no cap)")
    parser.add_argument("--include-replies", action="store_true",
                        help="also page hotFlowChild for second-level replies")
    parser.add_argument("--max-reply-roots", type=int, default=20,
                        help="how many roots to expand when --include-replies (1-200)")
    parser.add_argument("--reply-pages", type=int, default=3,
                        help="pages per root via hotFlowChild (1-20)")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--empty-retries", type=int, default=2,
                        help="retries when a page comes back empty but the "
                             "crawl has not reached --pages; empty pages are "
                             "intermittent on the anonymous window (0-5)")
    parser.add_argument("--start-cursor", default="",
                        help="resume paging from a cursor saved by a previous "
                             "run (see next_cursor in the receipt); let the hourly "
                             "quota reset between batches")
    parser.add_argument("--start-cursor-type", type=int, default=0,
                        help="max_id_type that accompanied --start-cursor")
    parser.add_argument("--pause-seconds", type=float, default=0.0,
                        help="sleep between pages; slows the crawl so the server's "
                             "per-request throttle does not kick in")
    parser.add_argument("--proxy", default="")
    args = parser.parse_args(argv)

    empty_retries = max(0, min(5, getattr(args, "empty_retries", 2)))
    if not 1 <= args.pages <= 700:
        parser.error("--pages must be 1-700")
    if not 10 <= args.count <= 50:
        parser.error("--count must be 10-50")

    merge_dirs = [d.strip() for d in (args.merge_from or "").split(",") if d.strip()]
    if merge_dirs:
        merged: dict[str, dict] = {}
        last_cursor, last_type = "", 0
        sources = []
        for directory in merge_dirs:
            marker = Path(directory).expanduser() / "weibo-light-result.json"
            if not marker.is_file():
                sources.append({"dir": directory, "error": "missing_result"})
                continue
            try:
                payload = json.loads(marker.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                sources.append({"dir": directory, "error": "invalid_result"})
                continue
            if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
                sources.append({"dir": directory, "error": "schema_mismatch"})
                continue
            source_post = str(payload.get("post_id") or "")
            if args.post and source_post != str(args.post):
                sources.append({"dir": directory, "error": "post_id_mismatch",
                                "post_id": payload.get("post_id")})
                continue
            if payload.get("status") not in ("ok", "partial"):
                sources.append({"dir": directory, "error": "source_not_ok",
                                "status": payload.get("status"), "post_id": payload.get("post_id")})
                continue
            before = len(merged)
            for row in payload.get("items") or []:
                key = str(row.get("id") or "")
                if key:
                    merged.setdefault(key, row)
            if payload.get("next_cursor"):
                last_cursor = payload["next_cursor"]
                last_type = payload.get("next_cursor_type") or 0
            sources.append({"dir": directory, "rows": len(payload.get("items") or []),
                            "added": len(merged) - before,
                            "post_id": payload.get("post_id")})
        source_errors = [s for s in sources if s.get("error")]
        primary_error = source_errors[0]["error"] if source_errors else None
        out = Path(args.output_dir).resolve()
        out.mkdir(parents=True, exist_ok=True)
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": ("partial" if source_errors else "ok") if merged else ("failed" if source_errors else "empty"),
            "error": primary_error if not merged else None,
            "stop_reason": primary_error,
            "post_id": args.post or next((s.get("post_id") for s in sources
                                          if s.get("post_id")), ""),
            "route": "merge",
            "items": list(merged.values()),
            "comments_returned": len(merged),
            "merged_from": sources,
            "next_cursor": last_cursor,
            "next_cursor_type": last_type,
            "anonymous_visitor_used": False,
            "cookies_persisted": False,
            "browser_used": False,
            "complete": False,
            "limitations": [
                "Merged view of several earlier batches, unioned by comment id.",
                "next_cursor comes from the most recent batch that had one.",
            ],
        }
        (out / "weibo-light-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": result["status"],
                          "mode": "merge", "comments_returned": len(merged),
                          "sources": len(sources)}, ensure_ascii=True))
        return 0 if merged else 2

    if not args.post:
        parser.error("--post is required unless --merge-from is used")
    pid = post_id(args.post)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    if args.proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": args.proxy, "https": args.proxy}))
        urllib.request.install_opener(opener)

    cookie = visitor(args.timeout)
    if not cookie:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "visitor_bootstrap_failed"}, ensure_ascii=True))
        return 2

    rows: dict[str, dict] = {}
    total_hint = None
    started = time.time()
    page_log: list[dict] = []
    flow_reports: list[dict] = []
    # Hot order stops early (~317) while time order pages deep (3,934+ on the same
    # post). Running both and merging by comment id is strictly better than either.
    flows = ["0", "1"] if args.flow == "both" else [args.flow]

    for flow in flows:
        cursor, cursor_type = 0, 0
        if args.start_cursor and flow == flows[0]:
            cursor = args.start_cursor
            cursor_type = max(0, min(1, args.start_cursor_type))
        pages_read = 0
        stop = "MAX_PAGES"
        flow_added = 0
        barren = 0
        barren_empty = 0
        for page in range(1, args.pages + 1):
            params = [("is_reload", 1 if page == 1 else 0), ("id", pid),
                      ("is_show_bulletin", 2), ("is_mix", 0), ("count", args.count),
                      ("fetch_level", 0), ("locale", "zh-CN"), ("flow", flow),
                      ("max_id", cursor), ("max_id_type", cursor_type)]
            url = BASE + "?" + urllib.parse.urlencode(params)
            try:
                payload = json.loads(call(url, cookie, args.timeout))
            except SystemExit as exc:
                stop = f"transport:{exc}"
                break
            except ValueError:
                stop = "invalid_json"
                break

            envelope = payload.get("data")
            if isinstance(envelope, dict):
                fresh_rows = envelope.get("data") or []
                next_cursor = envelope.get("max_id")
                next_type = envelope.get("max_id_type")
                shape = "nested"
            else:
                fresh_rows = envelope or []
                next_cursor = payload.get("max_id")
                next_type = payload.get("max_id_type")
                shape = "flat"
            if total_hint is None:
                total_hint = (envelope.get("total_number") if isinstance(envelope, dict)
                              else payload.get("total_number"))

            added = 0
            for row in fresh_rows:
                if not isinstance(row, dict):
                    continue
                item = project(row, pid)
                if not item["id"] or item["id"] in rows:
                    continue
                rows[item["id"]] = item
                added += 1
            flow_added += added
            pages_read = page
            page_log.append({"flow": flow, "page": page, "shape": shape,
                             "rows": len(fresh_rows), "added": added,
                             "cursor_out": str(next_cursor)[:24]})

            if not fresh_rows:
                # An empty page is intermittent, not necessarily the end of the window.
                if barren_empty < empty_retries and page < args.pages:
                    barren_empty += 1
                    time.sleep(1.0 * barren_empty)
                    continue
                stop = "empty"
                break
            barren_empty = 0
            if added == 0:
                # Time order repeats the hot-order page first, so a single page with
                # nothing new must not end the crawl — the deeper pages still hold
                # fresh ids. Only give up after several consecutive barren pages.
                barren += 1
                if barren >= 6:
                    stop = "no_new_ids"
                    break
            else:
                barren = 0
            if args.max_items and len(rows) >= args.max_items:
                stop = "MAX_ITEMS"
                break
            if next_cursor in (None, 0, "0") or str(next_cursor) == str(cursor):
                stop = "cursor_stalled"
                break
            cursor = next_cursor
            try:
                cursor_type = int(next_type) if next_type not in (None, "") else cursor_type
            except (TypeError, ValueError):
                pass
        flow_reports.append({"flow": flow, "pages_read": pages_read,
                             "added": flow_added, "stop_reason": stop,
                             "next_cursor": cursor, "next_cursor_type": cursor_type})
        if args.max_items and len(rows) >= args.max_items:
            break

    stop = flow_reports[-1]["stop_reason"] if flow_reports else "NO_FLOW"
    pages_read = sum(r["pages_read"] for r in flow_reports)

    reply_reports: list[dict] = []
    if args.include_replies and rows:
        roots = [r for r in rows.values()
                 if str(r.get("id", "")).isdigit()
                 and int(r.get("reply_count") or 0) > 0]
        roots.sort(key=lambda r: -int(r.get("reply_count") or 0))
        for root in roots[:max(1, min(200, args.max_reply_roots))]:
            cid = root["id"]
            cursor, added, pages = 0, 0, 0
            for page in range(1, max(1, min(20, args.reply_pages)) + 1):
                url = (CHILD + "?" + urllib.parse.urlencode(
                    {"cid": cid, "max_id": cursor, "max_id_type": 0}))
                try:
                    payload = json.loads(call(url, cookie, args.timeout))
                except (SystemExit, ValueError):
                    break
                envelope = payload.get("data")
                if isinstance(envelope, dict):
                    fresh = envelope.get("data") or []
                    nxt = envelope.get("max_id")
                else:
                    fresh = envelope or []
                    nxt = payload.get("max_id")
                pages = page
                for row in fresh:
                    if not isinstance(row, dict):
                        continue
                    item = project(row, pid)
                    if not item["id"] or item["id"] in rows:
                        continue
                    item["parent_id"] = cid
                    item["kind"] = "reply"
                    rows[item["id"]] = item
                    added += 1
                if not fresh or nxt in (None, 0, "0") or str(nxt) == str(cursor):
                    break
                cursor = nxt
            reply_reports.append({"root": cid, "pages": pages, "added": added})

    items = list(rows.values())
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if items else "empty",
        "post_id": pid,
        "route": f"{BASE}?flow={args.flow}",
        "flows": flow_reports,
        "next_cursor": flow_reports[0]["next_cursor"] if flow_reports else "",
        "next_cursor_type": flow_reports[0]["next_cursor_type"] if flow_reports else 0,
        "reply_expansion": reply_reports,
        "replies_returned": sum(r["added"] for r in reply_reports),
        "items": items,
        "comments_returned": len(items),
        "total_hint": total_hint,
        "pages_read": pages_read,
        "stop_reason": stop,
        "page_log": page_log[-12:],
        "anonymous_visitor_used": True,
        "cookies_persisted": False,
        "browser_used": False,
        "automatic_retries": 3,
        "complete": False,
        "elapsed_seconds": round(time.time() - started, 1),
        "limitations": [
            "Anonymous visitor session minted in memory; no user cookie or login is read.",
            "Only the public PC AJAX comment window is exposed; total_hint is the post's own counter, not a promise.",
            "A nested envelope means the server withheld the paging cursor; that page is recorded as-is.",
        ],
    }
    marker = out / "weibo-light-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "post_id": pid, "comments_returned": len(items),
                      "total_hint": total_hint, "pages_read": pages_read,
                      "stop_reason": stop}, ensure_ascii=True))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
