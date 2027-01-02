"""Xueqiu (雪球) adapter — quote, stock search, hot posts, hot stocks.

Quote (--url or --symbol) and search (--query) use public Tencent data only;
Xueqiu links identify the securities. No session initialization or fallback.
Only the legacy hot_posts / hot_stocks modes use the Xueqiu home-page bootstrap.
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
import http.client
import json
import math
import re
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


# Public Tencent protocol adapted from Agent Reach 1.6.3, channels/xueqiu.py (MIT).
def _tencent_code(symbol: str) -> str:
    s = symbol.strip().upper()
    if re.fullmatch(r"(?:SH|SZ|BJ)[0-9]{6}", s):
        return s.lower()
    if re.fullmatch(r"[0-9]{6}", s):
        if s.startswith(("920", "4", "8")):
            return "bj" + s
        return ("sh" if s[0] in "569" else "sz") + s
    if re.fullmatch(r"(?:HK)?[0-9]{1,5}", s):
        return "hk" + s.removeprefix("HK").zfill(5)
    if re.fullmatch(r"[A-Z][A-Z.\-]{0,9}", s):
        return "us" + s
    raise ValueError("invalid security code")


def _xueqiu_symbol(market: str, code: str) -> str:
    market = market.lower()
    if market in ("sh", "sz", "bj") and re.fullmatch(r"[0-9]{6}", code):
        return market.upper() + code
    if market == "hk" and re.fullmatch(r"[0-9]{1,5}", code):
        return code.zfill(5)
    if market == "us" and re.fullmatch(r"[A-Za-z][A-Za-z.\-]*", code):
        # Only strip the exchange, not a share class such as BRK.B.
        return re.sub(r"\.(?:N|OQ|AM|PS)$", "", code.upper())
    return ""


def _quote_codes(args) -> list[str]:
    if args.url:
        url = urllib.parse.urlsplit(args.url)
        match = re.fullmatch(r"/S/([^/]+)/?", url.path, re.I)
        if (not match or url.scheme not in ("http", "https") or
                url.netloc.lower() not in ("xueqiu.com", "www.xueqiu.com", "m.xueqiu.com")):
            raise ValueError("expected Xueqiu security URL")
        return [_tencent_code(urllib.parse.unquote(match[1]))]
    codes = [_tencent_code(s) for s in args.symbol.split(",") if s.strip()]
    if not codes:
        raise ValueError("missing security code")
    return list(dict.fromkeys(codes))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _tencent_payload(url: str, encoding: str, timeout: float, proxy: str) -> str:
    # Ignore ambient proxy credentials and the global opener. Never follow login redirects.
    proxies = {"https": proxy} if proxy else {}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies), _NoRedirect())
    with opener.open(url, timeout=timeout) as response:
        body = response.read(2_000_000).decode(encoding, errors="replace")
    match = re.fullmatch(r'\s*(?:var\s+)?[\w.\-]+\s*=\s*"((?:[^"\\]|\\.)*)"\s*;?\s*', body)
    if not match:
        if re.search(r"captcha|验证码|安全验证|access denied", body, re.I):
            raise _StockStop("PLATFORM_BLOCKED")
        if re.search(r"login|sign in|请登录", body, re.I):
            raise _StockStop("LOGIN_REQUIRED")
        raise _StockStop("UPSTREAM_BROKEN")
    return match[1]


class _StockStop(Exception):
    """Terminal receipt code; never include server text or proxy details."""


def _stock_item(kind: str, symbol: str, name: str, *, via: str = "tencent", **fields) -> dict:
    raw = {"symbol": symbol, "name": name, **fields}
    return {"id": symbol, "kind": kind, "title": f"{name} ({symbol})",
            "url": f"https://xueqiu.com/S/{symbol}", "via": via,
            "text": json.dumps(raw, ensure_ascii=False), "raw": raw}


def _tencent_quote(code: str, timeout: float, proxy: str) -> dict:
    payload = _tencent_payload(f"https://qt.gtimg.cn/q={code}", "gbk", timeout, proxy)
    f = payload.split("~")
    if len(f) < 35 or not f[1] or not f[3]:
        raise _StockStop("NOT_FOUND")
    symbol = _xueqiu_symbol(code[:2], f[2])
    if not symbol or symbol != _xueqiu_symbol(code[:2], code[2:]):
        raise _StockStop("UPSTREAM_BROKEN")
    # Mainland Tencent fields use lots and 100 million yuan, not shares and yuan.
    # Do not infer those units from HK/US layouts or invent absent fields.
    extra = {}
    if code[:2] in ("sh", "sz", "bj"):
        if f[6].isdigit():
            extra.update(volume=f[6], volume_unit="手")
        if len(f) > 45 and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", f[45]):
            extra.update(market_capital=f[45], market_capital_unit="亿元")
    return _stock_item("quote", symbol, f[1], current=f[3], last_close=f[4], open=f[5],
                       time=f[30], chg=f[31], percent=f[32], high=f[33], low=f[34], **extra)


def _sina_quote(code: str, timeout: float, proxy: str) -> dict:
    """Alternate public quote source when Tencent answers a captcha/denial page."""
    proxies = {"https": proxy} if proxy else {}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies), _NoRedirect())
    req = urllib.request.Request(f"https://hq.sinajs.cn/list={code}", headers={
        "User-Agent": UA, "Referer": "https://finance.sina.com.cn/"})
    with opener.open(req, timeout=timeout) as response:
        body = response.read(2_000_000).decode("gbk", errors="replace")
    match = re.search(r'="([^"]*)"', body)
    if not match:
        raise _StockStop("UPSTREAM_BROKEN")
    f = match.group(1).split(",")
    if len(f) < 32 or not f[0]:
        raise _StockStop("NOT_FOUND")
    symbol = _xueqiu_symbol(code[:2], code[2:])
    if not symbol:
        raise _StockStop("UPSTREAM_BROKEN")
    return _stock_item("quote", symbol, f[0], via="sina", current=f[3], last_close=f[2], open=f[1],
                       high=f[4], low=f[5], volume=f[8], volume_unit="股", time=f"{f[30]} {f[31]}")


def _tencent_search(query: str, limit: int, timeout: float, proxy: str) -> list[dict]:
    q = urllib.parse.quote(query, safe="")
    payload = _tencent_payload(f"https://smartbox.gtimg.cn/s3/?v=2&q={q}&t=all",
                               "utf-8", timeout, proxy)
    if payload in ("", "N"):
        return []
    items = []
    for entry in json.loads(f'"{payload}"').split("^"):
        parts = entry.split("~")
        if len(parts) < 3 or not parts[2]:
            continue
        market, code, name = parts[:3]
        symbol = _xueqiu_symbol(market, code)
        if symbol:
            items.append(_stock_item("stock", symbol, name, market=market,
                                     type=parts[4] if len(parts) > 4 else None))
            if len(items) >= limit:
                break
    if not items:
        raise _StockStop("UPSTREAM_BROKEN")
    return items


def _public_stocks(args) -> tuple[list[dict], str | None]:
    items = []
    try:
        if not math.isfinite(args.timeout) or args.timeout <= 0 or args.limit <= 0:
            return [], "BAD_INPUT"
        if args.proxy:
            proxy = urllib.parse.urlsplit(args.proxy)
            if (proxy.scheme not in ("http", "https") or not proxy.hostname or
                    proxy.username is not None or proxy.path not in ("", "/") or proxy.query or proxy.fragment):
                return [], "BAD_INPUT"
        if args.mode == "search":
            if not args.query.strip() or args.symbol or args.url:
                return [], "BAD_INPUT"
            items = _tencent_search(args.query.strip(), args.limit, args.timeout, args.proxy)
        else:
            if args.query or (args.url and args.symbol):
                return [], "BAD_INPUT"
            last_error = None
            for code in _quote_codes(args):
                try:
                    items.append(_tencent_quote(code, args.timeout, args.proxy))
                except _StockStop as exc:
                    last_error = exc
                    try:
                        items.append(_sina_quote(code, args.timeout, args.proxy))
                    except Exception:
                        if not items:
                            raise exc
            if not items and last_error:
                raise last_error
    except _StockStop as exc:
        return items, str(exc)
    except urllib.error.HTTPError as exc:
        reason = {401: "LOGIN_REQUIRED", 403: "ACCESS_DENIED", 404: "NOT_FOUND",
                  429: "RATE_LIMITED"}.get(exc.code, f"HTTP_{exc.code}")
        return items, reason
    except (OSError, http.client.HTTPException) as exc:
        timeout = isinstance(getattr(exc, "reason", exc), TimeoutError)
        return items, "TIMEOUT" if timeout else "NETWORK_ERROR"
    except json.JSONDecodeError:
        return items, "UPSTREAM_BROKEN"
    except (ValueError, OverflowError):
        return items, "BAD_INPUT"
    return items, None if items else "EMPTY"


def run(args) -> int:
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    args.url = getattr(args, "url", "")
    if args.mode is None:
        args.mode = "search" if args.query else "quote"
    public = args.mode not in ("hot_posts", "hot_stocks")
    token = "" if public else bootstrap_token(args.timeout, args.proxy)
    items: list[dict] = []
    note = None

    if public:
        items, note = _public_stocks(args)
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
        "retrieved_at": utc_now(), "access_mode": "anonymous" if public else "anonymous_token",
        "via": "tencent" if public else "xueqiu",
        "token_bootstrapped": bool(token), "items": items, "rows_returned": len(items),
        "status": ("partial" if note else "ok") if items else ("error" if note and note != "EMPTY" else "empty"),
        "stop_reason": note if public else ("OK" if items else (note or "EMPTY")),
        "complete": False,
        "limitations": ["Tencent snapshot or search suggestions, not Xueqiu community data."] if public else [
            "Anonymous xq_a_token; some community endpoints may still demand a session.",
            "hot_posts / hot_stocks reflect the moment of the call, no history.",
        ],
    }
    if note:
        envelope["note"] = note
    receipt = json.dumps(envelope, ensure_ascii=False, indent=1)
    for name in ("result.json", "run-summary.json"):
        (out / name).write_text(receipt, encoding="utf-8")
    print(json.dumps({k: envelope.get(k) for k in ("schema", "ok", "rows_returned",
                                                   "stop_reason", "token_bootstrapped")},
                     ensure_ascii=True))
    return 0 if items else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("quote", "search", "hot_posts", "hot_stocks"),
                    help="default: quote, or search when --query is supplied")
    ap.add_argument("--url", default="", help="Xueqiu security URL, e.g. https://xueqiu.com/S/SH600519")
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
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
