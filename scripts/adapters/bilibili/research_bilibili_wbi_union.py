"""Merge B站 public WBI root comments from both sort orders.

Mode 3 is hot sorting and mode 2 is chronological. Each order has its own
pagination window; the union can expose root comments that one order omits.
This adapter uses the site's public WBI-signed endpoint only, with no login,
cookie, token or browser profile, and never claims a complete comment tree.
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
from pathlib import Path
import time
from typing import Any

from research_bilibili_comments import api_get, error_for, file_sha256, parse_video_id, utc_now
from research_bilibili_wbi_comments import wbi_mixin_key, read_root_page

SCHEMA = "research-bilibili-wbi-union-v1"


def read_mode(aid: str, mode: int, page_size: int, pages: int, mixin: str, timeout: int):
    rows: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    offset = None
    for number in range(1, pages + 1):
        response, data, failure = read_root_page(aid, mode, page_size, offset, mixin, timeout)
        batch = []
        for key in ("replies", "top_replies", "top", "hots"):
            value = (data or {}).get(key) or []
            batch.extend(value if isinstance(value, list) else [value])
        cursor = (data or {}).get("cursor") or {}
        receipts.append({
            "mode": mode, "page": number, "http_status": response.get("http_status"),
            "rows": len(batch), "is_end": bool(cursor.get("is_end")), "error": failure,
        })
        for row in batch:
            content = row.get("content") or {}
            member = row.get("member") or {}
            rows.append({
                "rpid": str(row.get("rpid_str") or row.get("rpid") or "") or None,
                "author": member.get("uname"),
                "author_id": str(member.get("mid")) if member.get("mid") is not None else None,
                "text": content.get("message"),
                "like_count": row.get("like"),
                "reply_count": row.get("rcount"),
                "created_at": row.get("ctime"),
                "parent": str(row.get("parent_str") or row.get("parent") or "") or None,
                "root": str(row.get("root_str") or row.get("root") or "") or None,
                "sort_mode": mode,
            })
        if failure or cursor.get("is_end") or not batch:
            break
        offset = (((cursor.get("pagination_reply") or {}).get("next_offset")) or None)
        if not offset:
            break
        time.sleep(0.25)
    return rows, receipts


def merge(rows):
    seen = set()
    out = []
    for row in rows:
        key = row.get("rpid")
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=10)
    parser.add_argument("--page-size", type=int, default=49)
    parser.add_argument("--modes", type=int, nargs="+", choices=(2, 3), default=[3, 2])
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 20 or not 1 <= args.page_size <= 49:
        parser.error("pages 1-20 and page_size 1-49 required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-wbi-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    video = parse_video_id(args.input)
    view = api_get("https://api.bilibili.com/x/web-interface/view?"
                   + __import__("urllib.parse", fromlist=["urlencode"]).urlencode(
                       {video["kind"]: video["value"]}), args.timeout)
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
    all_rows = []
    receipts = []
    for mode in args.modes:
        rows, mode_receipts = read_mode(aid, mode, args.page_size, args.pages, mixin, args.timeout)
        all_rows.extend(rows)
        receipts.extend(mode_receipts)
    merged = merge(all_rows)
    raw = out / "bilibili-wbi-union-raw.json"
    out.mkdir(parents=True, exist_ok=True)
    raw.write_text(json.dumps({"view": view, "nav_status": nav.get("http_status"),
                               "pages": receipts}, ensure_ascii=False, indent=2), encoding="utf-8")
    per_mode = {str(mode): sum(1 for row in all_rows if row.get("sort_mode") == mode)
                for mode in args.modes}
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if merged else "failed",
        "input": args.input, "bvid": info.get("bvid") or video["value"],
        "aid": aid, "title": info.get("title"),
        "comment_total_hint": (info.get("stat") or {}).get("reply"),
        "modes": args.modes, "per_mode_rows": per_mode,
        "roots_returned": len(merged), "union_gain_over_primary":
            len(merged) - per_mode.get(str(args.modes[0]), 0),
        "pages": receipts, "comments": merged,
        "complete": False, "cookies_read": False, "automatic_retries": 0,
        "tool": {"name": "bilibili-public-wbi-union", "read_only": True},
        "files": [{"relative_path": raw.name, "bytes": raw.stat().st_size,
                   "sha256": file_sha256(raw)}],
        "limitations": [
            "Both sort orders are bounded public windows; their union is not a complete tree.",
            "Nested reply trees require a separate endpoint.",
            "WBI keys are public page metadata; no login, cookie, token or browser profile is read.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "per_mode_rows", "roots_returned", "union_gain_over_primary")},
        ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
