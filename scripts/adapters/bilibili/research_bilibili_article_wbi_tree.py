"""Read a public B站 article and its WBI-signed comment tree anonymously.

The old article adapter uses the legacy reply/main window and often stops at a
few roots; this one joins the site's WBI root cursor (both public sorts) with
the public child-reply endpoint for type=12. Article body requests include the
site's web_location parameter, avoiding the -509 seen without it. No login,
cookie value, token, browser profile or challenge bypass. Exact public-hint
equality with clean raw responses closes the anonymously retrievable article
comment corpus; hidden comments and deeper chains remain out of scope.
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
import re
import sys
import time
import requests
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_article as a  # noqa: E402
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402
import research_bilibili_wbi_typed_comments as wtc  # noqa: E402

SCHEMA = "research-bilibili-article-wbi-tree-v1"
ROOT_API = "https://api.bilibili.com/x/v2/reply/wbi/main"
CHILD_API = "https://api.bilibili.com/x/v2/reply/reply"
SECRET_QUERY = re.compile(r"(w_rid|wts)=[^&]*")
SESSION = requests.Session()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def redact(url: str) -> str:
    return SECRET_QUERY.sub(r"\1=<redacted>", str(url or ""))[:500]


def get_json(url: str, referer: str, proxy: str | None, timeout: int,
             out: Path, name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    if "/x/article/view?" in url:
        headers = dict(bc.API_HEADERS)
        headers["Referer"] = referer or "https://www.bilibili.com/"
    else:
        headers = {
            "User-Agent": wtc.UA,
            "Referer": referer or "https://www.bilibili.com/",
            "Accept": "application/json,text/plain,*/*",
        }
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = SESSION.get(url, headers=headers, timeout=timeout, proxies=proxies)
        raw = response.content[:20_000_001]
        status, error = response.status_code, None
    except Exception as exc:
        raw, status, error = b"", None, type(exc).__name__
    path = out / name
    path.write_bytes(raw)
    receipt = {
        "file": name, "url_redacted": redact(url),
        "http_status": status, "bytes": len(raw),
        "sha256": sha(raw), "error": error,
    }
    payload: dict[str, Any] = {}
    if error is None:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            receipt["error"] = "invalid_json"
    receipt["api_code"] = payload.get("code")
    return payload, receipt


def ids_of(data: dict[str, Any]) -> set[str]:
    result: set[str] = set()
    for key in ("replies", "top", "top_replies", "hots"):
        value = data.get(key) or []
        if isinstance(value, dict):
            value = [value]
        for row in value:
            if isinstance(row, dict) and row.get("rpid"):
                result.add(str(row["rpid"]))
    return result


def signed_url(params: dict[str, Any], mixin: str) -> str:
    return ROOT_API + "?" + urllib.parse.urlencode(wbi.wbi_sign(params, mixin))


def run(args: argparse.Namespace) -> int:
    article_id = a.parse_article_id(args.url or args.article_id or "")
    if not article_id:
        raise ValueError("public_article_url_or_id_required")
    if args.proxy and not a.PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-article-wbi-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    referer = f"https://www.bilibili.com/read/cv{article_id}/"
    receipts: list[dict[str, Any]] = []

    article_url = "https://api.bilibili.com/x/article/view?" + urllib.parse.urlencode({
        "id": article_id, "web_location": 1315875,
    })
    article_payload, receipt = get_json(article_url, referer, args.proxy, args.timeout,
                                        out, "article.json")
    receipts.append(receipt)
    article = a.normalize_article(article_payload)
    if not article.get("id"):
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "article_api_rejected", "api_code": receipt.get("api_code")},
                         ensure_ascii=True))
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
                                      "error": "article_api_rejected", "receipts": receipts},
                                     ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 2

    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        raise ValueError("public_nav_mixin_unavailable")

    roots: dict[str, dict[str, Any]] = {}
    hint = None
    mode_stats: dict[str, Any] = {}
    modes = [int(x) for x in args.modes.split(",") if x.strip()]
    for mode in modes:
        offset = None
        local: set[str] = set()
        for page in range(1, args.comment_pages + 1):
            params: dict[str, Any] = {
                "type": 12, "oid": article_id, "mode": mode,
                "ps": 20, "web_location": 1315875,
            }
            if offset:
                params["pagination_str"] = json.dumps({"offset": offset}, separators=(",", ":"))
            url = signed_url(params, mixin)
            payload, receipt = get_json(url, referer, args.proxy, args.timeout, out,
                                        f"roots-m{mode}-p{page}.json")
            receipt.update({"kind": "roots", "mode": mode, "page": page})
            receipts.append(receipt)
            if str(payload.get("code")) != "0":
                mode_stats[str(mode)] = {"pages": page, "unique_roots": len(local),
                                         "terminal_code": payload.get("code")}
                break
            data = payload.get("data") or {}
            cursor = data.get("cursor") or {}
            hint = cursor.get("all_count") or hint
            batch = ids_of(data)
            local |= batch
            root_rows=[]
            for key in ("replies","top_replies","top","hots"):
                val=data.get(key) or []
                root_rows.extend(val if isinstance(val,list) else [val])
            for row in root_rows:
                if not isinstance(row, dict):
                    continue
                rid = str(row.get("rpid") or "")
                if rid and rid not in roots:
                    roots[rid] = {
                        "rpid": rid,
                        "rcount": int(row.get("rcount") or 0),
                        "text": ((row.get("content") or {}).get("message") or "")[:200],
                    }
            if cursor.get("is_end") or not batch:
                mode_stats[str(mode)] = {"pages": page, "unique_roots": len(local),
                                         "is_end": bool(cursor.get("is_end"))}
                break
            next_offset = (cursor.get("pagination_reply") or {}).get("next_offset")
            if not next_offset or next_offset == offset:
                mode_stats[str(mode)] = {"pages": page, "unique_roots": len(local),
                                         "is_end": bool(cursor.get("is_end"))}
                break
            offset = next_offset
        mode_stats.setdefault(str(mode), {"pages": args.comment_pages,
                                          "unique_roots": len(local)})

    replies: dict[str, dict[str, Any]] = {}
    for rid, root in roots.items():
        if root["rcount"] <= 0:
            continue
        for page in range(1, args.child_pages + 1):
            url = CHILD_API + "?" + urllib.parse.urlencode({
                "type": 12, "oid": article_id, "root": rid, "ps": 20, "pn": page,
            })
            payload, receipt = get_json(url, referer, args.proxy, args.timeout, out,
                                        f"children-{rid}-p{page}.json")
            receipt.update({"kind": "children", "root": rid, "page": page})
            receipts.append(receipt)
            rows = ((payload.get("data") or {}).get("replies") or [])
            fresh = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                cid = str(row.get("rpid") or "")
                if cid and cid not in replies:
                    replies[cid] = {
                        "rpid": cid, "root": rid,
                        "parent": str(row.get("parent") or rid),
                        "text": ((row.get("content") or {}).get("message") or "")[:200],
                    }
                    fresh += 1
            if not rows or fresh == 0:
                break
            time.sleep(0.12)

    hint_value = int(hint or 0)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "article_id": article_id,
        "status": "ok" if article.get("id") else "failed", "article": article,
        "roots": list(roots.values()), "replies": list(replies.values()),
        "roots_returned": len(roots), "replies_returned": len(replies),
        "nodes": len(roots) + len(replies),
        "comment_total_hint": hint, "article_reply_hint": article.get("stats_hint", {}).get("reply"),
        "coverage_hint": round((len(roots) + len(replies)) / hint_value, 4) if hint_value else None,
        "modes": modes, "mode_stats": mode_stats, "receipts": receipts,
        "complete": bool(hint_value > 0 and len(roots) + len(replies) >= hint_value
                         and all(r.get("http_status") == 200 and not r.get("error")
                                 and r.get("api_code", 0) == 0 for r in receipts)),
        "complete_basis": "anonymous WBI article comment nodes reach or exceed the public all_count hint with clean raw responses",
        "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Hint equality closes the anonymously retrievable public article corpus; hidden comments and deeper reply chains remain out of scope.",
            "Hidden/deleted comments and deep reply-to-reply chains are not proven.",
            "No login, cookie value, token, browser profile or challenge bypass is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "schema", "status", "article_id", "roots_returned", "replies_returned",
        "nodes", "comment_total_hint", "coverage_hint", "mode_stats")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--article-id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--modes", default="2,3")
    parser.add_argument("--comment-pages", type=int, default=20)
    parser.add_argument("--child-pages", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
