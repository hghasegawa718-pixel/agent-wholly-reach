"""Xueqiu (雪球) adapter — quote, stock search, hot posts, hot stocks.

research_xueqiu_quote.py only covered `quote`. agent-reach exposes search / hot_posts /
hot_stocks as well, and they use the same anonymous `xq_a_token` bootstrap:

    GET https://xueqiu.com/                -> Set-Cookie: xq_a_token=<hex>
    GET /v5/stock/quote.json?symbol=SYM    -> the quote
    GET /query/v1/suggest_stock.json?q=... -> stock lookup by name/code
    GET /statuses/hot/listV2.json          -> hot community posts
    GET /v5/stock/hot_stock/list.json      -> most-watched stocks

No account is involved: the token is issued to a plain anonymous home-page visit.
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
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-xueqiu-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _opener(proxy: str = ""):
    handlers = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
    if proxy:
        handlers.insert(0, urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


def bootstrap_token(timeout: float, proxy: str = "") -> str:
    """Visit the home page anonymously and return the xq_a_token cookie value."""
    opener = _opener(proxy)
    try:
        with opener.open(urllib.request.Request(
                "https://xueqiu.com/", headers={"User-Agent": UA}), timeout=timeout) as resp:
            for cookie in resp.headers.get_all("Set-Cookie") or []:
                for part in cookie.split(";"):
                    part = part.strip()
                    if part.startswith("xq_a_token="):
                        return part.split("=", 1)[1]
    except Exception:  # noqa: BLE001
        return ""
    return ""


def get_json(url: str, token: str, timeout: float, referer: str = "https://xueqiu.com/",
             proxy: str = "") -> tuple[int | None, Any, str | None]:
    headers = {"User-Agent": UA, "Accept": "application/json, */*", "Referer": referer}
    if token:
        headers["Cookie"] = f"xq_a_token={token}"
    opener = _opener(proxy)
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=timeout) as resp:
            body = resp.read(2_000_000).decode("utf-8", "replace")
            return resp.status, json.loads(body), None
    except urllib.error.HTTPError as exc:
        return exc.code, None, f"http_{exc.code}"
    except urllib.error.URLError as exc:
        return None, None, f"URLError: {str(exc.reason)[:100]}"
    except (ValueError, OSError) as exc:
        return None, None, f"{type(exc).__name__}: {str(exc)[:100]}"


def run(args) -> int:
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    token = bootstrap_token(args.timeout, args.proxy)
    items: list[dict] = []
    note = ""

    if args.mode == "quote":
        for symbol in [s.strip() for s in args.symbol.split(",") if s.strip()]:
            url = ("https://stock.xueqiu.com/v5/stock/quote.json?"
                   + urllib.parse.urlencode({"symbol": symbol, "extend": "detail"}))
            status, data, err = get_json(url, token, args.timeout, proxy=args.proxy)
            quote = ((data or {}).get("data") or {}).get("quote") if isinstance(data, dict) else None
            if status == 200 and isinstance(quote, dict):
                items.append({
                    "id": symbol, "kind": "quote", "title": str(quote.get("name") or symbol),
                    "text": json.dumps({
                        "symbol": quote.get("symbol"), "name": quote.get("name"),
                        "current": quote.get("current"), "percent": quote.get("percent"),
                        "chg": quote.get("chg"), "high": quote.get("high"),
                        "low": quote.get("low"), "volume": quote.get("volume"),
                        "market_capital": quote.get("market_capital"),
                    }, ensure_ascii=False),
                })
            else:
                note = note or (err or f"http_{status}")

    elif args.mode == "search":
        url = ("https://xueqiu.com/query/v1/suggest_stock.json?"
               + urllib.parse.urlencode({"q": args.query, "count": args.limit}))
        status, data, err = get_json(url, token, args.timeout, proxy=args.proxy)
        # The payload is {"code":200,"data":[{"code":"SH600519","query":"贵州茅台",...}]}
        rows = (data or {}).get("data") if isinstance(data, dict) else None
        if status == 200 and isinstance(rows, list):
            for row in rows[: args.limit]:
                items.append({
                    "id": str(row.get("code") or ""), "kind": "stock",
                    "title": str(row.get("query") or row.get("code") or ""),
                    "text": json.dumps(row, ensure_ascii=False)[:2000],
                })
        else:
            note = err or f"http_{status}"

    elif args.mode == "hot_posts":
        url = ("https://xueqiu.com/statuses/hot/listV2.json?"
               + urllib.parse.urlencode({"since_id": "-1", "max_id": "-1", "size": args.limit}))
        status, data, err = get_json(url, token, args.timeout, proxy=args.proxy)
        rows = (data or {}).get("items") if isinstance(data, dict) else None
        if status == 200 and isinstance(rows, list):
            for row in rows[: args.limit]:
                items.append({
                    "id": str(row.get("id") or ""), "kind": "post",
                    "title": str(row.get("title") or "")[:120],
                    "text": str(row.get("description") or row.get("text") or "")[:6000],
                })
        else:
            note = err or f"http_{status}"

    elif args.mode == "hot_stocks":
        url = ("https://stock.xueqiu.com/v5/stock/hot_stock/list.json?"
               + urllib.parse.urlencode({"size": args.limit, "type": "10", "_type": "10"}))
        status, data, err = get_json(url, token, args.timeout, proxy=args.proxy)
        rows = (data or {}).get("data") if isinstance(data, dict) else None
        rows = rows.get("items") if isinstance(rows, dict) else rows
        if status == 200 and isinstance(rows, list):
            for row in rows[: args.limit]:
                items.append({
                    "id": str(row.get("code") or ""), "kind": "stock",
                    "title": str(row.get("name") or ""),
                    "text": json.dumps(row, ensure_ascii=False)[:2000],
                })
        else:
            note = err or f"http_{status}"

    envelope: dict[str, Any] = {
        "ok": bool(items), "schema": SCHEMA, "platform": "xueqiu", "mode": args.mode,
        "retrieved_at": utc_now(), "access_mode": "anonymous_token",
        "token_bootstrapped": bool(token), "items": items, "rows_returned": len(items),
        "stop_reason": "OK" if items else (note or "EMPTY"),
        "complete": bool(items) and not note,
        "limitations": [
            "Anonymous xq_a_token; some community endpoints may still demand a session.",
            "hot_posts / hot_stocks reflect the moment of the call, no history.",
        ],
    }
    if note:
        envelope["note"] = note
    for name in ("result.json", "run-summary.json"):
        try:
            (out / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
        except OSError:
            pass
    print(json.dumps({k: envelope.get(k) for k in ("schema", "ok", "rows_returned",
                                                   "stop_reason", "token_bootstrapped")},
                     ensure_ascii=True))
    return 0 if items else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("quote", "search", "hot_posts", "hot_stocks"),
                    default="quote")
    ap.add_argument("--symbol", default="", help="SH600519, 600519, 00700, AAPL (comma ok)")
    ap.add_argument("--query", default="", help="name or code, e.g. 茅台")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--output-dir", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    args = build_parser().parse_args(argv)
    if args.mode == "quote" and not args.symbol:
        print(json.dumps({"ok": False, "error": {"code": "BAD_INPUT",
                                                 "hint": "--symbol is required for quote"}}))
        return 2
    if args.mode == "search" and not args.query:
        print(json.dumps({"ok": False, "error": {"code": "BAD_INPUT",
                                                 "hint": "--query is required for search"}}))
        return 2
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
