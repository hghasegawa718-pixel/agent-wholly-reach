"""Build a bounded Bilibili tree from WBI sort union roots plus public child pages.

The video's reply total counts roots and nested replies. Reading both WBI sort
windows and then the public child endpoint for every root that declares replies
therefore recovers most of the reported total. No login, cookie, token or
browser profile is read; a complete tree is never claimed.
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
import json
import http.cookiejar
from pathlib import Path
from urllib.parse import urlencode
import time
from urllib.request import HTTPCookieProcessor, Request, build_opener

from research_bilibili_comments import api_get, error_for, file_sha256, normalize_reply, parse_video_id, utc_now
from research_bilibili_wbi_comments import wbi_mixin_key
from research_bilibili_wbi_union import merge, read_mode

SCHEMA = "research-bilibili-union-tree-v1"


def fresh_visitor_session(timeout: int):
    """Create a fresh anonymous site-issued session; never read user browser state."""
    jar = http.cookiejar.CookieJar()
    opener = build_opener(HTTPCookieProcessor(jar))
    opener.open(Request("https://www.bilibili.com/", headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/146.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml",
    }), timeout=timeout).read(2000)
    return opener, jar


def session_get(opener, url: str, timeout: int):
    request = Request(url, headers={
        "Accept": "application/json,text/plain,*/*",
        "Referer": "https://www.bilibili.com/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/146.0 Safari/537.36",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read()
            parsed = json.loads(raw.decode("utf-8"))
        return {"http_status": 200, "json": parsed, "error": None}
    except Exception as exc:  # network or parse: keep a typed receipt only
        return {"http_status": None, "json": None,
                "error": f"{type(exc).__name__}: {str(exc)[:120]}"}


def read_children(aid: str, root: str, pages: int, timeout: int, opener, delay: float):
    rows = []
    receipts = []
    for number in range(1, pages + 1):
        url = "https://api.bilibili.com/x/v2/reply/reply?" + urlencode({
            "oid": aid, "type": 1, "root": root, "pn": number, "ps": 20,
        })
        response = session_get(opener, url, timeout)
        failure = error_for(response)
        batch = (((response.get("json") or {}).get("data") or {}).get("replies") or [])
        receipts.append({"root": root, "page": number, "http_status": response.get("http_status"),
                         "rows": len(batch), "error": failure})
        rows.extend(normalize_reply(row) for row in batch)
        if failure or not batch or number >= pages:
            break
        if delay:
            time.sleep(delay)
    return rows, receipts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=10)
    parser.add_argument("--page-size", type=int, default=49)
    parser.add_argument("--child-pages", type=int, default=5)
    parser.add_argument("--child-delay", type=float, default=0.6)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 20 or not 1 <= args.page_size <= 49:
        parser.error("pages 1-20 and page_size 1-49 required")
    if not 1 <= args.child_pages <= 50:
        parser.error("child-pages 1-50 required")
    if not 0 <= args.child_delay <= 5:
        parser.error("child-delay 0-5 seconds required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-union-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    video = parse_video_id(args.input)
    view = api_get("https://api.bilibili.com/x/web-interface/view?"
                   + urlencode({video["kind"]: video["value"]}), args.timeout)
    failure = error_for(view)
    if failure or not (view.get("json") or {}).get("data"):
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": failure or "invalid_view_response"}, ensure_ascii=True))
        return 2
    info = view["json"]["data"]
    aid = str(info["aid"])
    nav = api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "wbi_key_unavailable"}, ensure_ascii=True))
        return 2
    all_roots = []
    root_receipts = []
    for mode in (3, 2):
        rows, receipts = read_mode(aid, mode, args.page_size, args.pages, mixin, args.timeout)
        all_roots.extend(rows)
        root_receipts.extend(receipts)
    roots = merge(all_roots)
    children = []
    child_receipts = []
    child_root_count = 0
    visitor_opener, visitor_jar = fresh_visitor_session(args.timeout)
    visitor_cookie_names = sorted(cookie.name for cookie in visitor_jar)
    for root in roots:
        count = int(root.get("reply_count") or 0)
        rid = root.get("rpid")
        if count <= 0 or not rid:
            continue
        child_root_count += 1
        rows, receipts = read_children(aid, rid, args.child_pages, args.timeout,
                                       visitor_opener, args.child_delay)
        children.extend(rows)
        child_receipts.extend(receipts)
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "bilibili-union-tree-raw.json"
    raw.write_text(json.dumps({"view": view, "nav_status": nav.get("http_status"),
                               "root_pages": root_receipts,
                               "child_pages": child_receipts}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    hint = (info.get("stat") or {}).get("reply")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "ok" if roots else "failed",
        "input": args.input, "bvid": info.get("bvid") or video["value"], "aid": aid,
        "title": info.get("title"), "comment_total_hint": hint,
        "roots_returned": len(roots), "children_returned": len(children),
        "declared_replies_on_roots": sum(int(r.get("reply_count") or 0) for r in roots),
        "child_root_requests": child_root_count,
        "tree_nodes_reported": len(roots) + len(children),
        "hint_coverage": (round((len(roots) + len(children)) / hint, 4) if hint else None),
        "complete": False, "user_cookies_read": False,
        "site_issued_anonymous_cookie_names": visitor_cookie_names,
        "cookie_values_persisted": False, "automatic_retries": 0,
        "tool": {"name": "bilibili-public-wbi-union-tree", "read_only": True},
        "files": [{"relative_path": raw.name, "bytes": raw.stat().st_size,
                   "sha256": file_sha256(raw)}],
        "limitations": [
            "The total hint combines root and nested replies; fetched roots and children remain a bounded anonymous window.",
            "Child pages are capped by --child-pages; deeper reply-to-reply chains may remain unread.",
            "A fresh in-memory site-issued anonymous visitor session is created; no user cookie, token, login state or browser profile is read or saved.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "roots_returned", "children_returned",
        "tree_nodes_reported", "hint_coverage")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
