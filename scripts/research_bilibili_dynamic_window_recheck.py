"""Recheck the B站 dynamic comment anonymous window with a site visitor session.

Two public anonymous request shapes are compared on the same dynamic: a plain
WBI request, which keeps the server-issued cursor window, and a normal site
visit that lets the site issue anonymous visitor identifiers in memory. The
latter switches the reply endpoint into a hot-comment window. The adapter never
uses a user login, user Cookie/token value, browser profile, captcha bypass or
identity rotation. Results stay complete=false.
"""
from __future__ import annotations
import argparse, datetime, hashlib, http.cookiejar, json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402

SCHEMA = "research-bilibili-dynamic-window-recheck-v1"
HOME = "https://www.bilibili.com/"
NAV = "https://api.bilibili.com/x/web-interface/nav"
DETAIL = "https://api.bilibili.com/x/polymer/web-dynamic/v1/detail?"
REPLY = "https://api.bilibili.com/x/v2/reply/wbi/main?"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes | str) -> str:
    value = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(value).hexdigest()


def ids_of(data: dict[str, Any]) -> set[str]:
    out: set[str] = set()
    for key in ("replies", "top_replies"):
        for row in data.get(key) or []:
            if isinstance(row, dict) and row.get("rpid"):
                out.add(str(row["rpid"]))
    top = data.get("top")
    if isinstance(top, dict) and top.get("rpid"):
        out.add(str(top["rpid"]))
    return out


def page(url: str, opener: Any, timeout: int) -> tuple[bytes, dict[str, Any]]:
    raw = opener.open(urllib.request.Request(url, headers=bc.API_HEADERS),
                      timeout=timeout).read()
    try:
        return raw, json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return raw, {"code": "non_json_response",
                     "message": "raw bytes retained"}


def signed(oid: int, reply_type: int, mode: int, ps: int, mixin: str,
           offset: str | None = None) -> str:
    params: dict[str, Any] = {"type": reply_type, "oid": oid, "mode": mode,
                              "ps": ps, "web_location": 1315875, "plat": 1}
    if offset:
        params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
    return REPLY + urllib.parse.urlencode(wbi.wbi_sign(params, mixin))


def walk(opener: Any, mixin: str, oid: int, reply_type: int, mode: int,
         ps: int, pages: int, pause: float, timeout: int,
         out: Path, tag: str) -> dict[str, Any]:
    offset: str | None = None
    found: set[str] = set()
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    stop = "max_pages"
    hinted: Any = None
    guest_limit: Any = None
    for index in range(1, pages + 1):
        if index > 1 and pause:
            time.sleep(pause)
        raw, body = page(signed(oid, reply_type, mode, ps, mixin, offset),
                         opener, timeout)
        (out / f"{tag}-page-{index:04d}.json").write_bytes(raw)
        if body.get("code") == "non_json_response":
            rows.append({"page": index, "code": "non_json_response",
                         "raw_sha256": sha(raw), "raw_bytes": len(raw),
                         "replies": 0, "unique_so_far": len(found)})
            stop = "non_json_response"
            break
        data = body.get("data") or {}
        cursor = data.get("cursor") or {}
        found |= ids_of(data)
        hinted = cursor.get("all_count") or hinted
        if "guest_limit" in cursor:
            guest_limit = cursor.get("guest_limit")
        nxt = (cursor.get("pagination_reply") or {}).get("next_offset")
        rows.append({"page": index, "code": body.get("code"),
                     "raw_sha256": sha(raw), "replies": len(data.get("replies") or []),
                     "unique_so_far": len(found), "is_end": cursor.get("is_end"),
                     "cursor_sha256": sha(nxt) if nxt else None})
        if body.get("code") not in (0, None):
            stop = "api_code_" + str(body.get("code"))
            break
        if not nxt:
            stop = "no_next_offset"
            break
        if cursor.get("is_end") is True:
            stop = "is_end"
            break
        if nxt in seen:
            stop = "repeated_cursor"
            break
        seen.add(nxt)
        offset = nxt
    return {"pages": rows, "pages_read": len(rows), "stop": stop,
            "unique_ids": len(found), "hinted_all_count": hinted,
            "guest_limit": guest_limit}


