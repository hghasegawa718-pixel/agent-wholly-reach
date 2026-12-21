"""Read a bounded public comment/reply sample from a Facebook post via Jina.

The reader is anonymous and stores a redacted copy of the returned Markdown.
Signed site parameters (__cft__/__tn__) and blob URLs are removed before any
bytes are written. Results are bounded samples, never a complete tree.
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
from pathlib import Path
import re

from research_jina_reader import (  # noqa: E402
    READER, build_opener, fetch_reader,
)
import time
import urllib.parse
import urllib.request
from typing import Any


SCHEMA = "research-facebook-jina-comments-v1"
TIME_LINK = re.compile(r"^\s*\*\s*\[([^\]]{1,24})\]\((https?://[^)]+)\)\s*$")
COUNT_HINT = re.compile(r"(?mi)^(\d[\d,]*)\s+comments\b")
LOGIN_MARKERS = ("You must log in", "Log in to continue", "Log into Facebook", "login_required")
PAGE_UNAVAILABLE = "This page isn't available right now"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("Expected an HTTPS public Facebook URL without credentials")
    if (parsed.hostname or "").casefold() not in {"facebook.com", "www.facebook.com", "m.facebook.com"}:
        raise ValueError("Expected a facebook.com post URL")
    return value.strip()


def redact(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if "blob:http" in line and line.strip().startswith("!["):
            continue
        line = re.sub(r"[?&]__cft__\[0\]=[^&\s)]*", "", line)
        line = re.sub(r"[?&]__tn__=[^&\s)]*", "", line)
        line = re.sub(r"[?&]__cft__\[0\]=[^&\s)\"]*", "", line)
        lines.append(line)
    return "\n".join(lines) + "\n"


def plain(label: str) -> str:
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", label).strip()


def parse(text: str) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines()]
    nodes: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        match = TIME_LINK.match(line)
        if not match:
            continue
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(match.group(2)).query)
        root = (query.get("comment_id") or [""])[0]
        reply = (query.get("reply_comment_id") or [""])[0]
        if not root and not reply:
            continue
        back = index - 1
        while back >= 0 and (
            not lines[back] or lines[back].startswith("![") or lines[back].isdigit()
        ):
            back -= 1
        body = plain(lines[back]) if back >= 0 else ""
        author_back = back - 1
        while author_back >= 0 and not lines[author_back]:
            author_back -= 1
        author = ""
        if author_back >= 0 and not lines[author_back].startswith("* ["):
            author = plain(lines[author_back])
        if not body and not author:
            continue
        node = {
            "id": reply or root,
            "parent_id": root if reply else None,
            "author": author,
            "body": body,
            "time_label": match.group(1),
        }
        if not any(existing["id"] == node["id"] for existing in nodes):
            nodes.append(node)
    hint_match = COUNT_HINT.search(text)
    hint = int(hint_match.group(1).replace(",", "")) if hint_match else None
    return {
        "nodes": nodes,
        "comment_count_hint": hint,
        "login_wall": any(marker in text for marker in LOGIN_MARKERS),
    }


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    return fetch_reader(url, proxy, timeout, opener_factory=build_opener,
                        max_bytes=4 * 1024 * 1024)


def run(args: argparse.Namespace) -> int:
    url = canonical_url(args.url)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    raw, text, status, stop_reason = b"", "", "failed", "fetch_not_attempted"
    reader_attempts: list[dict[str, Any]] = []
    reader_endpoint = None
    endpoint_failover_attempts = 0
    for attempt in range(2):
        got = fetch(url, args.proxy, args.timeout)
        reader_attempts.extend(got.get("reader_attempts", []))
        endpoint_failover_attempts += got.get("endpoint_failover_attempts", 0)
        if got["status"] == "ok":
            raw = got["raw"]
            text = raw.decode("utf-8", "replace")
            reader_endpoint = got.get("reader")
            status, stop_reason = "ok", "reader_text_received"
        else:
            raw, text = b"", ""
            status, stop_reason = "failed", got.get("error") or "reader_error"
        if status != "ok" or PAGE_UNAVAILABLE not in text:
            break
        if attempt == 0:
            time.sleep(3)
        else:
            status, stop_reason = "unavailable", "reader_page_unavailable"
    redacted = redact(text)
    (output / "jina-redacted.txt").write_text(redacted, encoding="utf-8")
    parsed = parse(text) if text else {"nodes": [], "comment_count_hint": None, "login_wall": False}
    roots = [n for n in parsed["nodes"] if not n["parent_id"]]
    replies = [n for n in parsed["nodes"] if n["parent_id"]]
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "stop_reason": stop_reason,
        "source_url": url,
        "reader": reader_endpoint or READER,
        "reader_attempts": reader_attempts,
        "endpoint_failover_attempts": endpoint_failover_attempts,
        "anonymous": True,
        "user_cookie_or_profile_used": False,
        "proxy_used": bool(args.proxy),
        "raw_sha256": sha256(raw),
        "redacted_path": "jina-redacted.txt",
        "comment_count_hint": parsed["comment_count_hint"],
        "login_wall_visible": parsed["login_wall"],
        "unique_nodes": len(parsed["nodes"]),
        "root_samples": len(roots),
        "reply_samples": len(replies),
        "nodes": parsed["nodes"],
        "complete": False,
        "limits": [
            "The public reader returns a rendered sample; the platform hint is not coverage proof.",
            "Most Relevant sorting may filter replies, and nested reply-to-reply chains are not claimed.",
            "Signed site parameters and blob URLs are redacted before storage.",
        ],
    }
    if parsed["login_wall"]:
        result["status"] = "login_wall"
        result["stop_reason"] = "login_wall_visible"
    (output / "facebook-jina-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"status": result["status"], "nodes": result["unique_nodes"],
                      "hint": result["comment_count_hint"], "complete": False}, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Facebook post URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())

