"""Standalone CLI for the first-party public Tumblr RSS reader.

HTML post pages can show a human-verification challenge. The first-party
/rss feed is a public, credential-free alternative with explicit coverage
limits: notes, complete reblog chains and archives are not supplied.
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
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from research_public_text import parse_tumblr_rss, read_tumblr_public_rss  # noqa: E402
from research_agent_reach_setup import (  # noqa: E402
    bundled_node,
    find_browser,
    runtime_environment,
)


SCHEMA = "research-tumblr-public-rss-v1"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def browser_rss(blog, timeout, proxy=None):
    """Read a first-party RSS document through the bundled browser bridge."""
    skill_root = _SKILL_ROOT
    bridge = skill_root / "assets" / "browser-bridge" / "pw.mjs"
    if not bridge.is_file():
        return {
            "receipt": {"outcome": "browser_bridge_unavailable", "status": None},
            "content": None,
            "complete": False,
        }
    browser = find_browser()
    node = bundled_node() or shutil.which("node")
    if not browser or not node:
        return {
            "receipt": {"outcome": "browser_runtime_unavailable", "status": None},
            "content": None,
            "complete": False,
        }
    url = f"https://{blog}.tumblr.com/rss"
    task = {
        "url": url,
        "headless": True,
        "persist": False,
        "proxy": proxy,
        "timeout": timeout * 1000,
        "actions": [
            {"type": "evaluate", "js": "document.documentElement.outerHTML",
             "label": "xml"},
            {"type": "evaluate", "js": "document.body ? document.body.innerText : ''",
             "label": "text"},
        ],
        "extract": {"text": False, "title": False, "url": True},
    }
    env = runtime_environment(os.environ.copy())
    completed = subprocess.run(
        [str(node), str(bridge)],
        input=json.dumps(task, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=timeout + 30,
    )
    try:
        output = json.loads(completed.stdout)
    except json.JSONDecodeError:
        output = {}
    values = {}
    for row in output.get("results", []):
        if row.get("ok"):
            values[row.get("label")] = row.get("value")
    receipt = {
        "url": url,
        "method": "GET",
        "authentication": "none",
        "route": "bundled_browser_first_party_rss",
        "redirects_followed": None,
        "status": None,
        "outcome": "no_content_returned",
        "requested_at": utc_now(),
    }
    for candidate in (values.get("xml"), values.get("text")):
        if not isinstance(candidate, str) or "<item" not in candidate:
            continue
        try:
            content = parse_tumblr_rss(candidate, url)
        except (ValueError, SyntaxError):
            continue
        receipt.update(outcome="content_read", sha256=hashlib.sha256(
            candidate.encode("utf-8")).hexdigest(),
            bytes_read=len(candidate.encode("utf-8")))
        return {"receipt": receipt, "content": content, "complete": False}
    return {"receipt": receipt, "content": None, "complete": False}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--blog", required=True, help="Public Tumblr blog name")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--browser-fallback", action="store_true",
                        help="Use the bundled browser bridge when direct RSS fails")
    parser.add_argument("--reuse-existing", action="store_true")
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy for this route")
    args = parser.parse_args(argv)
    output = Path(args.output_dir).resolve()
    marker = output / "tumblr-rss-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    try:
        result = read_tumblr_public_rss(args.blog, proxy=args.proxy)
        if (
            args.browser_fallback
            and not result.get("content")
            and (result.get("receipt") or {}).get("outcome") != "invalid_input_or_local_error"
        ):
            result = browser_rss(args.blog, args.timeout, proxy=args.proxy)
    except (ValueError, OSError) as exc:
        result = {
            "receipt": {"url": f"https://{args.blog}.tumblr.com/rss",
                        "outcome": "invalid_input_or_local_error",
                        "error_type": type(exc).__name__},
            "content": None,
            "complete": False,
        }
    content = result.get("content")
    status = "ok" if content and content.get("returned_count") else (
        "no_gain" if content else "failed"
    )
    receipt_path = output / "tumblr-rss-receipt.json"
    receipt_path.write_text(
        json.dumps(result.get("receipt"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    summary = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "proxy_used": bool(args.proxy),
        "blog": args.blog,
        "source_url": f"https://{args.blog}.tumblr.com/rss",
        "receipt": result.get("receipt"),
        "posts": (content or {}).get("posts"),
        "returned_count": (content or {}).get("returned_count"),
        "feed_title": (content or {}).get("feed_title"),
        "pagination": (content or {}).get("pagination"),
        "limitations": (content or {}).get("limitations"),
        "automatic_retries": 0,
        "tool": {"name": "tumblr-first-party-rss", "read_only": True},
        "files": [{
            "relative_path": receipt_path.name,
            "bytes": receipt_path.stat().st_size,
            "sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
        }],
    }
    marker.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=True))
    return 0 if status in {"ok", "no_gain"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
