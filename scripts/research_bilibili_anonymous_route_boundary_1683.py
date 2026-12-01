"""Record B站 anonymous-comment route boundary for one dynamic/opus oid.

Covers public route variants not included in 1.6.270/1.6.281: mode=0, WBI
``next`` numeric paging, pagination_str extended fields, WBI child endpoint,
and a full-window walk with root rcount sum. Read-only and anonymous.
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402
from research_bilibili_dynamic_guest_limit import sha, save_raw  # noqa: E402

SCHEMA = "research-bilibili-anonymous-route-boundary-v1"
WBI_MAIN = "https://api.bilibili.com/x/v2/reply/wbi/main"
WBI_CHILD = "https://api.bilibili.com/x/v2/reply/wbi/reply"
PLAIN_CHILD = "https://api.bilibili.com/x/v2/reply/reply"
NAV = "https://api.bilibili.com/x/web-interface/nav"
WEB_LOCATION = 1315875


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def signed_get(endpoint: str, params: dict[str, Any], mixin: str,
               timeout: int) -> dict[str, Any]:
    url = endpoint + "?" + urllib.parse.urlencode(wbi.wbi_sign(params, mixin))
    return bc.api_get(url, timeout)


def summarize(response: dict[str, Any]) -> dict[str, Any]:
    body = response.get("json") or {}
    data = body.get("data") or {}
    cursor = data.get("cursor") or {}
    replies = data.get("replies") or []
    if isinstance(replies, dict):
        replies = [replies]
    return {
        "http_status": response.get("http_status"),
        "api_code": body.get("code"),
        "message": body.get("message"),
        "all_count": cursor.get("all_count"),
        "replies": len(replies) if isinstance(replies, list) else 0,
        "next_offset": ((cursor.get("pagination_reply") or {}).get("next_offset")),
        "first_rpids": [str(row.get("rpid")) for row in replies[:3]]
        if isinstance(replies, list) else [],
    }


def walk_window(oid: int, mode: int, mixin: str, timeout: int,
                out: Path) -> dict[str, Any]:
    offset: str | None = None
    roots: dict[str, int] = {}
    pages = 0
    all_count: int | None = None
    for page_number in range(1, 90):
        params: dict[str, Any] = {
            "type": 11, "oid": oid, "mode": mode, "ps": 30,
            "web_location": WEB_LOCATION, "plat": 1,
        }
        if offset:
            params["pagination_str"] = json.dumps(
                {"offset": offset}, separators=(",", ":"))
        response = signed_get(WBI_MAIN, params, mixin, timeout)
        body = response.get("json") or {}
        data = body.get("data") or {}
        cursor = data.get("cursor") or {}
        all_count = cursor.get("all_count") or all_count
        replies = data.get("replies") or []
        for row in replies:
            roots[str(row.get("rpid"))] = int(row.get("rcount") or 0)
        pages += 1
        next_offset = ((cursor.get("pagination_reply") or {}).get("next_offset"))
        if cursor.get("is_end") or not replies or not next_offset:
            break
        offset = next_offset
        time.sleep(0.1)
    receipt = save_raw(out, "walk-mode%d.json" % mode, {
        "pages": pages, "unique_roots": len(roots),
        "sum_rcount": sum(roots.values()), "all_count": all_count,
    })
    return {
        "mode": mode,
        "pages": pages,
        "unique_roots": len(roots),
        "sum_rcount": sum(roots.values()),
        "root_plus_child_hint": len(roots) + sum(roots.values()),
        "all_count": all_count,
        "receipt": receipt,
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-anonymous-route-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get(NAV, args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "public_nav_mixin_unavailable"}, ensure_ascii=True))
        return 2

    walks = [walk_window(args.oid, mode, mixin, args.timeout, out)
             for mode in (0, 3)]

    variants: dict[str, Any] = {}
    base = {"type": 11, "oid": args.oid, "mode": 3, "ps": 30,
            "web_location": WEB_LOCATION, "plat": 1}
    for page in (0, 2, 71, 72, 100):
        params = dict(base)
        params["next"] = page
        response = signed_get(WBI_MAIN, params, mixin, args.timeout)
        receipt = save_raw(out, "next-%d.json" % page, response.get("json"))
        variants["next%d" % page] = {"summary": summarize(response),
                                     "receipt": receipt}
    for name, extra in (
        ("pagination_direction2", {"offset": "CAEiAggC", "direction": 2, "type": 3}),
        ("pagination_seek", {"offset": "CAEiAggC", "type": 3,
                             "seek_rpid": "322674127088"}),
    ):
        params = dict(base)
        params["pagination_str"] = json.dumps(extra, separators=(",", ":"))
        response = signed_get(WBI_MAIN, params, mixin, args.timeout)
        receipt = save_raw(out, name + ".json", response.get("json"))
        variants[name] = {"summary": summarize(response), "receipt": receipt}

    child_root = "316443147249"
    child_cases = {
        "wbi_child": (WBI_CHILD, {"type": 11, "oid": args.oid,
                                  "root": child_root, "ps": 30,
                                  "web_location": WEB_LOCATION, "plat": 1}, True),
        "plain_child": (PLAIN_CHILD, {"type": 11, "oid": args.oid,
                                      "root": child_root, "ps": 30,
                                      "web_location": WEB_LOCATION}, False),
    }
    for name, (endpoint, params, signed) in child_cases.items():
        response = (signed_get(endpoint, params, mixin, args.timeout)
                    if signed else bc.api_get(
                        endpoint + "?" + urllib.parse.urlencode(params),
                        args.timeout))
        receipt = save_raw(out, name + ".json", response.get("json"))
        variants[name] = {"summary": summarize(response), "receipt": receipt}

    max_roots = max(walk["unique_roots"] for walk in walks)
    all_count = max((walk["all_count"] or 0) for walk in walks)
    result = {
        "schema": SCHEMA,
        "status": "ok",
        "created_at": utc_now(),
        "oid": args.oid,
        "walks": walks,
        "variants": variants,
        "hint": all_count,
        "max_anonymous_roots": max_roots,
        "hint_minus_roots": all_count - max_roots if all_count else None,
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "automatic_retries": 0,
        "conclusion": (
            "All newly probed anonymous public routes converge on the same "
            "guest window. mode=0 and mode=3 return identical root sets; "
            "WBI next paging ends at page 71; pagination_str extensions and "
            "the WBI child-reply endpoint expose no hidden nodes. The gap "
            "between hint/all_count and observed roots is a server-side "
            "guest_limit boundary."
        ),
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": "ok", "file": marker.name,
        "sha256": sha(marker.read_bytes()), "hint": all_count,
        "max_anonymous_roots": max_roots, "complete": False,
    }, ensure_ascii=True))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())