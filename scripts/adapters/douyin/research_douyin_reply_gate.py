"""Record whether anonymous Douyin reply expansion issues a public RPC.

A fresh non-persistent browser opens a public video. The adapter attempts the
page's own ``comment-reply-expand-btn`` by a normal bridge click and by a DOM
click, then reports whether any ``comment/list/reply`` request was issued.
No cookie, token, header value or browser profile is read; URL query values
are never written. All results remain bounded and complete=false.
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
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-douyin-reply-gate-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
VIDEO = re.compile(r"^https://www\.douyin\.com/video/\d+")

STATE_JS = r'''(()=>JSON.stringify({
 login_overlay:/登录后即可参与互动讨论|请先登录后发表评论/.test(document.body.innerText),
 expand_buttons:[...document.querySelectorAll('button.comment-reply-expand-btn')].length,
 expand_labels:[...document.querySelectorAll('button.comment-reply-expand-btn')].slice(0,10).map(e=>(e.innerText||'').trim())
}))()'''
DOM_CLICK_JS = r'''(()=>{const b=[...document.querySelectorAll('button.comment-reply-expand-btn')];if(!b.length)return 'none';b[0].click();return 'clicked:'+b.length;})()'''


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def probe(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["comment/list"],
                           "maxEntries": 30, "maxBodyBytes": 100000},
        "actions": [
            {"type": "wait", "ms": 9000},
            {"type": "evaluate", "js": STATE_JS, "label": "before"},
            {"type": "click", "selector": "button.comment-reply-expand-btn",
             "required": False},
            {"type": "wait", "ms": 4000},
            {"type": "evaluate", "js": DOM_CLICK_JS, "label": "dom_click"},
            {"type": "wait", "ms": 5000},
            {"type": "evaluate", "js": STATE_JS, "label": "after"},
        ],
        "extract": {"text": False, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([node_executable(), str(bridge_path())],
                          input=json.dumps(task, ensure_ascii=False), text=True,
                          encoding="utf-8", errors="replace", capture_output=True,
                          timeout=timeout + 90, check=False, env=env)
    for line in reversed(proc.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": proc.stderr[-1000:]}


def labeled_state(browser: dict[str, Any], label: str) -> dict[str, Any]:
    for row in browser.get("results") or []:
        if row.get("label") != label:
            continue
        value = row.get("value")
        if isinstance(value, str):
            try:
                return json.loads(value)
            except ValueError:
                return {"raw": value[:300]}
        if isinstance(value, dict):
            return value
    return {}


def summarize(browser: dict[str, Any]) -> dict[str, Any]:
    paths = Counter()
    for net in browser.get("network") or []:
        if net.get("kind") != "request":
            continue
        path = urlsplit(str(net.get("url", ""))).path
        paths[path] += 1
    reply_paths = {path: count for path, count in paths.items()
                   if path.endswith("/comment/list/reply/")}
    main_paths = {path: count for path, count in paths.items()
                  if path.endswith("/comment/list/") and not path.endswith("/reply/")}
    click_results = {row.get("label"): row for row in browser.get("results") or []
                     if row.get("label") in ("before", "dom_click", "after")}
    physical = next((row for row in browser.get("results") or []
                     if row.get("action") == "click"), {})
    return {
        "request_paths": dict(sorted(paths.items())),
        "main_comment_requests": sum(main_paths.values()),
        "reply_requests": sum(reply_paths.values()),
        "reply_request_paths": reply_paths,
        "before": labeled_state(browser, "before"),
        "after": labeled_state(browser, "after"),
        "dom_click": (click_results.get("dom_click") or {}).get("value"),
        "physical_click_ok": bool(physical.get("ok")),
        "physical_click_error": (physical.get("error") or "")[:300] or None,
        "request_path_digest": hashlib.sha256(
            json.dumps(sorted(paths.items()), ensure_ascii=False).encode("utf-8")).hexdigest(),
    }


def run(args: argparse.Namespace) -> int:
    url = (args.url or "").strip()
    if not VIDEO.match(url):
        raise SystemExit("a public https://www.douyin.com/video/<id> URL is required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-reply-gate-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = probe(url, args.proxy, args.timeout)
    summary = summarize(browser)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "target_url": url.split("?")[0],
        "authentication": "none", "cookies_read": False,
        "cookie_values_written": False, "header_values_written": False,
        "url_query_values_written": False, "automatic_retries": 0,
        "complete": False, **summary,
        "browser_error": browser.get("error"),
        "limitations": [
            "Only same-origin public comment request paths are retained; query values and tokens are discarded.",
            "A missing reply request after both clicks bounds this anonymous page, it does not prove the endpoint is globally unavailable.",
            "No login, captcha bypass, cookie read, token read or identity rotation was used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "main_comment_requests", "reply_requests",
                                             "physical_click_ok", "dom_click", "complete")},
                     ensure_ascii=True))
    return 0 if result["main_comment_requests"] else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
