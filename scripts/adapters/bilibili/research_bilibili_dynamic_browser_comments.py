"""Read B站 dynamic comments through the site's own WBI-signed browser request.

Direct `reply/main` may return HTTP 412 for anonymous clients. The public
dynamic page issues its own `reply/wbi/main` request with site-generated WBI
parameters; this adapter captures that response in a fresh non-persistent
browser. No cookie, token or browser profile is read. Counts are hints and the
result stays complete=false.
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
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-bilibili-dynamic-browser-comments-v1"
PAGE = "https://www.bilibili.com/opus/{dynamic_id}"
DIGITS = re.compile(r"\d{8,25}")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def dynamic_id(value: str) -> str:
    match = DIGITS.search(value or "")
    if not match:
        raise SystemExit("provide a public B站 dynamic id or opus URL")
    return match.group(0)


def project(row: dict[str, Any]) -> dict[str, Any]:
    content = row.get("content") or {}
    replies = []
    for child in row.get("replies") or []:
        if isinstance(child, dict):
            child_content = child.get("content") or {}
            replies.append({"rpid": child.get("rpid"),
                            "text": child_content.get("message"),
                            "author": ((child.get("member") or {}).get("uname"))})
    return {
        "rpid": row.get("rpid"),
        "text": content.get("message"),
        "author": ((row.get("member") or {}).get("uname")),
        "time": row.get("ctime"),
        "like_hint": row.get("like"),
        "replies": replies,
    }


def capture(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["reply/wbi/main", "reply/main"],
                           "maxEntries": 10, "maxBodyBytes": 4_000_000},
        "actions": [{"type": "wait", "ms": 10000},
                    {"type": "scroll", "y": 900}, {"type": "wait", "ms": 2000},
                    {"type": "scroll", "y": 1800}, {"type": "wait", "ms": 2000}],
        "extract": {"text": True, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def run(args: argparse.Namespace) -> int:
    did = dynamic_id(args.dynamic_id or args.url)
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dynamic-browser-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(PAGE.format(dynamic_id=did), args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    seen: set[str] = set()
    hint = None
    for index, net in enumerate(browser.get("network") or []):
        body = net.get("body") or ""
        if not body:
            continue
        path = out / f"reply-{index + 1}.json"
        path.write_text(body, encoding="utf-8", errors="replace")
        raw = body.encode("utf-8")
        receipts.append({"url": str(net.get("url", ""))[:400], "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest(), "raw_file": path.name})
        try:
            payload = json.loads(body)
        except ValueError:
            continue
        data = payload.get("data") or {}
        cursor = data.get("cursor") or {}
        hint = cursor.get("all_count") if hint is None else hint
        for row in data.get("replies") or []:
            if not isinstance(row, dict):
                continue
            item = project(row)
            key = str(item["rpid"])
            if key and key not in seen:
                seen.add(key)
                comments.append(item)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "dynamic_id": did,
        "authentication": "none", "cookies_read": False, "automatic_retries": 0,
        "complete": False, "comment_count_hint": hint, "roots_read": len(comments),
        "replies_read": sum(len(c["replies"]) for c in comments),
        "comments": comments, "receipts": receipts,
        "browser_error": browser.get("error"),
        "limitations": ["Site-initiated anonymous WBI window; visible count may be far below the service hint.",
                        "No cookie, token, profile or direct 412 replay is used."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "dynamic_id", "roots_read",
                                             "replies_read", "comment_count_hint", "complete")},
                     ensure_ascii=True))
    return 0 if comments else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dynamic-id", help="public B站 dynamic id")
    parser.add_argument("--url", help="public opus/dynamic URL containing the id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
