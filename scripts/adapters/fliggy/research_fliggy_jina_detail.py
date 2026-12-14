"""Read a public Fliggy item detail page through Jina Reader as a fallback.

The direct browser route can hit an Alibaba slider verification. Jina Reader
fetches the same public URL with no login, cookie, token or browser profile.
This adapter saves the raw reader markdown with SHA-256 and projects only the
title, visible section headings and short body excerpts. Fliggy reviews are
rendered after reader capture, so the result never claims review coverage.
All results are bounded and complete=false.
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
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_jina_reader import fetch_reader  # noqa: E402

SCHEMA = "research-fliggy-jina-detail-v1"
ITEM_RE = re.compile(r"[?&]id=(\d+)")
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def item_id(value: str) -> str:
    match = ITEM_RE.search(value or "")
    if match:
        return match.group(1)
    if re.fullmatch(r"\d{6,20}", (value or "").strip()):
        return value.strip()
    raise SystemExit("provide a public Fliggy item URL or numeric item id")


def project(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    title = ""
    for line in lines[:20]:
        if line.startswith("Title: "):
            title = line[7:].strip()
            break
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            if current and current["excerpt"]:
                sections.append(current)
            current = {"heading": match.group(1).strip(), "excerpt": []}
            continue
        if current is None or len(current["excerpt"]) >= 3:
            continue
        clean = IMAGE_RE.sub("", line).strip()
        if clean and not clean.startswith(("URL Source:", "Final URL:", "Markdown Content:")):
            current["excerpt"].append(clean[:240])
    if current and current["excerpt"]:
        sections.append(current)
    review_hint = None
    for match in re.finditer(r"累计评价\s*(\d+)", text):
        review_hint = int(match.group(1))
        break
    return {
        "title": title, "sections": sections[:40],
        "review_count_hint": review_hint,
        "reviews": [], "review_projection": "reader_output_has_no_comment_nodes",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if args.proxy and not PROXY_RE.fullmatch(args.proxy):
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "bad_proxy"}, ensure_ascii=True))
        return 2
    item = item_id(args.item)
    out = Path(args.output_dir).resolve()
    marker = out / "fliggy-jina-detail-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    fetched = fetch_reader(f"https://traveldetail.fliggy.com/item.htm?id={item}",
                           args.proxy, args.timeout)
    out.mkdir(parents=True, exist_ok=True)
    raw_path = out / "reader.md"
    raw_path.write_bytes(fetched["raw"])
    projected = project(fetched["text"]) if fetched["status"] == "ok" else {
        "title": "", "sections": [], "review_count_hint": None,
        "reviews": [], "review_projection": "fetch_failed",
    }
    receipt = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "item_id": item,
        "public_url": f"https://traveldetail.fliggy.com/item.htm?id={item}",
        "status": fetched["status"], "http_status": fetched["http_status"],
        "reader": fetched["reader"], "reader_attempts": fetched["reader_attempts"],
        "raw_file": raw_path.name, "raw_bytes": fetched["bytes"],
        "raw_sha256": hashlib.sha256(fetched["raw"]).hexdigest(),
        "error": fetched["error"], "projected": projected,
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "Jina Reader output is a bounded projection of a public page.",
            "Fliggy comment nodes load after reader capture; no review tree is claimed.",
            "A successful detail fetch does not prove review coverage or current prices.",
        ],
    }
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in (
        "schema", "item_id", "status", "http_status", "raw_bytes")}, ensure_ascii=True))
    return 0 if fetched["status"] == "ok" else 3


if __name__ == "__main__":
    raise SystemExit(main())
