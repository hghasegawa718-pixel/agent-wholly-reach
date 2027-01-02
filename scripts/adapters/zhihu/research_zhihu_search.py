#!/usr/bin/env python3
"""Public-index discovery for Zhihu questions/answers (360 Search fallback).

Zhihu's native search_v3 API returns 400/403 to anonymous raw requests and the
browser search page requires a logged-in session.  This adapter uses 360's
public index with ``site:zhihu.com`` to discover question/answer/zvideo/topic
URLs.  It is explicitly a third-party index fallback, not Zhihu native search.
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

SCHEMA = "research-zhihu-search-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ZH_RE = re.compile(r"https?://(?:www\.|zhuanlan\.)?zhihu\.com/(question|answer|zvideo|topic|p)/(\d+)", re.I)


def _clean(value: str) -> str:
    value = re.sub(r"<script.*?</script>|<style.*?</style>", " ", value or "", flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    value = value.replace("&#x27;", "'").replace("&amp;", "&").replace("&quot;", '"')
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"\s*[-–—]\s*知乎\s*$", "", value)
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
        m = ZH_RE.search(url)
        if not m:
            continue
        kind, oid = m.group(1).lower(), m.group(2)
        key = f"{kind}:{oid}"
        if key in seen:
            continue
        title = _clean(a.get_text(" ", strip=True))
        if not title:
            continue
        seen.add(key)
        rows.append({
            "id": oid, "kind": kind, "url": url.split("?")[0], "title": title[:240],
            "snippet": _clean(li.get_text(" ", strip=True))[:360],
            "source": "so360_zhihu_index",
        })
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
    q = f"site:zhihu.com {args.query}".strip()
    url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": q})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    raw = b""; status = None; rows = []; err = None; fallback = None
    fallback_error = None; primary_error = None
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw = resp.read(3_000_000); status = getattr(resp, "status", None)
        rows = parse_results(raw.decode("utf-8", "replace"), args.limit)
    except Exception as exc:  # noqa: BLE001
        raw = b""; status = None; rows = []; err = f"{type(exc).__name__}: {exc}"[:200]
    if not rows:
        primary_error = err
        try:
            import sys as _sys
            _rt = Path(__file__).resolve().parents[2] / "runtime"
            if str(_rt) not in _sys.path: _sys.path.insert(0, str(_rt))
            from research_yahoo_index import search_yahoo
            y = search_yahoo(q, args.timeout, args.limit)
            yrows = []
            for it in y.get("rows", []):
                m = ZH_RE.search(it.get("url", ""))
                if not m: continue
                yrows.append({"id": m.group(2), "kind": m.group(1), "title": it.get("title", "")[:220],
                              "url": it.get("url", ""), "snippet": it.get("snippet", "")[:320],
                              "source": "yahoo_public_index"})
                if len(yrows) >= max(1, args.limit): break
            if yrows: rows, fallback, err = yrows, "yahoo_public_index", None
        except Exception as yexc:  # noqa: BLE001
            fallback_error = f"{type(yexc).__name__}: {yexc}"[:200]
            err = (err + "; " if err else "") + fallback_error
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "query": args.query, "request_url": url, "http_status": status,
        "raw_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
        "status": "ok" if rows else ("error" if fallback_error else "empty"),
        "stop_reason": None if rows else ("UPSTREAM_ERROR" if fallback_error else ("BLOCKED" if err else "EMPTY")),
        "items": rows, "items_returned": len(rows), "error": err, "primary_error": primary_error,
        "fallback_error": fallback_error, "index_fallback": fallback, "complete": False,
        "authentication": "none: public 360/Yahoo Search index", "cookies_read": False,
        "limitations": [
            "Third-party public index, not Zhihu native search_v3 (anonymous raw API returns 400/403).",
            "Search index ranking is third-party; verify full answer on Zhihu or via a logged-in/browser route.",
            "Only question/answer/zvideo/topic/article links are kept.",
        ],
    }
    (out / "zhihu-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(rows)}))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
