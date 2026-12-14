"""Read a public page through the third-party Jina reader, without login state.

The reader fetches public pages from its own network. This adapter never reads
user cookies, tokens or browser profiles, sends no credentials, performs one
request only, and preserves the returned markdown with a SHA-256 receipt. Text
extracted from Facebook permalink pages is a heuristic sample; a complete
comment or reply tree is never claimed.

When both official Reader endpoints fail (the mainland DNS case the reader module
documents), the adapter re-tries the same URL through ``research_fetch_shim`` with
the caller's own anonymous GET and then the archive, and reports which rung answered
as ``transport`` / ``fallback.via`` instead of returning a bare failure.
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
import urllib.parse
from pathlib import Path

from research_fetch_shim import fallback_brief, get_text  # noqa: E402
from research_jina_reader import (  # noqa: E402
    READER, build_opener, fetch_reader,
)

SCHEMA = "research-public-reader-v1"
BOILERPLATE = {
    "comment", "comments", "log in", "sign up", "forgot account?", "reply",
    "view 1 reply", "view replies", "see more", "share", "like", "loading",
}


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch(url: str, proxy: str | None, timeout: int) -> dict:
    got = fetch_reader(url, proxy, timeout, opener_factory=build_opener)
    result = {"status": got["status"], "http_status": got["http_status"],
              "final_url": got["final_url"], "text": got["text"],
              "bytes": got["bytes"], "error": got["error"],
              "reader": got["reader"], "reader_attempts": got["reader_attempts"],
              "endpoint_failover_attempts": got["endpoint_failover_attempts"],
              "truncated": got["truncated"], "transport": None, "fallback": None}
    if got["status"] == "ok" and got["text"]:
        result["transport"] = got["reader"] or READER
        return result
    # Both Reader endpoints refused: change route instead of returning the failure alone.
    rescue = get_text(url, timeout=timeout, want="text", proxy=proxy,
                      allow_jina=False, allow_wayback=True, allow_render=True)
    result["fallback"] = fallback_brief(rescue)
    if rescue.get("ok"):
        text = rescue.get("text") or ""
        result.update(status="ok", http_status=rescue.get("status"),
                      final_url=rescue.get("final_url") or url, text=text,
                      bytes=len(text.encode("utf-8")), error=None,
                      reader=rescue.get("via"), transport=rescue.get("via"))
    return result


def extract(markdown: str) -> dict:
    lines = [line.strip() for line in markdown.splitlines()]
    bodies = []
    for line in lines:
        if not line or len(line) > 500 or line.startswith(("[", "!", "#", "*", "---")):
            continue
        if line.lower() in BOILERPLATE or line.lower().startswith(("title:", "url source:", "warning:", "published time:", "markdown content:")):
            continue
        if re.fullmatch(r"[\d.万kK\s]+", line):
            continue
        bodies.append(line)
    reply_ids = sorted(set(re.findall(r"reply_comment_id=(\d+)", markdown)))
    return {"text_lines": bodies[:100], "reply_link_ids": reply_ids,
            "reply_link_count_hint": len(reply_ids),
            "extraction": "heuristic_visible_markdown_sample", "complete": False}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not re.match(r"^https?://", args.url):
        raise SystemExit("http(s) URL required")
    if args.proxy and not re.match(r"^https?://", args.proxy):
        raise SystemExit("proxy must be an http(s) URL")
    response = fetch(args.url, args.proxy, args.timeout)
    text = response["text"]
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "reader": response.get("reader") or READER,
        "reader_attempts": response.get("reader_attempts", []),
        "endpoint_failover_attempts": response.get("endpoint_failover_attempts", 0),
        "transport": response.get("transport"),
        "fallback": response.get("fallback"),
        "proxy_used": bool(args.proxy),
        "status": response["status"],
        "http_status": response["http_status"],
        "error": response["error"],
        "bytes": response["bytes"],
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "limitations": [
            "Jina reader is a third-party public fetch service; its markdown is an untrusted visible-page projection, not a platform API attestation.",
            "Extracted text lines and reply links are a bounded heuristic sample; no complete comment or reply tree is claimed.",
            "No user cookie, token, login state or browser profile is read; no credential is sent to the reader.",
        ],
    }
    if response["status"] == "ok":
        (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
        result["extracted"] = extract(text)
    (out / "public-reader-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "bytes", "sha256")},
                     ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public http(s) page URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
