"""Read bounded public Instagram comments from a post page via Jina reader.

Anonymous only. Signed CDN query strings and image lines are removed before
storage. The returned comment ids are public permalink ids and the result is a
bounded visible sample, never a complete tree.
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
import urllib.parse
import urllib.request
from typing import Any


SCHEMA = "research-instagram-jina-comments-v1"
COMMENT_LINK = re.compile(r"/p/([A-Za-z0-9_-]{5,30})/c/(\d{8,25})/")
SHORTCODE_LINK = re.compile(r"instagram\.com/(?:p|reel)/([A-Za-z0-9_-]{5,30})/")
LOGIN_MARKERS = ("Log in", "Sign up", "login_required")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical_url(value: str) -> str:
    text = value.strip()
    parsed = urllib.parse.urlsplit(text)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("Expected an HTTPS public Instagram URL without credentials")
    if (parsed.hostname or "").casefold() not in {"instagram.com", "www.instagram.com"}:
        raise ValueError("Expected an instagram.com post URL")
    if not SHORTCODE_LINK.search(text):
        raise ValueError("Expected /p/<shortcode>/ or /reel/<shortcode>/")
    return text


def redact(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("!["):
            continue
        line = re.sub(r"\?[^\s)]+", "", line)
        lines.append(line)
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict[str, Any]:
    lines = [line.strip() for line in text.splitlines()]
    comments: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        match = COMMENT_LINK.search(line)
        if not match:
            continue
        shortcode, comment_id = match.groups()
        labels = re.findall(r"\[([^\]]{1,60})\]\(", line)
        author = labels[0] if labels else ""
        body = ""
        for forward in range(index + 1, min(index + 5, len(lines))):
            candidate = lines[forward]
            if not candidate or candidate in {"Like", "Reply"}:
                continue
            body = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", candidate).strip()
            break
        if not body:
            continue
        row = {
            "id": comment_id,
            "author": author,
            "text": body,
            "time_label": labels[-1] if len(labels) > 1 else None,
            "permalink": f"https://www.instagram.com/p/{shortcode}/c/{comment_id}/",
        }
        if not any(existing["id"] == row["id"] for existing in comments):
            comments.append(row)
    return {
        "shortcode": next(iter({m.group(1) for m in COMMENT_LINK.finditer(text)}), None),
        "comments": comments,
        "login_wall": any(marker in text for marker in LOGIN_MARKERS) and not comments,
    }


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    return fetch_reader(url, proxy, timeout, opener_factory=build_opener,
                        max_bytes=4 * 1024 * 1024)


def run(args: argparse.Namespace) -> int:
    url = canonical_url(args.url)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    separator = "&" if urllib.parse.urlsplit(url).query else "?"
    variants = [url]
    if getattr(args, "extra_sorts", False):
        variants.extend([url + separator + "sort=most_recent", url + separator + "sort=oldest"])
    raw, text = b"", ""
    all_rows: list[dict[str, Any]] = []
    variant_report: list[dict[str, Any]] = []
    status, stop_reason = "failed", "fetch_not_attempted"
    reader_attempts: list[dict[str, Any]] = []
    reader_endpoint = None
    endpoint_failover_attempts = 0
    for variant in variants:
        got = fetch(variant, args.proxy, args.timeout)
        reader_attempts.extend(got.get("reader_attempts", []))
        endpoint_failover_attempts += got.get("endpoint_failover_attempts", 0)
        if got["status"] != "ok":
            variant_report.append({"url": variant, "status": "failed",
                                   "stop_reason": got.get("error") or "reader_error"})
            continue
        current = got["raw"]
        current_text = current.decode("utf-8", "replace")
        reader_endpoint = got.get("reader") or reader_endpoint
        if not raw:
            raw, text = current, current_text
        parsed_variant = parse(current_text)
        before = len(all_rows)
        for row in parsed_variant["comments"]:
            if not any(existing["id"] == row["id"] for existing in all_rows):
                all_rows.append(row)
        variant_report.append({
            "url": variant,
            "status": "login_wall" if parsed_variant["login_wall"] else "ok",
            "comments": len(parsed_variant["comments"]),
            "new_unique": len(all_rows) - before,
            "sha256": sha256(current),
        })
        status, stop_reason = "ok", "reader_text_received"
        if not all_rows and parsed_variant["login_wall"]:
            status, stop_reason = "login_wall", "reader_login_wall"
    parsed = {"shortcode": (parse(text)["shortcode"] if text else None),
              "comments": all_rows,
              "login_wall": status == "login_wall"}
    (output / "jina-redacted.txt").write_text(redact(text), encoding="utf-8")
    if parsed["login_wall"]:
        status, stop_reason = "login_wall", "reader_login_wall"
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "stop_reason": stop_reason,
        "source_url": url,
        "shortcode": parsed["shortcode"],
        "reader": reader_endpoint or READER,
        "reader_attempts": reader_attempts,
        "endpoint_failover_attempts": endpoint_failover_attempts,
        "anonymous": True,
        "user_cookie_or_profile_used": False,
        "proxy_used": bool(args.proxy),
        "raw_sha256": sha256(raw),
        "redacted_path": "jina-redacted.txt",
        "variants": variant_report,
        "comments": parsed["comments"],
        "comment_count_hint": None,
        "unique_comments": len(parsed["comments"]),
        "login_wall_visible": parsed["login_wall"],
        "complete": False,
        "limits": [
            "The reader renders a bounded visible comment sample, not the platform's full comment set.",
            "Comment permalinks were separately observed to return a login wall; no reply expansion is claimed.",
            "Signed CDN parameters and image rows are removed before storage.",
        ],
    }
    (output / "instagram-jina-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"status": status, "shortcode": parsed["shortcode"],
                      "comments": result["unique_comments"], "complete": False}, ensure_ascii=False))
    return 0 if status == "ok" else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public Instagram /p/ or /reel/ URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--extra-sorts", action="store_true",
                        help="Merge most-recent and oldest reader renderings by comment id")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
