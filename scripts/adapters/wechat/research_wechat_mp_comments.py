"""Read WeChat official-account article comments with a stored `wap_sid2` session.

Round 16 found there was no comment adapter at all — walls said "needs wap_sid2" while
chain_for('wechat_mp') was ['wechat_mp_article'] only. This adds the missing adapter.

What is known for certain (captured, not guessed):
  * the article HTML embeds __biz / mid / idx / sn / comment_id
  * the client calls /mp/appmsg_comment, which without a session returns
    {"base_resp":{"ret":-3,"errmsg":"no session","cookie_count":0}}
  * a logged-in browser triggers that call; a logged-out one never issues it

What is NOT verified: the exact query parameter set a logged-in client sends, because no
real session was available. The shape below follows the long-standing appmsg_comment
contract and is marked experimental in the receipt. Without a session this adapter exits
cleanly with NEED_AUTH rather than pretending to work.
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
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-mp-comments-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, cookie: str = "", timeout: int = 30, proxy: str = "") -> tuple[int | None, str]:
    headers = {"User-Agent": UA, "Accept": "text/html,application/json,*/*",
               "Accept-Language": "zh-CN,zh;q=0.9"}
    if cookie:
        headers["Cookie"] = cookie
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(urllib.request.Request(url, headers=headers),
                         timeout=timeout) as resp:
            return resp.status, resp.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(50_000).decode("utf-8", "replace")
    except Exception:
        return None, ""


def article_params(html: str, url: str = "") -> dict[str, str]:
    """Pull the identifiers the article page embeds, falling back to URL query params."""
    out: dict[str, str] = {}
    for key, pattern in (
        ("biz", r'var\s+biz\s*=\s*"([^"]+)"'),
        ("mid", r'var\s+mid\s*=\s*"([^"]+)"'),
        ("idx", r'var\s+idx\s*=\s*"([^"]+)"'),
        ("sn", r'var\s+sn\s*=\s*"([^"]+)"'),
        ("comment_id", r'comment_id["\']?\s*[:=]\s*["\']?(\d{10,25})'),
    ):
        m = re.search(pattern, html)
        if m:
            out[key] = m.group(1)
    if url:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        for qk, pk in (("__biz", "biz"), ("mid", "mid"), ("idx", "idx"), ("sn", "sn")):
            if pk not in out and q.get(qk):
                out[pk] = q[qk][0]
    return out


def parse_comments(payload: str) -> list[dict[str, Any]]:
    """appmsg_comment returns JSON or JSONP depending on the `f` parameter."""
    text = payload.strip()
    m = re.match(r"^[\w$.]+\((.*)\)\s*;?$", text, re.S)
    if m:
        text = m.group(1)
    try:
        data = json.loads(text)
    except ValueError:
        return []
    rows: list[dict[str, Any]] = []
    for item in (data.get("elected_comment") or data.get("comment") or []):
        content = item.get("content") or ""
        if not content:
            continue
        rows.append({
            "id": str(item.get("id") or item.get("content_id") or f"wx_{len(rows)}"),
            "kind": "comment",
            "text": content.strip(),
            "author": (item.get("nick_name") or "").strip(),
            "created_at": str(item.get("create_time") or ""),
            "like_count": str(item.get("like_num") or ""),
        })
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--cookie", default="", help="wap_sid2=... (or inject via AWR_SESSION_COOKIE)")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--timeout", type=int, default=30)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    # Only read explicitly supplied --cookie or AWR_SESSION_COOKIE (when caller opted into
    # authorized execution). Never silently read user auth.json during anonymous `get`.
    cookie = (args.cookie or os.environ.get("AWR_SESSION_COOKIE") or "").strip()

    status, html = fetch(args.url, cookie, args.timeout, proxy=args.proxy)
    params = article_params(html or "", args.url)

    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok",
        "url": args.url,
        "http_status": status,
        "article_params": params,
        "items": [],
        "comments_returned": 0,
        "stop_reason": "",
        "experimental": True,
        "authentication": "requires wap_sid2 session" if cookie else "none supplied",
        "cookies_read": bool(cookie),
        "credentials_persisted": False,
        "limitations": [
            "The query parameter set was NOT verified against a real session.",
            "Without wap_sid2 the endpoint answers ret=-3 'no session' and this exits NEED_AUTH.",
            "Only elected (author-approved) comments are returned by this endpoint.",
        ],
    }

    if not html:
        result["status"] = "failed"
        result["stop_reason"] = "NOT_FOUND"
        (out / "wechat-mp-comments-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "stop_reason": "NOT_FOUND"}, ensure_ascii=True))
        return 2

    if not cookie:
        result["status"] = "needs_auth"
        result["stop_reason"] = "LOGIN_REQUIRED"
        result["error"] = {"code": "NEED_AUTH",
                           "hint": "设置 wechat_mp 的 wap_sid2 后再跑："
                                   "agent-wholly-reach auth set wechat_mp --cookie 'wap_sid2=...'"}
        (out / "wechat-mp-comments-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "needs_auth",
                          "stop_reason": "LOGIN_REQUIRED",
                          "article_params": params}, ensure_ascii=True))
        return 2

    query = {
        "action": "getcomment",
        "__biz": params.get("biz", ""),
        "mid": params.get("mid", ""),
        "idx": params.get("idx", ""),
        "sn": params.get("sn", ""),
        "comment_id": params.get("comment_id", ""),
        "offset": 0,
        "limit": args.limit,
        "f": "json",
        "x5": 0,
    }
    api = "https://mp.weixin.qq.com/mp/appmsg_comment?" + urllib.parse.urlencode(query)
    api_status, payload = fetch(api, cookie, args.timeout, proxy=args.proxy)
    rows = parse_comments(payload or "")

    biz_err = None
    try:
        j = json.loads(payload or "{}")
        biz_err = (j.get("base_resp") or {}).get("ret")
    except ValueError:
        pass

    result["http_status"] = api_status
    result["items"] = rows
    result["comments_returned"] = len(rows)
    if rows:
        result["status"] = "ok"
        result["stop_reason"] = "OK"
    elif biz_err is not None:
        result["status"] = "rejected"
        result["stop_reason"] = "LOGIN_REQUIRED" if biz_err == -3 else "ACCESS_DENIED"
        result["error"] = {"code": f"ret={biz_err}", "hint": str(payload)[:200]}
    else:
        result["status"] = "empty"
        result["stop_reason"] = "NO_COMMENTS"

    (out / "wechat-mp-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                 "comments_returned")}, ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
