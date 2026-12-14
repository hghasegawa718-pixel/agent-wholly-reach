"""Read public Tencent QQ Channel guild feeds and posts via a public reader.

The direct site page issues a JS bot-check cookie challenge in this environment;
the third-party public reader renders the same public URLs without login. This
adapter saves raw markdown and a SHA-256 receipt, extracts post links/previews
from guild pages and title/body/view hints from post pages. No cookie, token,
login state or browser profile is used. Every result is bounded, complete=false.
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

SCHEMA = "research-qq-channel-v1"
POST_RE = re.compile(r"https://pd\.qq\.com/g/[^/\s)]+/post/[^/\s)?]+")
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


def parse_mode(url: str) -> str:
    return "post" if "/post/" in url else ("guild" if "pd.qq.com/g/" in url else "unknown")


def meta(markdown: str, key: str) -> str:
    prefix = key.lower() + ":"
    return next((x.split(":", 1)[1].strip() for x in markdown.splitlines()
                 if x.lower().startswith(prefix)), "")


def parse_post(markdown: str) -> dict[str, Any]:
    body_start = markdown.lower().find("markdown content:")
    body = markdown[body_start + len("markdown content:"):] if body_start >= 0 else markdown
    lines = [x.strip() for x in body.splitlines() if x.strip()]
    cleaned = []
    for line in lines:
        if line.startswith(("![", "[!")):
            continue
        if line.startswith("[") and "](https://pd.qq.com" in line:
            continue
        cleaned.append(line)
    views = re.findall(r"浏览\s*(\d+)", markdown)
    return {"title": meta(markdown, "title")[:300],
            "published_time": meta(markdown, "published time")[:80],
            "body_lines": cleaned[:300],
            "body_chars": sum(len(x) for x in cleaned[:300]),
            "view_hint": int(views[0]) if views else None}


def parse_guild(markdown: str) -> dict[str, Any]:
    posts = []
    for line in markdown.splitlines():
        links = POST_RE.findall(line)
        if not links:
            continue
        preview = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        preview = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", preview).strip()
        for link in links:
            posts.append({"url": link, "preview": preview[:500]})
    seen: set[str] = set()
    unique = []
    for row in posts:
        if row["url"] in seen:
            continue
        seen.add(row["url"])
        unique.append(row)
    return {"title": meta(markdown, "title")[:300],
            "posts": unique[:100], "post_count": len(unique)}


def run(args: argparse.Namespace) -> int:
    mode = parse_mode(args.url)
    if mode == "unknown":
        raise SystemExit("public pd.qq.com guild or post URL required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.url, args.proxy, args.timeout)
    text = got["raw"].decode("utf-8", "replace")
    (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
    parsed = {"post": parse_post, "guild": parse_guild}[mode](text)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "reader": got.get("reader") or READER,
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
        "mode": mode,
        "proxy_used": bool(args.proxy),
        "http_status": got["http_status"],
        "final_url": got["final_url"],
        "error": got["error"],
        "bytes": len(got["raw"]),
        "sha256": hashlib.sha256(got["raw"]).hexdigest(),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "extracted": parsed,
        "limitations": [
            "The direct site page may issue a JS bot-check challenge; this adapter uses a third-party public reader projection, not a first-party API attestation.",
            "Guild feeds and post bodies are the currently rendered sample; comments and member-only boards are not claimed.",
            "No user cookie, login state, token or browser profile is read.",
        ],
    }
    (out / "qq-channel-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": mode,
                      "status": "ok" if got["error"] is None else "failed",
                      "bytes": len(got["raw"]), "complete": False}))
    return 0 if got["error"] is None else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
