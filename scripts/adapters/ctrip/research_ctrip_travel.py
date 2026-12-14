"""Read public Ctrip travel notes through a third-party public page reader.

The site shows a verification shell to direct anonymous HTTP clients in this
environment; the public reader returns the rendered page markdown. This adapter
saves the raw markdown and a SHA-256 receipt, extracts travel-detail URLs from
list pages and readable text from detail pages. No login, cookie, token or
browser profile is used; every result is a bounded sample (complete=false).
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
import urllib.request
from pathlib import Path
from typing import Any

from research_jina_reader import (  # noqa: E402
    READER, build_opener, fetch_reader,
)

SCHEMA = "research-ctrip-travel-v1"
DETAIL_RE = re.compile(r"https?://you\.ctrip\.com/travels/[^)\s\]<>]+?\.html")
META_PREFIX = ("title:", "url source:", "final url:", "published time:",
               "markdown content:", "warning:")


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    got = fetch_reader(url, proxy, timeout, opener_factory=build_opener)
    return {"http_status": got["http_status"], "final_url": got["final_url"],
            "raw": got["raw"], "error": got["error"],
            "reader": got["reader"], "reader_attempts": got["reader_attempts"],
            "endpoint_failover_attempts": got["endpoint_failover_attempts"],
            "truncated": got["truncated"]}


def is_detail(url: str) -> bool:
    return bool(re.search(r"/travels/[^/]+/\d+\.html?(?:[?#]|$)", url or ""))


def extract(markdown: str) -> dict[str, Any]:
    links = sorted({re.sub(r"[?#].*$", "", link) for link in DETAIL_RE.findall(markdown)})
    bodies: list[str] = []
    for line in markdown.splitlines():
        value = line.strip()
        if not value or len(value) > 600:
            continue
        if value.lower().startswith(META_PREFIX):
            continue
        if value.startswith(("![", "[!")):
            continue
        bodies.append(value)
    return {"detail_urls": links[:100], "detail_url_count": len(links),
            "text_lines": bodies[:300], "text_chars": sum(len(x) for x in bodies[:300]),
            "comment_hints": sorted(set(re.findall(r"(\d+)\s*条(?:评论|回复)", markdown)))[:20]}


def run(args: argparse.Namespace) -> int:
    if not re.match(r"^https?://you\.ctrip\.com/", args.url):
        raise SystemExit("public you.ctrip.com URL required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.url, args.proxy, args.timeout)
    raw = got["raw"]
    text = raw.decode("utf-8", "replace")
    (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
    detail = extract(text)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "reader": got.get("reader") or READER,
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
        "page_kind": "detail" if is_detail(args.url) else "list",
        "proxy_used": bool(args.proxy),
        "http_status": got["http_status"],
        "final_url": got["final_url"],
        "error": got["error"],
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "extracted": detail,
        "limitations": [
            "A third-party reader projection is not a first-party platform API attestation.",
            "List pages expose only currently rendered detail links; infinite paging is not automated.",
            "Comment hints are not comment bodies; no comment or reply tree is claimed.",
        ],
    }
    (out / "ctrip-travel-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok" if got["error"] is None else "failed",
                      "bytes": len(raw), "sha256": result["sha256"],
                      "detail_url_count": detail["detail_url_count"], "complete": False}))
    return 0 if got["error"] is None else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Ctrip travel list or detail URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
