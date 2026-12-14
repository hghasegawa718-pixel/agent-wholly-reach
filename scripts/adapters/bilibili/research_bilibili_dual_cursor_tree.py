"""Recover a maximal anonymous Bilibili comment tree with both child cursors.

The public child endpoint has two independent pagination shapes: a page cursor
(/reply/reply pn) and a floor cursor (/reply/detail next). A reply root can be
visible in one and missing from the other. Reading both and taking the union
recovers nodes that a single cursor misses, without login, Cookie, token or
browser profile. The result is still a bounded anonymous window and never
claimed as a complete tree.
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
import time
import urllib.parse
import http.cookiejar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener

from research_bilibili_comments import api_get, file_sha256, parse_video_id, utc_now
from research_bilibili_wbi_comments import wbi_mixin_key, read_root_page

SCHEMA = "research-bilibili-dual-cursor-tree-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/146.0 Safari/537.36")


def fresh_plain_session():
    """A fresh opener with no cookie jar at all; anonymous request only."""
    return build_opener()


def fresh_visitor_session(timeout):
    """Create a fresh site-issued anonymous session; never read user browser state."""
    jar = http.cookiejar.CookieJar()
    opener = build_opener(HTTPCookieProcessor(jar))
    try:
        opener.open(Request("https://www.bilibili.com/", headers={
            "User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
        }), timeout=timeout).read(2000)
    except Exception:
        pass
    return opener, jar


def child_get(opener, aid, root, endpoint, cursor_name, cursor_value, timeout):
    params = {"type": 1, "oid": aid, "root": root, "ps": 20, cursor_name: cursor_value}
    url = "https://api.bilibili.com/x/v2/reply/" + endpoint + "?" + urllib.parse.urlencode(params)
    request = Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/",
                                    "Accept": "application/json,text/plain,*/*"})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read()
        parsed = json.loads(raw.decode("utf-8"))
        data = parsed.get("data") or {}
        rows = ((data.get("root") or {}).get("replies") if endpoint == "detail" else None) \
            or data.get("replies") or []
        cursor = data.get("cursor") or {}
        return {"http_status": 200, "code": parsed.get("code"), "rows": rows,
                "cursor": cursor, "sha256": hashlib.sha256(raw).hexdigest(), "error": None}
    except Exception as exc:
        return {"http_status": None, "code": None, "rows": [], "cursor": {}, "sha256": None,
                "error": f"{type(exc).__name__}: {str(exc)[:120]}"}


def read_children(opener, aid, root, shape, cap, timeout, delay):
    ids = set()
    receipts = []
    cursor = 1
    endpoint, cursor_name = ("detail", "next") if shape == "floor" else ("reply", "pn")
    for number in range(1, cap + 1):
        response = child_get(opener, aid, root, endpoint, cursor_name, cursor, timeout)
        batch = response["rows"]
        for row in batch:
            if isinstance(row, dict) and row.get("rpid"):
                ids.add(str(row["rpid"]))
        receipts.append({"root": root, "shape": shape, "page": number,
                         "rows": len(batch), "code": response["code"],
                         "http_status": response["http_status"], "error": response["error"],
                         "sha256": response["sha256"]})
        if response["error"] or not batch:
            break
        if shape == "floor":
            nxt = response["cursor"].get("next")
            if response["cursor"].get("is_end") or nxt is None or nxt == cursor:
                break
            cursor = nxt
        else:
            if len(batch) < 20:
                break
            cursor += 1
        if delay:
            time.sleep(delay)
    return ids, receipts


def top_ids(batch, top_batch):
    return {str(row.get("rpid_str") or row.get("rpid")) for row in (top_batch or [])
            if isinstance(row, dict) and (row.get("rpid_str") or row.get("rpid"))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--root-pages", type=int, default=20)
    parser.add_argument("--page-size", type=int, default=49)
    parser.add_argument("--child-cap", type=int, default=200)
    parser.add_argument("--child-delay", type=float, default=0.02)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args(argv)
    if not 1 <= args.root_pages <= 20 or not 1 <= args.page_size <= 49:
        parser.error("root-pages 1-20 and page-size 1-49 required")
    if not 1 <= args.child_cap <= 500:
        parser.error("child-cap 1-500 required")
    if not 0 <= args.child_delay <= 5:
        parser.error("child-delay 0-5 seconds required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dual-cursor-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    video = parse_video_id(args.input)
    view = api_get("https://api.bilibili.com/x/web-interface/view?"
                   + urllib.parse.urlencode({video["kind"]: video["value"]}), args.timeout)
    info = (view.get("json") or {}).get("data")
    if not info:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "invalid_view_response"}, ensure_ascii=True))
        return 2
    aid = str(info["aid"])
    nav = api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "wbi_key_unavailable"}, ensure_ascii=True))
        return 2
    roots = {}
    root_receipts = []
    for mode in (3, 2):
        offset = None
        for number in range(1, args.root_pages + 1):
            response, data, failure = read_root_page(aid, mode, args.page_size, offset,
                                                     mixin, args.timeout)
            batch = (data or {}).get("replies") or []
            top_batch = (data or {}).get("top_replies") or []
            for row in list(top_batch) + list(batch):
                rid = str(row.get("rpid_str") or row.get("rpid") or "")
                if rid and rid not in roots:
                    roots[rid] = {"rpid": rid, "rcount": int(row.get("rcount") or 0),
                                  "is_top": rid in top_ids(batch, top_batch)}
            cursor = (data or {}).get("cursor") or {}
            root_receipts.append({"mode": mode, "page": number, "rows": len(batch),
                                  "is_end": bool(cursor.get("is_end")), "error": failure})
            if failure or cursor.get("is_end") or not batch:
                break
            offset = ((cursor.get("pagination_reply") or {}).get("next_offset")) or None
            if not offset:
                break
            time.sleep(0.12)
    plain_opener = fresh_plain_session()
    visitor_opener, visitor_jar = fresh_visitor_session(args.timeout)
    visitor_cookie_names = sorted(cookie.name for cookie in visitor_jar)
    floor_ids = set()
    page_ids = set()
    child_receipts = []
    per_root = []
    for rid, meta in roots.items():
        if meta["rcount"] <= 0:
            continue
        fids, freceipts = read_children(plain_opener, aid, rid, "floor", args.child_cap,
                                       args.timeout, args.child_delay)
        pids, preceipts = read_children(visitor_opener, aid, rid, "page", args.child_cap,
                                       args.timeout, args.child_delay)
        floor_ids |= fids
        page_ids |= pids
        child_receipts.extend(freceipts)
        child_receipts.extend(preceipts)
        per_root.append({"root": rid, "rcount_hint": meta["rcount"],
                         "floor_nodes": len(fids), "page_nodes": len(pids),
                         "floor_only": sorted(fids - pids), "page_only": sorted(pids - fids)})
    children = floor_ids | page_ids
    tree = set(roots) | children
    hint = (info.get("stat") or {}).get("reply")
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "bilibili-dual-cursor-tree-raw.json"
    raw.write_text(json.dumps({"view": view, "nav_status": nav.get("http_status"),
                               "root_pages": root_receipts, "child_pages": child_receipts},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if roots else "failed",
        "input": args.input, "bvid": info.get("bvid") or video["value"], "aid": aid,
        "title": info.get("title"), "comment_total_hint": hint,
        "roots_returned": len(roots),
        "top_roots": sum(1 for r in roots.values() if r.get("is_top")),
        "declared_replies_on_roots": sum(r["rcount"] for r in roots.values()),
        "floor_cursor_nodes": len(floor_ids), "page_cursor_nodes": len(page_ids),
        "floor_only_nodes": len(floor_ids - page_ids), "page_only_nodes": len(page_ids - floor_ids),
        "union_child_nodes": len(children), "tree_nodes_reported": len(tree),
        "hint_coverage": round(len(tree) / hint, 4) if hint else None,
        "missing_vs_hint": max(0, hint - len(tree)) if hint else None,
        "per_root": per_root,
        "complete": False, "authentication": "none", "cookies_read": False,
        "floor_cursor_session": "fresh_plain_no_cookie_jar",
        "page_cursor_session": "fresh_site_issued_anonymous_visitor",
        "site_issued_anonymous_cookie_names": visitor_cookie_names,
        "cookie_values_persisted": False,
        "tokens_read": False, "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "tool": {"name": "bilibili-public-dual-cursor-tree", "read_only": True},
        "files": [{"relative_path": raw.name, "bytes": raw.stat().st_size,
                   "sha256": file_sha256(raw)}],
        "limitations": [
            "The two child cursors expose overlapping but different anonymous windows; their union is still not a complete tree.",
            "A fresh in-memory site-issued anonymous session is used; no user cookie, token, login state or browser profile is read or saved.",
            "Pinned top_replies are a separate response container and are merged into roots.",
            "The comment total hint is a server-side count and is not proof of enumerable nodes.",
            "WBI keys are public page metadata; no login, Cookie, token, browser profile or CAPTCHA bypass is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "roots_returned", "floor_cursor_nodes", "page_cursor_nodes",
        "page_only_nodes", "union_child_nodes", "tree_nodes_reported", "hint_coverage",
        "missing_vs_hint")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
