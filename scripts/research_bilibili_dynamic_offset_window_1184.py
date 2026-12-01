"""Read Bilibili dynamic root comments with the server-issued WBI offset cursor.

Each page uses the next_offset returned by the public endpoint as an opaque
pagination cursor; it is hashed before being written to disk. One signed GET
per page, no login/cookie/token/profile, no captcha bypass, no identity
rotation and no retry. Hinted totals are not coverage; every run is bounded.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402

SCHEMA = "research-bilibili-dynamic-offset-window-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(value: bytes | str) -> str:
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "dynamic-offset-window-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "public_nav_mixin_unavailable"}, ensure_ascii=True))
        return 2
    (out / "nav.json").write_bytes(json.dumps(nav.get("json") or {}, ensure_ascii=False).encode("utf-8"))
    offset: str | None = None
    seen_offsets: set[str] = set()
    roots: dict[str, dict[str, Any]] = {}
    pages: list[dict[str, Any]] = []
    hinted = 0
    stop_reason = "max_pages"
    for index in range(1, args.pages + 1):
        if index > 1 and args.pause_seconds:
            time.sleep(args.pause_seconds)
        params: dict[str, Any] = {
            "type": args.reply_type, "oid": str(args.oid), "mode": args.mode,
            "ps": 20, "web_location": 1315875, "plat": 1,
        }
        if offset:
            params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
        url = "https://api.bilibili.com/x/v2/reply/wbi/main?" + urlencode(wbi.wbi_sign(params, mixin))
        response = bc.api_get(url, args.timeout)
        failure = bc.error_for(response)
        raw = json.dumps(response.get("json") or {}, ensure_ascii=False).encode("utf-8")
        name = f"page-{index:04d}.json"
        (out / name).write_bytes(raw)
        data = (response.get("json") or {}).get("data") or {}
        cursor = data.get("cursor") or {}
        next_offset = ((cursor.get("pagination_reply") or {}).get("next_offset"))
        hinted = cursor.get("all_count") or hinted
        replies = data.get("replies") or []
        for row in replies:
            if not isinstance(row, dict) or not row.get("rpid"):
                continue
            key = str(row["rpid"])
            roots.setdefault(key, {
                "rpid": key, "mid": row.get("mid"),
                "content": (row.get("content") or {}).get("message", "")[:1200]
                           if isinstance(row.get("content"), dict) else "",
                "like": row.get("like"), "rcount": row.get("rcount"),
                "reply_count": row.get("reply_count"),
            })
        pages.append({
            "page": index, "http_status": response.get("status"), "api_error": failure,
            "raw_file": name, "raw_bytes": len(raw), "raw_sha256": sha(raw),
            "replies_on_page": len(replies), "unique_roots_so_far": len(roots),
            "is_end": cursor.get("is_end"),
            "cursor_sha256": sha(next_offset) if next_offset else None,
            "mode": cursor.get("mode"),
        })
        if failure or not next_offset or cursor.get("is_end") is True:
            stop_reason = "api_error" if failure else ("no_next_offset" if not next_offset else "is_end")
            break
        if next_offset in seen_offsets:
            stop_reason = "repeated_cursor"
            break
        seen_offsets.add(next_offset)
        offset = next_offset
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": args.oid,
        "reply_type": args.reply_type, "mode": args.mode, "requested_pages": args.pages,
        "pages_read": len(pages), "proxy": args.proxy, "stop_reason": stop_reason,
        "unique_root_count": len(roots), "hinted_root_count": hinted,
        "roots": [roots[key] for key in sorted(roots, key=lambda x: int(x))],
        "pages": pages, "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "The next_offset cursor is produced by the public server and is hashed before disk.",
            "One bounded window on one dynamic; a hinted all_count is not coverage and no full tree is claimed.",
            "No login, cookie, token, browser profile, captcha bypass, identity rotation or retry is used.",
            "Child replies are not expanded by this adapter; they remain separate bounded evidence.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "pages_read": len(pages), "stop_reason": stop_reason,
                      "unique_root_count": len(roots), "hinted_root_count": hinted,
                      "complete": False}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--reply-type", type=int, default=11)
    parser.add_argument("--mode", type=int, default=3)
    parser.add_argument("--pages", type=int, default=120)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--pause-seconds", type=float, default=0.2)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 300 or not 0 <= args.pause_seconds <= 5:
        raise ValueError("invalid_pages_or_pause")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())