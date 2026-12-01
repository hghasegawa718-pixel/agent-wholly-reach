"""Read Bilibili root comments with the public WBI-signed endpoint.

The old unsigned reply endpoint exposes only a few hot comments. The public
WBI endpoint returns paged root comments using keys published by the site's
own /x/web-interface/nav response. No login, cookie or browser profile is
used; the endpoint is read-only and results remain bounded.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from research_bilibili_comments import (  # noqa: E402
    API_HEADERS, api_get, error_for, parse_video_id, file_sha256, utc_now,
)

SCHEMA = "research-bilibili-wbi-comments-v1"
MIXIN_KEY_TABLE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43,
    5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16,
    24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59,
    6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]


def wbi_mixin_key(nav):
    try:
        images = (nav or {}).get("data", {}).get("wbi_img", {})
        img = images["img_url"].rsplit("/", 1)[-1].split(".", 1)[0]
        sub = images["sub_url"].rsplit("/", 1)[-1].split(".", 1)[0]
        if len(img) < 32 or len(sub) < 32:
            return None
        return "".join((img + sub)[index] for index in MIXIN_KEY_TABLE)[:32]
    except (AttributeError, KeyError, IndexError, TypeError):
        return None


def wbi_sign(params, mixin):
    values = dict(params)
    values["wts"] = int(time.time())
    clean = {
        key: "".join(char for char in str(value) if char not in "!'()*")
        for key, value in values.items()
    }
    query = urlencode(sorted(clean.items()))
    values["w_rid"] = hashlib.md5((query + mixin).encode("utf-8")).hexdigest()
    return values


def page_params(aid, mode, page_size, offset=None, reply_type=1):
    params = {
        "type": reply_type, "oid": str(aid), "mode": mode, "ps": page_size,
        "web_location": 1315875,
    }
    if offset:
        params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
    return params


def read_root_page(aid, mode, page_size, offset, mixin, timeout, reply_type=1):
    query = urlencode(wbi_sign(page_params(aid, mode, page_size, offset, reply_type), mixin))
    response = api_get("https://api.bilibili.com/x/v2/reply/wbi/main?" + query, timeout)
    failure = error_for(response)
    if failure:
        return response, None, failure
    data = (response.get("json") or {}).get("data") or {}
    return response, data, None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="BV id, av id or video URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=5)
    parser.add_argument("--page-size", type=int, default=20)
    parser.add_argument("--mode", type=int, choices=(2, 3), default=3)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 20 or not 1 <= args.page_size <= 49:
        parser.error("pages 1-20 and page_size 1-49 required")
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    output = Path(args.output_dir).resolve()
    marker = output / "bilibili-wbi-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        video = parse_video_id(args.input)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    view_url = ("https://api.bilibili.com/x/web-interface/view?"
                + urlencode({video["kind"]: video["value"]}))
    view = api_get(view_url, args.timeout)
    failure = error_for(view)
    if failure or not (view.get("json") or {}).get("data"):
        result = {"schema": SCHEMA, "status": "failed", "error": failure or "invalid_view_response"}
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True))
        return 2
    info = view["json"]["data"]
    aid = str(info["aid"])
    nav = api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi_mixin_key(nav.get("json"))
    if not mixin:
        result = {"schema": SCHEMA, "status": "failed", "error": "wbi_key_unavailable",
                  "nav_status": nav.get("http_status")}
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True))
        return 2
    comments = []
    pages = []
    offset = None
    terminal = None
    for page_number in range(1, args.pages + 1):
        response, data, failure = read_root_page(
            aid, args.mode, args.page_size, offset, mixin, args.timeout
        )
        cursor = data.get("cursor") or {} if data else {}
        pages.append({
            "page": page_number, "http_status": response.get("http_status"),
            "error": failure, "rows": len((data or {}).get("replies") or []),
            "is_end": bool(cursor.get("is_end")),
        })
        if failure:
            terminal = failure
            break
        for row in (data or {}).get("replies") or []:
            content = row.get("content") or {}
            member = row.get("member") or {}
            comments.append({
                "rpid": str(row.get("rpid_str") or row.get("rpid") or "") or None,
                "author": member.get("uname"),
                "author_id": str(member.get("mid")) if member.get("mid") is not None else None,
                "text": content.get("message"),
                "like_count": row.get("like"),
                "reply_count": row.get("rcount"),
                "created_at": row.get("ctime"),
                "parent": str(row.get("parent_str") or row.get("parent") or "") or None,
                "root": str(row.get("root_str") or row.get("root") or "") or None,
            })
        if cursor.get("is_end") or not (data or {}).get("replies"):
            break
        next_offset = (((cursor.get("pagination_reply") or {}).get("next_offset"))
                       or None)
        if not next_offset:
            break
        offset = next_offset
        time.sleep(0.25)
    raw_path = output / "bilibili-wbi-raw.json"
    raw_path.write_text(json.dumps({"view": view, "nav_status": nav.get("http_status"),
                                    "pages": pages}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if comments and terminal is None else "failed",
        "input": args.input, "bvid": info.get("bvid") or video["value"], "aid": aid,
        "title": info.get("title"),
        "comment_total_hint": (info.get("stat") or {}).get("reply"),
        "route": "public_wbi_signed_root_comments",
        "pages_requested": args.pages, "pages_read": len(pages),
        "roots_returned": len(comments), "comments": comments,
        "complete": False,
        "error": terminal,
        "automatic_retries": 0,
        "cookies_read": False,
        "tool": {"name": "bilibili-public-wbi-api", "read_only": True},
        "files": [{"relative_path": raw_path.name, "bytes": raw_path.stat().st_size,
                   "sha256": file_sha256(raw_path)}],
        "limitations": [
            "Only a configured number of public root-comment pages is read; a total hint is not proof of full coverage.",
            "Nested reply trees must be read separately with the existing public child endpoint.",
            "The WBI keys are public page metadata; no login, cookie, token or browser profile is read.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "pages_read", "roots_returned", "error")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
