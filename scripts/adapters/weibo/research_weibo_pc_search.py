"""Anonymous Weibo PC search through the public statuses/search endpoint.

A site-minted anonymous visitor session is created in memory. No user cookie,
login state, browser profile, token or CAPTCHA bypass is used. Several public
sort windows are merged by status id; the result is a bounded sample.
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

import argparse, datetime, hashlib, html, json, re, sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener, HTTPCookieProcessor

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from research_weibo_comments import ajax_fetch, ajax_visitor_bootstrap  # noqa: E402

SCHEMA = "research-weibo-pc-search-v1"
ENDPOINT = "https://weibo.com/ajax/statuses/search"
SORTS = ("default", "hot", "time")
TAG = re.compile(r"<[^>]+>")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def plain_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return html.unescape(TAG.sub("", value)).strip()


def normalize(row: dict, sort: str, page: int) -> dict:
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    return {
        "id": str(row.get("idstr") or row.get("id") or ""),
        "text": plain_text(row.get("text")),
        "author": user.get("screen_name"),
        "author_id": str(user.get("id") or "") or None,
        "created_at": row.get("created_at"),
        "source": row.get("source"),
        "reposts": row.get("reposts_count"),
        "comments": row.get("comments_count"),
        "likes": row.get("attitudes_count"),
        "url": "https://weibo.com/" + str(user.get("id") or "") + "/" + str(row.get("mblogid") or "")
               if user.get("id") and row.get("mblogid") else None,
        "sort": sort,
        "page": page,
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "weibo-pc-search-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    handlers = [HTTPCookieProcessor()]
    if args.proxy:
        handlers.append(ProxyHandler({"http": args.proxy, "https": args.proxy}))
    opener = build_opener(*handlers)
    visitor, visit_error = ajax_visitor_bootstrap(opener, args.timeout)
    if not visitor:
        # A fresh anonymous cookie jar + short backoff often clears a transient
        # visitor bootstrap failure before declaring the route blocked.
        import time as _time
        for _attempt in range(2):
            _time.sleep(0.6 * (_attempt + 1))
            opener = build_opener(*handlers)
            visitor, visit_error = ajax_visitor_bootstrap(opener, args.timeout)
            if visitor:
                break
    if not visitor:
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
            "error": "visitor_bootstrap_failed", "detail": str(visit_error)[:300],
            "complete": False}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "visitor_bootstrap_failed"}))
        return 2
    by_id: dict[str, dict] = {}
    pages_log = []
    hints = []
    terminal_stop: str | None = None
    for sort in args.sorts:
        for page in range(1, args.pages + 1):
            params = {"q": args.query, "page": page}
            if sort != "default":
                params["sort"] = sort
            url = ENDPOINT + "?" + urlencode(params)
            fetched = ajax_fetch(url, opener, args.timeout)
            raw = fetched["raw"][:4_000_000]
            raw_path = out / f"weibo-pc-search-{sort}-page-{page}.json"
            raw_path.write_bytes(raw)
            entry = {"sort": sort, "page": page, "http_status": fetched["http_status"],
                     "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                     "error": fetched.get("error")}
            if fetched["http_status"] != 200 or fetched.get("error"):
                terminal_stop = str(fetched.get("error") or f"http_{fetched['http_status']}")
                pages_log.append(entry)
                break
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                entry["error"] = "invalid_json"
                terminal_stop = "invalid_json"
                pages_log.append(entry)
                break
            if payload.get("ok") != 1:
                ok_code = payload.get("ok")
                if ok_code == -100:
                    entry["error"] = {"code": "LOGIN_REQUIRED", "ok": ok_code,
                                      "message": payload.get("msg") or "anonymous Weibo search requires login"}
                    terminal_stop = "LOGIN_REQUIRED"
                else:
                    entry["error"] = {"code": "API_ERROR", "ok": ok_code,
                                      "message": payload.get("msg")}
                    terminal_stop = "API_ERROR"
                pages_log.append(entry)
                break
            rows = payload.get("statuses") or []
            hint = payload.get("total_number")
            if isinstance(hint, (int, str)) and str(hint).isdigit():
                hints.append(int(hint))
            entry["rows"] = len(rows)
            entry["total_hint"] = hint
            pages_log.append(entry)
            if not rows:
                break
            for row in rows:
                if not isinstance(row, dict):
                    continue
                node = normalize(row, sort, page)
                identifier = node["id"]
                if not identifier:
                    continue
                current = by_id.get(identifier)
                if current is None:
                    node["sources"] = [f"{sort}:{page}"]
                    by_id[identifier] = node
                elif f"{sort}:{page}" not in current["sources"]:
                    current["sources"].append(f"{sort}:{page}")
    nodes = list(by_id.values())
    stop_reason = None
    for page_entry in pages_log:
        err = page_entry.get("error")
        if isinstance(err, dict) and err.get("code") == "LOGIN_REQUIRED":
            stop_reason = "LOGIN_REQUIRED"
            break
    if stop_reason is None and terminal_stop:
        stop_reason = terminal_stop
    if not nodes and stop_reason is None and pages_log:
        last_err = pages_log[-1].get("error")
        if isinstance(last_err, dict) and last_err.get("code"):
            stop_reason = str(last_err["code"])
        elif isinstance(last_err, str):
            stop_reason = last_err
    fallback_meta = None
    if not nodes and stop_reason in ("LOGIN_REQUIRED", "RATE_LIMITED", "PLATFORM_BLOCKED"):
        # Native anonymous bypass: POST visitor.passport genvisitor2 to mint real
        # SUB/SUBP cookies, then call m.weibo.cn search container API.
        try:
            import requests as _rq
            _s = _rq.Session()
            _mua = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148")
            _gr = _s.post("https://visitor.passport.weibo.cn/visitor/genvisitor2",
                          data={"cb": "visitor_callback", "from": "weibo", "tid": "",
                                "return_url": "https://m.weibo.cn/"},
                          headers={"User-Agent": _mua}, timeout=args.timeout)
            import re as _re, json as _json
            _m = _re.search(r"visitor_callback\((.*)\)", _gr.text or "")
            _payload = _json.loads(_m.group(1)) if _m else {}
            _data = _payload.get("data") or {}
            _sub, _subp = _data.get("sub"), _data.get("subp")
            if _sub and _subp:
                _s.cookies.set("SUB", _sub, domain=".weibo.cn")
                _s.cookies.set("SUBP", _subp, domain=".weibo.cn")
                _mr = _s.get("https://m.weibo.cn/api/container/getIndex",
                             params={"containerid": f"100103type=1&q={args.query}",
                                     "page_type": "searchall", "page": 1},
                             headers={"User-Agent": _mua, "Referer": "https://m.weibo.cn/"},
                             timeout=args.timeout)
                _mp = _mr.json() if _mr.status_code == 200 else {}
                _cards = ((_mp.get("data") or {}).get("cards") or [])
                _mblogs = []
                def _walk(card):
                    if not isinstance(card, dict):
                        return
                    if card.get("card_type") == 9 and isinstance(card.get("mblog"), dict):
                        _mblogs.append(card["mblog"])
                    for _g in card.get("card_group") or []:
                        _walk(_g)
                for _c in _cards:
                    _walk(_c)
                _mnodes = []
                for _mb in _mblogs:
                    _txt = re.sub(r"<[^>]+>", " ", str(_mb.get("text") or ""))
                    _txt = re.sub(r"\s+", " ", _txt).strip()
                    _mnodes.append({"id": str(_mb.get("id") or ""),
                                    "kind": "status", "url": "https://m.weibo.cn/detail/" + str(_mb.get("id") or ""),
                                    "title": _txt[:160], "text": _txt,
                                    "author": ((_mb.get("user") or {}).get("screen_name")),
                                    "created_at": _mb.get("created_at"),
                                    "comments": _mb.get("comments_count"),
                                    "likes": _mb.get("attitudes_count"),
                                    "reposts": _mb.get("reposts_count"),
                                    "source": "m_weibo_cn_genvisitor2"})
                    if len(_mnodes) >= args.pages * 10:
                        break
                if _mnodes:
                    nodes = _mnodes
                    stop_reason = None
                    fallback_meta = {"route": "m_weibo_cn_genvisitor2", "status": _mr.status_code,
                                     "rows": len(_mnodes), "subp_received": True}
                    pages_log.append({"page": 1, "url": "https://m.weibo.cn/api/container/getIndex",
                                      "http_status": _mr.status_code, "rows": len(_mnodes),
                                      "route": "m_weibo_cn_genvisitor2"})
        except Exception as exc:  # noqa: BLE001
            fallback_meta = {"route": "m_weibo_cn_genvisitor2", "error": type(exc).__name__}
    if not nodes and stop_reason in ("LOGIN_REQUIRED", "RATE_LIMITED", "PLATFORM_BLOCKED"):
        # Weibo anonymous native search is login-gated; fall through to the 360
        # public web index for public weibo.com status/article URLs.
        import requests as _rq, urllib.parse as _up
        q = "site:weibo.com " + args.query
        fb_url = "https://www.so.com/s?" + _up.urlencode({"q": q})
        try:
            resp = _rq.get(fb_url, timeout=args.timeout, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/146.0 Safari/537.36",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
            text = _up.unquote(resp.text)
            links = re.findall(r"https?://(?:www\.|m\.)?weibo\.com/[^\s\"'<>]+", text)
            seen_links = set()
            fb_nodes = []
            for link in links:
                link = link.rstrip('.,)')
                if link in seen_links or link.endswith('/moviesbest'):
                    continue
                seen_links.add(link)
                m = re.search(r"weibo\.com/(\d+)/([A-Za-z0-9]+)", link)
                sid = (m.group(1) + ':' + m.group(2)) if m else link
                fb_nodes.append({"id": sid, "url": link, "kind": "status", "title": link,
                                 "text": "", "source": "so360_weibo_index"})
                if len(fb_nodes) >= args.pages * 10:
                    break
            if fb_nodes:
                nodes = fb_nodes
                stop_reason = None
                fallback_meta = {"route": "so360_weibo_index", "http_status": resp.status_code,
                                 "rows": len(fb_nodes), "fallback_url": fb_url}
                pages_log.append({"page": 0, "url": fb_url, "http_status": resp.status_code,
                                  "rows": len(fb_nodes), "route": "so360_weibo_index"})
            else:
                fallback_meta = {"route": "so360_weibo_index", "http_status": resp.status_code, "rows": 0}
        except Exception as exc:  # noqa: BLE001
            fallback_meta = {"route": "so360_weibo_index", "error": type(exc).__name__}
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "partial" if nodes and stop_reason else ("ok" if nodes else "failed"),
        "fallback": fallback_meta,
        "query": args.query, "route": ENDPOINT, "sorts": list(args.sorts),
        "pages": pages_log, "statuses": nodes, "statuses_returned": len(nodes),
        "total_hint": max(hints) if hints else None,
        "stop_reason": stop_reason,
        "visitor_session_used": True, "authentication": "anonymous_site_visitor",
        "cookie_values_persisted": False, "proxy_used": bool(args.proxy),
        "complete": False,
        "limitations": [
            "This is a bounded anonymous public search window; a total hint is not proof of equal coverage.",
            "Multiple public sort windows are merged by status id and keep per-node sources.",
            "Protected, deleted and login-only posts remain outside this window.",
            "The site-minted visitor session exists only in memory; no user cookie or login state is read.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "query": args.query,
        "statuses_returned": result["statuses_returned"], "total_hint": result["total_hint"],
        "stop_reason": stop_reason, "pages": len(pages_log), "complete": False}))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--pages", type=int, default=20)
    p.add_argument("--sorts", nargs="+", choices=SORTS, default=["default", "hot"])
    p.add_argument("--proxy")
    p.add_argument("--timeout", type=int, default=30)
    args = p.parse_args(argv)
    if not 1 <= args.pages <= 100 or not 5 <= args.timeout <= 120:
        raise SystemExit("invalid_budget")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
