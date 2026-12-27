#!/usr/bin/env python3
"""Public 360 Search index fallback for JD/Taobao/Tmall product pages.

Used when the native marketplace blocks anonymous search (Taobao s.taobao.com
returns a login shell and JD search redirects to passport).  The adapter keeps
only results whose canonical data-mdurl belongs to the requested marketplace
and returns title/link/snippet as a public-index discovery sample.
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

SCHEMA = "research-so360-ecommerce-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HINTS = {"jd": "京东", "taobao": "淘宝", "tmall": "天猫"}
HOSTS = {"jd": ("jd.com",), "taobao": ("taobao.com", "tmall.com"),
         "tmall": ("tmall.com", "taobao.com")}


def _text(value: str) -> str:
    value = re.sub(r"<script.*?</script>|<style.*?</style>", " ", value or "", flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _host_ok(url: str, platform: str) -> bool:
    try:
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return False
    return any(host == h or host.endswith("." + h) for h in HOSTS.get(platform, ()))


def parse_results(page: str, platform: str, limit: int) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for li in soup.select("li.res-list"):
        a = li.select_one("h3 a")
        if not a:
            continue
        url = (a.get("data-mdurl") or a.get("href") or "").strip()
        url = url.replace("&amp;", "&")
        if not _host_ok(url, platform) or url in seen:
            continue
        title = _text(a.get_text(" ", strip=True))
        if not title:
            continue
        seen.add(url)
        snippet = _text(li.get_text(" ", strip=True))
        rows.append({"title": title[:220], "url": url, "snippet": snippet[:320],
                     "source": f"so360_{platform}_index"})
        if len(rows) >= max(1, limit):
            break
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--platform", required=True, choices=sorted(HINTS))
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    q = f"{args.query} {HINTS[args.platform]} 价格".strip()
    url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": q})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw = resp.read(3_000_000); status = getattr(resp, "status", None)
        page = raw.decode("utf-8", "replace")
        rows = parse_results(page, args.platform, args.limit)
        err = None
    except Exception as exc:  # noqa: BLE001
        raw = b""; status = None; rows = []; err = f"{type(exc).__name__}: {exc}"[:200]
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "query": args.query, "platform": args.platform, "request_url": url,
        "http_status": status, "raw_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
        "status": "ok" if rows else "empty", "stop_reason": None if rows else ("BLOCKED" if err else "EMPTY"),
        "items": rows, "items_returned": len(rows), "error": err, "complete": False,
        "authentication": "none: public 360 Search index", "cookies_read": False,
        "limitations": [
            "Third-party public index fallback, not the marketplace's native search API.",
            "JD results may be category/ranking pages; verify item sku/price on the destination page.",
            "Taobao list/item pages can be promotional/cached; verify live price and seller.",
        ],
    }
    (out / "so360-ecommerce-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(rows)}))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
