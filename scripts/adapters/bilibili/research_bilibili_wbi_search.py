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


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-wbi-search-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav_resp = api_get(NAV, args.timeout)
    mixin = wbi_mixin_key(nav_resp.get("json") or {})
    if not mixin:
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
            "error": "wbi_key_unavailable", "complete": False}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "wbi_key_unavailable"}))
        return 2
    by_id: dict[str, dict] = {}
    pages_log = []
    hints = []
    for order in args.orders:
        for page in range(1, args.pages + 1):
            params = {"search_type": "video", "keyword": args.query, "page": page,
                      "page_size": args.page_size, "order": order}
            signed = wbi_sign(params, mixin)
            url = ENDPOINT + "?" + urlencode(signed)
            response = api_get(url, args.timeout)
            failure = error_for(response)
            raw = json.dumps(response.get("json") or {}, ensure_ascii=False).encode("utf-8")
            raw_path = out / f"bili-search-{order}-page-{page}.json"
            raw_path.write_bytes(raw)
            entry = {"order": order, "page": page, "http_status": response.get("http_status"),
                     "bytes": len(raw), "sha256": file_sha256(raw_path), "error": failure}
            payload = response.get("json") or {}
            data = payload.get("data") or {}
            rows = data.get("result") or []
            hint = data.get("numResults")
            if isinstance(hint, int):
                hints.append(hint)
            challenged = bool(data.get("v_voucher"))
            entry.update({"api_code": payload.get("code"), "rows": len(rows),
                          "num_pages": data.get("numPages"), "num_results": hint,
                          "anti_bot_challenge": challenged,
                          "challenge_type": "site_voucher" if challenged else None})
            pages_log.append(entry)
            if challenged:
                challenge = {"code": "ANTI_BOT_VOUCHER",
                             "message": "The site returned a voucher challenge instead of results; stop this run."}
                if failure is None:
                    failure = challenge
                elif isinstance(failure, dict):
                    failure = {**failure, "anti_bot_challenge": challenge}
                entry["error"] = failure
            if failure or payload.get("code") != 0 or not rows:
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
    # Preserve Bilibili's own relevance/order ranking rather than sorting alphabetically by bvid.
    nodes = list(by_id.values())
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if nodes else "failed",
        "query": args.query, "route": ENDPOINT, "orders": list(args.orders),
        "pages": pages_log, "videos": nodes, "videos_returned": len(nodes),
        "num_results_hint": max(hints) if hints else None,
        "stop_reason": "anti_bot_voucher" if any(x.get("anti_bot_challenge") for x in pages_log)
                       else ("cursor_window_end" if pages_log else "not_started"),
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
        "pages": len(pages_log), "complete": False}))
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