def resolve_dynamic(dynamic_id: int, opener: Any, timeout: int, out: Path) -> tuple[int, int, str]:
    url = DETAIL + urllib.parse.urlencode({"timezone_offset": -480, "id": str(dynamic_id)})
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"})
    raw = opener.open(request, timeout=timeout).read()
    try:
        body = json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError as exc:
        raise ValueError("dynamic_detail_non_json") from exc
    (out / "dynamic-detail.json").write_bytes(raw)
    item = ((body.get("data") or {}).get("item") or {})
    oid = str(item.get("comment_id_str") or (item.get("basic") or {}).get("comment_id_str") or "")
    ctype = int(item.get("comment_type") or (item.get("basic") or {}).get("comment_type") or 11)
    if not oid.isdigit():
        raise ValueError("comment_oid_not_resolved")
    return int(oid), ctype, sha(raw)


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "dynamic-window-recheck-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    plain = urllib.request.build_opener()
    if args.oid is None and args.dynamic_id is None:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "oid_or_dynamic_id_required"}, ensure_ascii=False))
        return 2
    resolved_from_dynamic_id = False
    resolved_reply_type = None
    resolved_detail_sha256 = None
    if args.oid is None:
        try:
            args.oid, resolved_reply_type, resolved_detail_sha256 = resolve_dynamic(
                args.dynamic_id, plain, args.timeout, out)
        except Exception as exc:
            print(json.dumps({"schema": SCHEMA, "ok": False,
                              "error": "dynamic_resolution_failed:" + type(exc).__name__},
                             ensure_ascii=False))
            return 2
        resolved_from_dynamic_id = True
    nav_raw, nav = page(NAV, plain, args.timeout)
    (out / "nav.json").write_bytes(nav_raw)
    mixin = wbi.wbi_mixin_key(nav)
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "public_nav_mixin_unavailable"}))
        return 2
    bare = walk(plain, mixin, args.oid, args.reply_type, args.mode,
                args.ps, args.pages, args.pause, args.timeout, out, "plain")
    jar = http.cookiejar.CookieJar()
    visitor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    home_raw, _ = page(HOME, visitor, args.timeout)
    (out / "homepage.bin").write_bytes(home_raw)
    visitor_names = sorted(c.name for c in jar)
    visited = walk(visitor, mixin, args.oid, args.reply_type, args.mode,
                   args.ps, 1, 0, args.timeout, out, "visitor")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "target": {"dynamic_id": args.dynamic_id, "oid": args.oid,
                   "reply_type": args.reply_type, "mode": args.mode,
                   "resolved_from_dynamic_id": resolved_from_dynamic_id,
                   "resolved_reply_type": resolved_reply_type,
                   "resolved_detail_sha256": resolved_detail_sha256},
        "plain": bare, "visitor": visited,
        "visitor_cookie_names": visitor_names,
        "visitor_is_narrower": visited["unique_ids"] < bare["unique_ids"],
        "baseline_unique_ids_1_6_288": 1782,
        "baseline_hinted_all_count": 2125,
        "complete": False,
        "authentication": "plain_anonymous_and_site_issued_anonymous_visitor",
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "A hinted all_count is a server claim, not evidence of coverage.",
            "The visitor shape uses only site-issued anonymous identifiers held in memory.",
            "No full tree is claimed; both shapes are bounded public windows.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "plain": bare["unique_ids"],
                      "visitor": visited["unique_ids"], "plain_stop": bare["stop"],
                      "visitor_stop": visited["stop"], "complete": False},
                     ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--oid", type=int, help="request target oid; explicit value wins")
    parser.add_argument("--dynamic-id", type=int,
                        help="opus/dynamic id; resolved to oid when --oid is omitted")
    parser.add_argument("--reply-type", type=int, default=11)
    parser.add_argument("--mode", type=int, default=3)
    parser.add_argument("--ps", type=int, default=49)
    parser.add_argument("--pages", type=int, default=120)
    parser.add_argument("--pause", type=float, default=0.15)
    parser.add_argument("--timeout", type=int, default=20)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
