"""Read bounded public Bilibili video comments through the public web API."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


SCHEMA = "research-bilibili-comments-v1"
API_HEADERS = {
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://www.bilibili.com/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Safari/537.36"
    ),
}
WBI_MIXIN_KEY_TABLE = [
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
        return "".join((img + sub)[index] for index in WBI_MIXIN_KEY_TABLE)[:32]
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


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_video_id(value):
    text = value.strip()
    bv = re.fullmatch(r"(BV[0-9A-Za-z]{10})", text)
    av = re.fullmatch(r"av([0-9]+)", text, re.IGNORECASE)
    if bv:
        return {"kind": "bvid", "value": bv.group(1)}
    if av:
        return {"kind": "aid", "value": av.group(1)}
    parsed = urlsplit(text)
    if parsed.scheme and "bilibili.com" not in (parsed.hostname or ""):
        raise ValueError("bilibili_url_required")
    match = re.search(r"/video/(BV[0-9A-Za-z]{10})", parsed.path)
    if match:
        return {"kind": "bvid", "value": match.group(1)}
    match = re.search(r"/video/av([0-9]+)", parsed.path, re.IGNORECASE)
    if match:
        return {"kind": "aid", "value": match.group(1)}
    raise ValueError("canonical_bilibili_video_id_required")


def api_get(url, timeout, extra_headers=None):
    headers = dict(API_HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status = response.status
            content_type = response.headers.get("Content-Type")
    except HTTPError as exc:
        raw = exc.read()
        return {
            "http_status": exc.code,
            "content_type": exc.headers.get("Content-Type"),
            "json": None,
            "raw_text": raw.decode("utf-8", "replace")[:8000],
            "error": f"http_{exc.code}",
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "http_status": None,
            "content_type": None,
            "json": None,
            "raw_text": None,
            "error": f"{type(exc).__name__}: {exc}",
        }
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        parsed = None
    return {
        "http_status": status,
        "content_type": content_type,
        "json": parsed,
        "raw_text": None if parsed is not None else raw.decode("utf-8", "replace")[:8000],
        "error": None,
    }


def _call_api_get(url, timeout, extra_headers=None):
    """Preserve 2-arg call signature when tests monkeypatch api_get(url, timeout)."""
    if extra_headers:
        try:
            return api_get(url, timeout, extra_headers=extra_headers)
        except TypeError:
            return api_get(url, timeout)
    return api_get(url, timeout)


def _anonymous_spi_cookie(timeout):
    """Obtain an ephemeral anonymous buvid3/buvid4 pair in memory (never persisted)."""
    resp = _call_api_get("https://api.bilibili.com/x/frontend/finger/spi", timeout)
    data = (resp.get("json") or {}).get("data") or {}
    b3 = str(data.get("b_3") or "").strip()
    b4 = str(data.get("b_4") or "").strip()
    if b3 and b4:
        return f"buvid3={b3}; buvid4={b4}"
    if b3:
        return f"buvid3={b3}"
    return ""


def error_for(response):
    if response.get("error"):
        return {"code": "UPSTREAM_ERROR", "message": response["error"]}
    value = response.get("json")
    if not isinstance(value, dict):
        return {"code": "INVALID_UPSTREAM_RESPONSE", "message": "non-JSON response"}
    code = value.get("code")
    if code in (0, None):
        return None
    message = str(value.get("message") or value.get("msg") or "")
    low = message.casefold()
    if code == -101:
        category = "NEED_LOGIN"
    elif code in (-412, -352) or "412" in low or "352" in low or "风控" in message:
        category = "PLATFORM_BLOCKED"
    elif code == -404:
        category = "NOT_FOUND"
    else:
        category = "UPSTREAM_ERROR"
    return {"code": category, "upstream_code": code, "message": message}


def user_name(reply):
    member = reply.get("member") or {}
    return member.get("uname")


def user_id(reply):
    member = reply.get("member") or {}
    return str(member.get("mid")) if member.get("mid") is not None else None


def created_at(value):
    try:
        return datetime.datetime.fromtimestamp(
            int(value), datetime.timezone.utc
        ).isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def normalize_reply(reply):
    content = reply.get("content") or {}
    sub_replies = reply.get("replies") or []
    return {
        "rpid": str(reply.get("rpid_str") or reply.get("rpid") or "") or None,
        "root": str(reply.get("root_str") or reply.get("root") or "") or None,
        "parent": str(reply.get("parent_str") or reply.get("parent") or "") or None,
        "floor": reply.get("floor"),
        "author": user_name(reply),
        "author_id": user_id(reply),
        "text": content.get("message"),
        "like_count": reply.get("like"),
        "reply_count": reply.get("rcount"),
        "created_at": created_at(reply.get("ctime")),
        "sub_replies": [normalize_reply(item) for item in sub_replies[:20]],
    }


def item_url(tid, aid, reply):
    rpid = reply.get("rpid_str") or reply.get("rpid")
    return (
        f"https://www.bilibili.com/video/{tid}/#reply{rpid}"
        if tid and rpid is not None else None
    )


def root_container_rows(data):
    """Merge public root containers; pinned roots are not in replies pagination."""
    rows = []
    for key in ("replies", "top_replies", "top", "hots"):
        value = (data or {}).get(key) or []
        rows.extend(value if isinstance(value, list) else [value])
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--sort", choices=("hot", "new"), default="hot")
    parser.add_argument("--expand-replies", action="store_true",
                        help="Fetch bounded child replies through the unsigned public reply endpoint")
    parser.add_argument("--reply-limit", type=int, default=10)
    parser.add_argument("--max-reply-roots", type=int, default=10)
    parser.add_argument("--deep-children", action="store_true",
                        help="Paginate every public child-reply page within the configured budget")
    parser.add_argument("--max-child-pages", type=int, default=5,
                        help="Maximum child pages fetched per root when --deep-children is set")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)

    if not 1 <= args.pages <= 200:
        parser.error("--pages must be between 1 and 200")
    if not 1 <= args.limit <= 49:
        parser.error("--limit must be between 1 and 49")
    if not 5 <= args.timeout <= 120:
        parser.error("--timeout must be between 5 and 120")
    if not 1 <= args.reply_limit <= 49 or not 1 <= args.max_reply_roots <= 20:
        parser.error("reply_limit must be 1-49 and max_reply_roots 1-20")
    if not 1 <= args.max_child_pages <= 20:
        parser.error("max_child_pages must be between 1 and 20")
    output = Path(args.output_dir).resolve()
    marker = output / "bilibili-comments-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)

    try:
        video = parse_video_id(args.input)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2

    if video["kind"] == "bvid":
        view_url = (
            "https://api.bilibili.com/x/web-interface/view?"
            + urlencode({"bvid": video["value"]})
        )
    else:
        view_url = (
            "https://api.bilibili.com/x/web-interface/view?"
            + urlencode({"aid": video["value"]})
        )
    view = api_get(view_url, args.timeout)
    view_error = error_for(view)
    if view_error:
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "error": view_error,
            "automatic_retries": False,
        }
        marker.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result, ensure_ascii=True))
        return 2
    data = view["json"]["data"]
    aid = str(data["aid"])
    bvid = data.get("bvid") or (video["value"] if video["kind"] == "bvid" else None)
    title = data.get("title")
    description = data.get("desc") or ""
    owner = (data.get("owner") or {}).get("name")
    stat = data.get("stat") or {}
    pages = []
    replies = []
    seen_rpids = set()
    terminal_error = None
    route_used = "x/v2/reply/main"
    mode = 3 if args.sort == "hot" else 2
    for page in range(1, args.pages + 1):
        query = urlencode({
            "type": 1,
            "oid": aid,
            "pn": page,
            "ps": args.limit,
            # mode 3 = hot, 2 = time; the legacy `sort` flag is not honoured here
            "mode": mode,
            "plat": 1,
            "web_location": 1315875,
        })
        response = _call_api_get(
            "https://api.bilibili.com/x/v2/reply/main?" + query,
            args.timeout,
        )
        error = error_for(response)
        pages.append({
            "page": page,
            "route": "x/v2/reply/main",
            "http_status": response.get("http_status"),
            "content_type": response.get("content_type"),
            "error": error,
        })
        if error:
            terminal_error = error
            break
        payload = response["json"].get("data") or {}
        batch = root_container_rows(payload)
        for reply in batch:
            normalized = normalize_reply(reply)
            rpid = normalized.get("rpid")
            if rpid and rpid in seen_rpids:
                continue
            if rpid:
                seen_rpids.add(rpid)
            normalized["url"] = item_url(bvid or aid, aid, reply)
            replies.append(normalized)
        page_info = payload.get("page") or {}
        if page_info.get("is_end") or not batch:
            break

    # Anonymous WBI fallback: when unsigned x/v2/reply/main hits -352/-412 risk control,
    # sign public x/v2/reply/wbi/main using keys from /x/web-interface/nav (no login/user cookie).
    if not replies and terminal_error and terminal_error.get("code") == "PLATFORM_BLOCKED":
        nav = _call_api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
        mixin = wbi_mixin_key(nav.get("json"))
        if mixin:
            route_used = "x/v2/reply/wbi/main"
            wbi_error = None
            offset = None
            for wpage in range(1, args.pages + 1):
                wparams = {
                    "type": 1,
                    "oid": str(aid),
                    "mode": mode,
                    "ps": args.limit,
                    "web_location": 1315875,
                }
                if offset:
                    wparams["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
                wresp = _call_api_get(
                    "https://api.bilibili.com/x/v2/reply/wbi/main?" + urlencode(wbi_sign(wparams, mixin)),
                    args.timeout,
                )
                werr = error_for(wresp)
                pages.append({
                    "page": wpage,
                    "route": "x/v2/reply/wbi/main",
                    "http_status": wresp.get("http_status"),
                    "content_type": wresp.get("content_type"),
                    "error": werr,
                })
                if werr:
                    wbi_error = werr
                    break
                wpayload = (wresp.get("json") or {}).get("data") or {}
                wbatch = root_container_rows(wpayload)
                for reply in wbatch:
                    normalized = normalize_reply(reply)
                    rpid = normalized.get("rpid")
                    if rpid and rpid in seen_rpids:
                        continue
                    if rpid:
                        seen_rpids.add(rpid)
                    normalized["url"] = item_url(bvid or aid, aid, reply)
                    replies.append(normalized)
                cursor = wpayload.get("cursor") or {}
                if cursor.get("is_end") or not wbatch:
                    break
                next_offset = ((cursor.get("pagination_reply") or {}).get("next_offset")) or None
                if not next_offset:
                    break
                offset = next_offset
                time.sleep(0.25)
            if replies:
                terminal_error = None
            elif wbi_error:
                terminal_error = wbi_error

    expanded = 0
    child_requests = []
    spi_cookie = None
    if args.expand_replies:
        for item in replies:
            if expanded >= args.max_reply_roots:
                break
            root = item.get("rpid")
            count = item.get("reply_count") or 0
            if not root or int(count) <= 0:
                continue
            child_pages = args.max_child_pages if args.deep_children else 1
            collected_children = []
            for child_page in range(1, child_pages + 1):
                child_url = (
                    "https://api.bilibili.com/x/v2/reply/reply?"
                    + urlencode({
                        "oid": aid,
                        "type": 1,
                        "root": root,
                        "pn": child_page,
                        "ps": min(args.reply_limit, 49),
                    })
                )
                extra_hdr = {"Cookie": spi_cookie} if spi_cookie else None
                child = _call_api_get(child_url, args.timeout, extra_headers=extra_hdr)
                child_err = error_for(child)
                if child_err and child_err.get("code") == "PLATFORM_BLOCKED" and spi_cookie is None:
                    spi_cookie = _anonymous_spi_cookie(args.timeout) or ""
                    if spi_cookie:
                        child = _call_api_get(child_url, args.timeout, extra_headers={"Cookie": spi_cookie})
                        child_err = error_for(child)
                child_requests.append({
                    "root": root,
                    "page": child_page,
                    "http_status": child.get("http_status"),
                    "error": child_err,
                })
                if child_err or not isinstance(child.get("json"), dict):
                    break
                payload = child["json"].get("data") or {}
                rows = payload.get("replies") or []
                collected_children.extend(normalize_reply(row) for row in rows)
                page_meta = payload.get("page") or {}
                if not rows or page_meta.get("is_end"):
                    break
                expected = page_meta.get("count")
                if expected and len(collected_children) >= int(expected):
                    break
                time.sleep(0.25)
            item["expanded_replies"] = collected_children
            expanded += 1

    raw_path = output / "bilibili-comments-raw.json"
    raw_path.write_text(
        json.dumps({"view": view, "pages": pages,
                    "child_requests": child_requests},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    status = "ok" if replies and terminal_error is None else "failed"
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "input": args.input,
        "bvid": bvid,
        "aid": aid,
        "title": title,
        "description": description,
        "owner": owner,
        "stat": stat,
        "route": route_used,
        "comment_total_hint": stat.get("reply"),
        "sort": args.sort,
        "pages_requested": args.pages,
        "items": replies,
        "expanded_reply_roots": expanded,
        "expanded_route": (
            "x/v2/reply/reply" if args.expand_replies else None
        ),
        "reply_depth_summary": {
            "roots_with_public_children": expanded,
            "child_rows_returned": sum(len(item.get("expanded_replies") or [])
                                       for item in replies),
            "deep_child_pagination": bool(args.deep_children),
            "note": "Anonymous API exposes a bounded public window; totals remain platform hints.",
        },
        "error": terminal_error,
        "stop_reason": terminal_error.get("code") if isinstance(terminal_error, dict) else None,
        "automatic_retries": False,
        "tool": {
            "name": "bilibili-public-comments-api",
            "read_only": True,
        },
        "files": [{
            "relative_path": raw_path.name,
            "bytes": raw_path.stat().st_size,
            "sha256": file_sha256(raw_path),
        }],
        "limitations": [
            "Only bounded public comment pages are retained.",
            "Nested replies are a sample and may not represent the complete subtree.",
            "Expanded replies use the public child endpoint and are bounded by reply_limit and max_reply_roots.",
            "HTTP 412, -352 risk control, login requirements and rate limits are preserved explicitly.",
        ],
    }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if status == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
