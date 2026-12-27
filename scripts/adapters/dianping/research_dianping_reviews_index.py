#!/usr/bin/env python3
"""Public search-index excerpts for Dianping review pages (Yahoo fallback).

Dianping review pages require login/verification for anonymous visitors, but
Yahoo's public index still exposes review URLs and snippets (sometimes the
full review body in the snippet).  This adapter queries
``site:dianping.com/review <query>``, decodes Yahoo /RU= links, and returns
only /review/<id> rows with the indexed excerpt.  It is clearly an index
excerpt fallback, not live full review access.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

SCHEMA = "research-dianping-reviews-index-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
REVIEW_RE = re.compile(r"dianping\.com/review/(\d+)")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def decode_yahoo(href: str) -> str:
    m = re.search(r"/RU=([^/]+)/", href or "")
    return urllib.parse.unquote(m.group(1)) if m else (href or "")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def parse_results(html: str, limit: int) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in soup.select("div.algo"):
        a = d.select_one("a[href]")
        if not a:
            continue
        url = decode_yahoo(a.get("href", ""))
        m = REVIEW_RE.search(url)
        if not m:
            continue
        rid = m.group(1)
        if rid in seen:
            continue
        seen.add(rid)
        text = _clean(d.get_text(" ", strip=True))
        rows.append({"review_id": rid, "url": f"https://www.dianping.com/review/{rid}",
                     "title": text[:120], "excerpt": text[:900], "source": "yahoo_dianping_review_index"})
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
    import requests
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    q = f"site:dianping.com/review {args.query}".strip()
    url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q})
    err = None; html = ""; status = None
    try:
        s = requests.Session(); s.trust_env = False
        r = s.get(url, timeout=args.timeout, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
                                                      "Accept": "text/html,application/xhtml+xml", "Connection": "close"})
        status = r.status_code; html = r.text
    except Exception as exc:  # noqa: BLE001
        err = f"{type(exc).__name__}: {exc}"[:240]
    rows = parse_results(html, args.limit) if html else []
    result = {
        "schema": SCHEMA, "retrieved_at": _now(), "query": args.query, "request_url": url,
        "http_status": status, "status": "ok" if rows else ("BLOCKED" if err else "empty"),
        "items": rows, "items_returned": len(rows), "error": err,
        "authentication": "none: Yahoo public index", "complete": False,
        "limitations": [
            "Indexed snippets only, not live full Dianping review pages (m.dianping.com/review redirects to login).",
            "Review snippets may be truncated/cached; verify against original page if needed.",
            "Yahoo may rate-limit; no retries or pagination.",
        ],
    }
    (out / "dianping-reviews-index-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(rows)}, ensure_ascii=False))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
