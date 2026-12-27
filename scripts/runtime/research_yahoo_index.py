#!/usr/bin/env python3
"""Small shared Yahoo public-index fallback for platform discovery adapters.

This is a third-party public web index, not a native platform search API.
It returns only public search-result URLs/titles/snippets; callers must filter
by their target host/path and label results as yahoo_public_index.
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Any

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def decode_yahoo_url(href: str) -> str:
    m = re.search(r"/RU=([^/]+)/", href or "")
    return urllib.parse.unquote(m.group(1)) if m else (href or "")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def search_yahoo(query: str, timeout: int = 25, limit: int = 10) -> dict[str, Any]:
    import requests
    from bs4 import BeautifulSoup

    url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": query})
    headers = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
               "Accept": "text/html,application/xhtml+xml", "Connection": "close"}
    out: dict[str, Any] = {"schema": "research-yahoo-public-index-v1", "query": query,
                          "request_url": url, "http_status": None, "status": "empty",
                          "rows": [], "error": None}
    try:
        sess = requests.Session()
        sess.trust_env = False
        r = sess.get(url, headers=headers, timeout=timeout)
        out["http_status"] = r.status_code
        soup = BeautifulSoup(r.text, "html.parser")
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        for d in soup.select("div.algo"):
            a = d.select_one("a[href]")
            if not a:
                continue
            target = decode_yahoo_url(a.get("href", ""))
            if not target.startswith(("http://", "https://")) or target in seen:
                continue
            seen.add(target)
            rows.append({"url": target,
                         "title": _clean(a.get_text(" ", strip=True))[:240],
                         "snippet": _clean(d.get_text(" ", strip=True))[:400],
                         "source": "yahoo_public_index"})
            if len(rows) >= max(1, limit):
                break
        out["rows"] = rows
        out["status"] = "ok" if rows else "empty"
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out
