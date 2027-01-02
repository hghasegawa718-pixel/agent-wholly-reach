#!/usr/bin/env python3
"""Public-index discovery for Dianping shops/reviews (360 Search fallback).

Dianping native mobile search/review endpoints redirect anonymous clients to
mlogin; public mobile shop pages (m.dianping.com/shop/<id>) remain readable
and the separate research_dianping_shop.py adapter parses their shop.bin JSON.
This adapter discovers shop/review/discovery URLs via 360's public index.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-dianping-search-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PATH_RE = re.compile(r"https?://(?:www\.|m\.)?dianping\.com/(shop|review|discovery)/([A-Za-z0-9]+)", re.I)


def _clean(value: str) -> str:
    value = re.sub(r"<script.*?</script>|<style.*?</style>", " ", value or "", flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    value = value.replace("&#x27;", "'").replace("&amp;", "&").replace("&quot;", '"')
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"\s*[-–—]\s*大众点评(?:网)?\s*$", "", value)
    value = re.sub(r"^【\s*(.*?)\s*】", r"\1 ", value)
    return value.strip()


def parse_results(page: str, limit: int) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for li in soup.select("li.res-list"):
        a = li.select_one("h3 a")
        if not a:
            continue
        url = (a.get("data-mdurl") or a.get("href") or "").strip().replace("&amp;", "&")
        m = PATH_RE.search(url)
        if not m:
            continue
        kind, sid = m.group(1).lower(), m.group(2)
        # canonicalize host to www for shop, m for review; keep id/kind
        key = f"{kind}:{sid}"
        if key in seen:
            continue
        title = _clean(a.get_text(" ", strip=True))
        if not title:
            continue
        seen.add(key)
        canon = (f"https://m.dianping.com/{kind}/{sid}" if kind in ("shop", "review")
                 else f"https://www.dianping.com/discovery/{sid}")
        rows.append({"id": sid, "kind": kind, "url": canon, "title": title[:240],
                     "snippet": _clean(li.get_text(" ", strip=True))[:360],
                     "source": "so360_dianping_index"})
        if len(rows) >= max(1, limit):
            break
    return rows


def parse_yahoo(page: str, limit: int) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in soup.select("div.algo, li div.dd.algo"):
        a = d.select_one("a[href]")
        if not a:
            continue
        href = a.get("href", "")
        m = re.search(r"/RU=([^/]+)/", href)
        url = urllib.parse.unquote(m.group(1)) if m else href
        hit = PATH_RE.search(url)
        if not hit:
            continue
        kind, sid = hit.group(1).lower(), hit.group(2)
        key = f"{kind}:{sid}"
        if key in seen:
            continue
        seen.add(key)
        title = _clean(a.get_text(" ", strip=True))
        if not title:
            continue
        canon = (f"https://m.dianping.com/{kind}/{sid}" if kind in ("shop", "review")
                 else f"https://www.dianping.com/discovery/{sid}")
        rows.append({"id": sid, "kind": kind, "url": canon, "title": title[:240],
                     "snippet": _clean(d.get_text(" ", strip=True))[:360],
                     "source": "yahoo_dianping_index"})
        if len(rows) >= max(1, limit):
            break
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    q = f"site:dianping.com {args.query}".strip()
    url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": q})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw = resp.read(3_000_000); status = getattr(resp, "status", None)
        rows = parse_results(raw.decode("utf-8", "replace"), args.limit)
        err = None
    except Exception as exc:  # noqa: BLE001
        raw = b""; status = None; rows = []; err = f"{type(exc).__name__}: {exc}"[:200]
    fallback_url = None
    if not rows:
        # 360 refused/rate-limited/empty: fall through to Yahoo public index.
        fallback_url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q})
        try:
            req2 = urllib.request.Request(fallback_url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
            with urllib.request.urlopen(req2, timeout=args.timeout) as resp2:
                raw2 = resp2.read(3_000_000); status2 = getattr(resp2, "status", None)
            rows2 = parse_yahoo(raw2.decode("utf-8", "replace"), args.limit)
            if rows2:
                rows = rows2; raw, status, err = raw2, status2, None
                err = None
        except Exception as exc2:  # noqa: BLE001
            err = (err + "; " if err else "") + f"yahoo:{type(exc2).__name__}: {exc2}"[:200]
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "query": args.query, "request_url": url, "fallback_url": fallback_url, "http_status": status,
        "raw_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
        "status": "ok" if rows else "empty", "stop_reason": None if rows else ("BLOCKED" if err else "EMPTY"),
        "items": rows, "items_returned": len(rows), "error": err, "complete": False,
        "authentication": "none: public 360 Search index", "cookies_read": False,
        "limitations": [
            "Third-party public index, not Dianping native search; ranking is search-engine order.",
            "shop items can be read with research_dianping_shop.py (public shop.bin info); review bodies still require login.",
            "discovery items are user posts, not shop pages; snippets may be truncated.",
        ],
    }
    (out / "dianping-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(rows)}))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
