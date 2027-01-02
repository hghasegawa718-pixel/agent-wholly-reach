"""Anonymous Bilibili video search through the WBI-signed public web API.

The unsigned search endpoint returns HTTP 412. Keys published by the site's
own /x/web-interface/nav response are used to sign public search requests in
memory. No login, user cookie, browser profile or token is read; results are
bounded and a public count hint is not proof of complete coverage.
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

import argparse, datetime, hashlib, html, json, re, sys, time
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from research_bilibili_comments import api_get, error_for, file_sha256, utc_now  # noqa: E402
from research_bilibili_wbi_comments import wbi_mixin_key, wbi_sign  # noqa: E402

SCHEMA = "research-bilibili-wbi-search-v1"
ENDPOINT = "https://api.bilibili.com/x/web-interface/wbi/search/type"
ENDPOINT_ALL = "https://api.bilibili.com/x/web-interface/wbi/search/all/v2"
NAV = "https://api.bilibili.com/x/web-interface/nav"
TAG = re.compile(r"<[^>]+>")
ORDERS = ("pubdate", "click", "dm", "stow", "default")


def plain(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return html.unescape(TAG.sub("", value)).strip()


def normalize(row: dict, order: str, page: int) -> dict:
    return {
        "bvid": row.get("bvid"),
        "aid": row.get("aid"),
        "title": plain(row.get("title")),
        "author": row.get("author"),
        "mid": row.get("mid"),
        "published_at": row.get("pubdate"),
        "duration": row.get("duration"),
        "play": row.get("play"),
        "danmaku": row.get("danmaku"),
        "likes": row.get("like"),
        "favorites": row.get("favorites"),
        "description": plain(row.get("description") or row.get("desc")),
        "url": "https://www.bilibili.com/video/" + str(row.get("bvid") or "") if row.get("bvid") else None,
        "order": order,
        "page": page,
    }


def _headers(query, cookie):
    """Search-page headers + anonymous buvid cookies. Nothing persisted."""
    referer = "https://search.bilibili.com/all?keyword=" + urlencode({"keyword": query})[8:]
    headers = {
        "Referer": referer,
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Safari/537.36"),
    }
    if cookie:
        headers["Cookie"] = cookie
    return headers


def _safe_get(url, timeout, extra_headers=None):
    """Keep the module-local api_get patch point used by offline tests."""
    if extra_headers is None:
        return api_get(url, timeout)
    try:
        return api_get(url, timeout, extra_headers=extra_headers)
    except TypeError:
        return api_get(url, timeout)


def _anonymous_cookie(timeout):
    try:
        resp = _safe_get("https://api.bilibili.com/x/frontend/finger/spi", timeout)
    except Exception:
        return ""
    data = (resp.get("json") or {}).get("data") or {}
    b3 = str(data.get("b_3") or "").strip()
    b4 = str(data.get("b_4") or "").strip()
    if b3 and b4:
        return f"buvid3={b3}; buvid4={b4}"
    if b3:
        return f"buvid3={b3}"
    return ""


def _search_get(url, timeout, query, cookie):
    return _safe_get(url, timeout, extra_headers=_headers(query, cookie))


def _rows_from_all(data):
    """/all/v2 returns mixed types; keep only video entries."""
    rows = []
    for entry in data.get("result") or []:
        if not isinstance(entry, dict) or entry.get("result_type") != "video":
            continue
        rows.extend(x for x in entry.get("data") or [] if isinstance(x, dict))
    return rows


def mobile_ssr_search(query, limit, timeout):
    """Read public m.bilibili.com/search SSR __INITIAL_STATE__ (no login/signature)."""
    import requests as _rq
    url = "https://m.bilibili.com/search?" + urlencode({"keyword": query})
    meta = {"url": url, "http_status": None, "bytes": 0,
            "route": "mobile_bilibili_ssr", "rows": 0}
    try:
        resp = _rq.get(url, timeout=min(max(int(timeout), 8), 40), headers={
            "User-Agent": ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/146.0 Mobile Safari/537.36"),
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })
    except Exception as exc:  # requests.RequestException, OSError: last fallback must still write a receipt
        meta["error"] = f"transport:{type(exc).__name__}"
        meta["error_type"] = type(exc).__name__
        return [], meta
    body = getattr(resp, "content", None)
    if body is None:
        body = (getattr(resp, "text", "") or "").encode("utf-8")
    meta["http_status"] = resp.status_code
    meta["bytes"] = len(body)
    if resp.status_code != 200:
        return [], meta
    page = resp.text or ""
    marker = re.search(r"__INITIAL_STATE__\s*=\s*", page)
    if not marker:
        meta["error"] = "initial_state_missing"
        return [], meta
    start = page.find("{", marker.end())
    if start < 0:
        meta["error"] = "initial_state_missing"
        return [], meta
    try:
        # raw_decode follows JSON syntax instead of regex: a literal "};" inside a
        # title/description string must not terminate the state object early.
        data, _end = json.JSONDecoder().raw_decode(page, start)
    except (ValueError, RecursionError):
        meta["error"] = "initial_state_invalid_json"
        return [], meta
    if not isinstance(data, dict):
        meta["error"] = "initial_state_invalid_json"
        return [], meta
    raw = (((data.get("search") or {}).get("searchAllResult") or {}).get("totalrank") or {}).get("result") or []
    rows = []
    for row in raw:
        if not isinstance(row, dict): continue
        owner = row.get("owner") or {}; stat = row.get("stat") or {}
        node = normalize({
            "bvid": row.get("bvid"), "aid": row.get("aid"), "title": row.get("title"),
            "author": owner.get("name"), "mid": owner.get("mid"), "pubdate": row.get("pubdate") or row.get("senddate"),
            "duration": row.get("duration"), "play": stat.get("view"), "danmaku": stat.get("danmaku"),
            "like": stat.get("like"), "favorites": stat.get("favorite"),
            "description": row.get("desc") or row.get("description"),
        }, "mobile_ssr", 1)
        if node.get("bvid") or node.get("aid"): rows.append(node)
        if len(rows) >= max(1, int(limit)): break
    meta["rows"] = len(rows)
    return rows, meta


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-wbi-search-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav_resp = _safe_get(NAV, args.timeout)
    mixin = wbi_mixin_key(nav_resp.get("json") or {})
    if not mixin:
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
            "error": "wbi_key_unavailable", "complete": False}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "wbi_key_unavailable"}))
        return 2
    cookie = _anonymous_cookie(args.timeout)
    by_id: dict[str, dict] = {}
    pages_log = []
    hints = []
    terminal_stop = None
    saw_voucher = False
    for order in args.orders:
        for page in range(1, args.pages + 1):
            params = {"search_type": "video", "keyword": args.query, "page": page,
                      "page_size": args.page_size, "order": order}
            signed = wbi_sign(params, mixin)
            url = ENDPOINT + "?" + urlencode(signed)
            response = _search_get(url, args.timeout, args.query, cookie)
            failure = error_for(response)
            payload = response.get("json") or {}
            data = payload.get("data") or {}
            rows = data.get("result") or []
            primary_payload, primary_data = payload, data
            primary_challenged = bool(data.get("v_voucher"))
            primary_error = failure
            if primary_error is None and primary_challenged:
                primary_error = {"code": "ANTI_BOT_VOUCHER",
                                 "message": "primary endpoint returned v_voucher instead of results"}
            entry_fallback = False
            fallback_error = None
            if not rows and ((failure and failure.get("code") in ("PLATFORM_BLOCKED", "ANTI_BOT_VOUCHER")) or primary_challenged):
                alt_params = {"keyword": args.query, "page": page,
                              "page_size": args.page_size, "order": order}
                alt_url = ENDPOINT_ALL + "?" + urlencode(wbi_sign(alt_params, mixin))
                alt = _search_get(alt_url, args.timeout, args.query, cookie)
                fallback_error = error_for(alt)
                if fallback_error is None:
                    response, failure, payload = alt, None, alt.get("json") or {}
                    data = payload.get("data") or {}
                    rows = _rows_from_all(data)
                    entry_fallback = True
            raw = json.dumps(response.get("json") or {}, ensure_ascii=False).encode("utf-8")
            raw_path = out / f"bili-search-{order}-page-{page}.json"
            raw_path.write_bytes(raw)
            entry = {"order": order, "page": page, "http_status": response.get("http_status"),
                     "bytes": len(raw), "sha256": file_sha256(raw_path), "error": failure,
                     "fallback_all_v2": entry_fallback,
                     "primary_error": primary_error,
                     "primary_api_code": primary_payload.get("code"),
                     "primary_v_voucher": primary_challenged,
                     "fallback_error": fallback_error}
            if entry_fallback:
                primary_raw = json.dumps(primary_payload, ensure_ascii=False).encode("utf-8")
                primary_path = out / f"bili-search-{order}-page-{page}-primary.json"
                primary_path.write_bytes(primary_raw)
                entry["primary_sha256"] = file_sha256(primary_path)
                entry["primary_bytes"] = len(primary_raw)
            hint = data.get("numResults")
            if isinstance(hint, int):
                hints.append(hint)
            final_challenged = bool(data.get("v_voucher"))
            challenged = bool(primary_challenged or final_challenged or
                              (isinstance(primary_error, dict) and primary_error.get("code") == "ANTI_BOT_VOUCHER"))
            if challenged:
                saw_voucher = True
            entry.update({"api_code": payload.get("code"), "rows": len(rows),
                          "num_pages": data.get("numPages"), "num_results": hint,
                          "anti_bot_challenge": challenged,
                          "challenge_type": "site_voucher" if challenged else None})
            pages_log.append(entry)
            if final_challenged:
                challenge = {"code": "ANTI_BOT_VOUCHER",
                             "message": "The site returned a voucher challenge instead of results; stop this run."}
                if failure is None:
                    failure = challenge
                elif isinstance(failure, dict):
                    failure = {**failure, "anti_bot_challenge": challenge}
                entry["error"] = failure
            if failure or payload.get("code") != 0 or not rows:
                if failure:
                    code = str(failure.get("code") or "UPSTREAM_ERROR")
                    terminal_stop = "anti_bot_voucher" if code == "ANTI_BOT_VOUCHER" else code
                break
            for row in rows:
                if not isinstance(row, dict):
                    continue
                node = normalize(row, order, page)
                identifier = str(node.get("bvid") or node.get("aid") or "")
                if not identifier:
                    continue
                current = by_id.get(identifier)
                if current is None:
                    node["sources"] = [f"{order}:{page}"]
                    by_id[identifier] = node
                elif f"{order}:{page}" not in current["sources"]:
                    current["sources"].append(f"{order}:{page}")
            if data.get("numPages") and page >= int(data["numPages"]):
                break
            time.sleep(0.25)
    # Last stable fallback: the public mobile search page ships SSR __INITIAL_STATE__.
    ssr_meta = None
    had_wbi_rows = bool(by_id)
    if not by_id:
        ssr_rows, ssr_meta = mobile_ssr_search(args.query, args.page_size, args.timeout)
        for node in ssr_rows:
            key = str(node.get("bvid") or node.get("aid") or "")
            if key:
                node["sources"] = ["mobile_ssr:1"]
                by_id[key] = node
        pages_log.append(ssr_meta)
    # Preserve Bilibili's own relevance/order ranking rather than sorting alphabetically by bvid.
    nodes = list(by_id.values())
    recovered_by_ssr = (not had_wbi_rows) and bool(ssr_meta and ssr_meta.get("rows"))
    effective_terminal = None if recovered_by_ssr else terminal_stop
    if nodes:
        status = "partial" if effective_terminal else "ok"
    else:
        status = "failed"
    ssr_transport = bool(ssr_meta and str(ssr_meta.get("error") or "").startswith("transport:"))
    if not nodes and ssr_transport:
        stop_reason = "mobile_ssr_upstream_error"
    elif effective_terminal:
        stop_reason = effective_terminal
    elif nodes:
        stop_reason = None
    elif saw_voucher:
        stop_reason = "anti_bot_voucher"
    else:
        stop_reason = "no_results"
    receipt_error = None
    if status == "failed":
        receipt_error = {"code": stop_reason}
        if ssr_meta and ssr_meta.get("error_type"):
            receipt_error.update(type=ssr_meta.get("error_type"), message=ssr_meta.get("error"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": status,
        "error": receipt_error,
        "query": args.query, "route": ENDPOINT, "orders": list(args.orders),
        "pages": pages_log, "videos": nodes, "videos_returned": len(nodes),
        "num_results_hint": max(hints) if hints else None,
        "stop_reason": stop_reason,
        "via": "mobile_bilibili_ssr" if ssr_meta and ssr_meta.get("rows") else "wbi_api",
        "authentication": "anonymous_bilibili_nav_keys", "cookie_values_persisted": False,
        "complete": False,
        "limitations": [
            "The signed public endpoint is a bounded search window; the count hint is not proof of complete coverage.",
            "Several public orders are merged by video id and keep per-node source pages.",
            "No user cookie, login state, browser profile or paid key is read.",
            "Deleted, protected and region-restricted videos remain outside this window.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "query": args.query,
        "videos_returned": len(nodes), "num_results_hint": result["num_results_hint"],
        "pages": len(pages_log), "stop_reason": stop_reason, "complete": False}))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--pages", type=int, default=25)
    p.add_argument("--page-size", type=int, default=20)
    p.add_argument("--orders", nargs="+", choices=ORDERS, default=["pubdate"])
    p.add_argument("--timeout", type=int, default=30)
    args = p.parse_args(argv)
    if not 1 <= args.pages <= 100 or not 1 <= args.page_size <= 50 or not 5 <= args.timeout <= 120:
        raise SystemExit("invalid_budget")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
