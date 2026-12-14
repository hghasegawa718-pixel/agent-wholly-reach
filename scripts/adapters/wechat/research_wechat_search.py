"""Anonymous WeChat article search through the public Sogou WeChat index.

Saves titles, snippets, account names and timestamps from public search
results. Result links carry site-signed parameters; they stay in memory and
are never written to the receipt. Opening resolved article links in this
environment currently reaches WeChat's own verification page, so article body
retrieval is a separate adapter and results remain complete=false.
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
import html as html_module
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-search-v1"
BASE = "https://weixin.sogou.com/weixin"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
ITEM_RE = re.compile(r'<li id="sogou_vr_\d+_box_\d+"[^>]*>(.*?)</li>', re.S)
TITLE_RE = re.compile(r'<h3>\s*<a[^>]*>(.*?)</a>', re.S)
SUMMARY_RE = re.compile(r'<p class="txt-info"[^>]*>(.*?)</p>', re.S)
ACCOUNT_RE = re.compile(r'<span class="all-time-y2">(.*?)</span>', re.S)
TIME_RE = re.compile(r"timeConvert\('(\d+)'\)")


def visible(value: str) -> str:
    text = re.sub(r"<[^>]+>", "", html_module.unescape(value))
    return re.sub(r"\s+", " ", text).strip()


def parse_results(page: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for block in ITEM_RE.findall(page):
        title = TITLE_RE.search(block)
        summary = SUMMARY_RE.search(block)
        account = ACCOUNT_RE.search(block)
        stamp = TIME_RE.search(block)
        row = {
            "title": visible(title.group(1)) if title else "",
            "snippet": visible(summary.group(1)) if summary else "",
            "account": visible(account.group(1)) if account else "",
            "timestamp": stamp.group(1) if stamp else None,
            "resolved": False,
        }
        if row["title"]:
            rows.append(row)
    return rows


def fetch(query: str, page: int, proxy: str | None, timeout: int) -> dict[str, Any]:
    params = {"type": "2", "query": query, "page": str(page), "ie": "utf8"}
    url = BASE + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(2_000_001)
            status = response.status
            final = response.geturl()
    except Exception as exc:
        return {"http_status": getattr(exc, "code", None), "raw": b"", "final_url": None,
                "error": type(exc).__name__, "url": url}
    return {"http_status": status, "raw": raw, "final_url": final, "error": None, "url": url}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.query, args.page, args.proxy, args.timeout)
    text = got["raw"].decode("utf-8", "replace")
    rows = parse_results(text)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "query": args.query,
        "page": args.page,
        "request_url": got["url"],
        "http_status": got["http_status"],
        "final_url": got["final_url"],
        "bytes": len(got["raw"]),
        "sha256": hashlib.sha256(got["raw"]).hexdigest(),
        "error": got["error"],
        "authentication": "none",
        "cookies_read": False,
        "signed_result_links_persisted": False,
        "automatic_retries": 0,
        "complete": False,
        "results": rows,
        "result_count": len(rows),
        "limitations": [
            "Only public search titles, snippets, accounts and timestamps are projected.",
            "WeChat's own verification page blocks article bodies on resolved signed links in this environment.",
            "Search index coverage is bounded by the public search page and the requested page number.",
        ],
    }
    (out / "wechat-search-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok" if rows else "empty",
                      "count": len(rows), "bytes": result["bytes"],
                      "sha256": result["sha256"], "complete": False}))
    return 0 if rows else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
