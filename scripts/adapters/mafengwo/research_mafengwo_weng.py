"""Read public Mafengwo short notes through a third-party public page reader.

Direct anonymous HTTP receives a probe/verification shell in this environment.
The reader can render the public m.mafengwo.cn/weng/detail page; this adapter
saves raw markdown, a SHA-256 receipt and a bounded text/comment sample. No
login, cookie or profile is used and complete=false is always reported.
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

SCHEMA = "research-mafengwo-weng-v1"
WENG_RE = re.compile(r"(?:id=)?(\d{6,20})")
META_PREFIX = ("title:", "url source:", "final url:", "published time:",
               "markdown content:", "warning:")
VERIFY_MARKERS = ("C2WF946J0/probe.js", "CAPTCHA", "captcha", "考虑启用 JavaScript")


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    variants = [url]
    if url.startswith("https://m.mafengwo.cn/"):
        variants.append("http://" + url[len("https://"):])
    got: dict[str, Any] = {}
    for target in variants:
        got = fetch_reader(target, proxy, timeout, opener_factory=build_opener)
        got["target_url"] = target
        if got["status"] == "ok":
            break
    return {"http_status": got.get("http_status"), "final_url": got.get("final_url"),
            "raw": got.get("raw", b""), "error": got.get("error"),
            "reader": got.get("reader"), "reader_attempts": got.get("reader_attempts", []),
            "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
            "reader_target_variants": variants, "reader_target": got.get("target_url"),
            "truncated": got.get("truncated", False)}


def parse_weng(value: str) -> str | None:
    value = (value or "").strip()
    if value.isdigit():
        return value
    match = WENG_RE.search(value)
    return match.group(1) if match else None


def extract(markdown: str) -> dict[str, Any]:
    lines = [line.strip() for line in markdown.splitlines()]
    title = next((line.split(":", 1)[1].strip() for line in lines
                  if line.lower().startswith("title:")), "")
    bodies = [line for line in lines if line and len(line) <= 600
              and not line.lower().startswith(META_PREFIX)
              and not line.startswith(("![", "[!"))]
    comments = []
    for index, line in enumerate(bodies):
        if line.endswith("：") and index + 1 < len(bodies):
            nxt = bodies[index + 1]
            if nxt and not nxt.startswith(("![", "[")):
                comments.append({"author": line[:-1], "text": nxt[:300]})
    hint = re.findall(r"查看\s*(\d+)\s*条评论", markdown)
    return {"title": title[:300], "text_lines": bodies[:200],
            "text_chars": sum(len(x) for x in bodies[:200]),
            "comments": comments[:30], "comment_count": len(comments),
            "comment_hint": int(hint[0]) if hint else None,
            "verification_page": any(mark in markdown for mark in VERIFY_MARKERS)}


def run(args: argparse.Namespace) -> int:
    note_id = parse_weng(args.note or args.url)
    if not note_id:
        raise SystemExit("Mafengwo note ID required")
    # The public note page redirects to this canonical SSR path. Requesting it
    # directly avoids relying on the redirect when a reader renders the page.
    url = f"https://m.mafengwo.cn/mweng/wengdetailssr/weng?id={note_id}"
    fallback = f"https://m.mafengwo.cn/weng/detail?id={note_id}"
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(url, args.proxy, args.timeout)
    if got["error"] is not None or not got.get("raw"):
        got = fetch(fallback, args.proxy, args.timeout)
    text = got["raw"].decode("utf-8", "replace")
    (out / "reader.md").write_text(text, encoding="utf-8", errors="replace")
    detail = extract(text)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": url,
        "fallback_url": fallback,
        "reader_target": got.get("reader_target"),
        "reader_target_variants": got.get("reader_target_variants", []),
        "reader": got.get("reader") or READER,
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
        "note_id": note_id,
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
        "extracted": detail,
        "limitations": [
            "The reader markdown is a third-party rendered projection, not a first-party API attestation.",
            "Visible comments are a bounded sample; a comment/reply tree is never claimed.",
            "Direct anonymous site HTTP returns a probe shell in this environment; no bypass is attempted.",
            "The canonical SSR path returns only the first two visible comments; page/comment_page parameters do not expose more.",
        ],
    }
    (out / "mafengwo-weng-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok" if got["error"] is None else "failed",
                      "bytes": len(got["raw"]), "sha256": result["sha256"],
                      "comment_count": detail["comment_count"], "complete": False}))
    return 0 if got["error"] is None and not detail["verification_page"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--note", help="Public note ID or URL")
    parser.add_argument("--url", help="Alias for --note")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
