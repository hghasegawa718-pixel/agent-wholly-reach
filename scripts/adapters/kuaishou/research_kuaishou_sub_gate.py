"""Record and project the anonymous Kuaishou sub-comment window from the site's own UI.

A fresh non-persistent browser opens a public short video with a normal desktop
UA, waits for rendered comments, then clicks every ``.more-sub-expand`` control.
The page's own GraphQL requests and responses are retained with digests. No
login, captcha solve, cookie read, token read or profile reuse is involved.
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

SCHEMA = "research-kuaishou-sub-gate-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
VIDEO = re.compile(r"^https://www\.kuaishou\.com/short-video/[A-Za-z0-9]+")
EXPAND_JS = "(()=>{const e=[...document.querySelectorAll('.more-sub-expand')];e.forEach(x=>x.click());return 'clicked:'+e.length;})()"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def capture(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        "proxy": proxy, "userAgent": UA,
        "captureNetwork": {"requests": True, "requestBody": True, "headerNames": True,
                           "urlIncludes": ["graphql"], "maxEntries": 60,
                           "maxBodyBytes": 400000},
        "actions": [{"type": "wait", "ms": 15000},
                    {"type": "evaluate", "js": EXPAND_JS, "label": "expand"},
                    {"type": "wait", "ms": 10000}],
        "extract": {"text": False, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([node_executable(), str(bridge_path())],
                          input=json.dumps(task, ensure_ascii=False), text=True,
                          encoding="utf-8", errors="replace", capture_output=True,
                          timeout=timeout + 100, check=False, env=env)
    for line in reversed(proc.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": proc.stderr[-1000:]}


def summarize(browser: dict[str, Any], out: Path) -> dict[str, Any]:
    receipts: list[dict[str, Any]] = []
    sub_requests = 0
    sub_rows = 0
    captcha_present = False
    expand_value = None
    pending_roots: list[str] = []
    sub_comments: list[dict[str, Any]] = []
    seen_children: set[str] = set()
    sub_cursors: list[str] = []
    for row in browser.get("results") or []:
        if row.get("label") == "expand":
            expand_value = row.get("value")
    for index, net in enumerate(browser.get("network") or []):
        body = net.get("body") or ""
        if not body:
            continue
        path = out / f"graphql-{index + 1}.json"
        path.write_text(body, encoding="utf-8", errors="replace")
        raw = body.encode("utf-8")
        receipt = {"index": index + 1, "kind": net.get("kind"), "raw_file": path.name,
                   "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if net.get("kind") == "request":
            try:
                request = json.loads(body)
                receipt["operation_name"] = request.get("operationName")
                receipt["variable_names"] = sorted((request.get("variables") or {}).keys())
                if request.get("operationName") == "visionSubCommentList":
                    sub_requests += 1
                    pending_roots.append(str(
                        (request.get("variables") or {}).get("rootCommentId") or ""))
            except ValueError:
                pass
        else:
            try:
                payload = json.loads(body)
                data = payload.get("data") or {}
                for key, value in data.items():
                    if key == "visionVideoDetail" and isinstance(value, dict) and value.get("captcha"):
                        captcha_present = True
                    if key == "visionSubCommentList" and isinstance(value, dict):
                        parent = pending_roots.pop(0) if pending_roots else ""
                        sub_cursors.append(str(value.get("pcursorV2") or value.get("pcursor") or ""))
                        for field in ("subComments", "subCommentsV2"):
                            rows = value.get(field)
                            if not isinstance(rows, list):
                                continue
                            sub_rows += len(rows)
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                child_id = str(row.get("commentId") or "")
                                if not child_id or child_id in seen_children:
                                    continue
                                seen_children.add(child_id)
                                sub_comments.append({
                                    "comment_id": child_id,
                                    "root_comment_id": parent,
                                    "author": row.get("authorName"),
                                    "body": row.get("content"),
                                    "reply_to_user": row.get("replyToUserName"),
                                    "timestamp": row.get("timestamp"),
                                    "source_field": field,
                                })
            except ValueError:
                pass
        receipts.append(receipt)
    return {"receipts": receipts, "sub_comment_requests": sub_requests,
            "sub_comment_rows": sub_rows, "sub_comments": sub_comments,
            "sub_comment_cursors": sub_cursors,
            "sub_comment_cursor_states": sorted(set(sub_cursors)),
            "captcha_pointer_present": captcha_present,
            "expand_value": expand_value,
            "network_request_path_digest": hashlib.sha256(
                json.dumps([r.get("operation_name") for r in receipts
                            if r.get("kind") == "request"], ensure_ascii=False).encode()).hexdigest()}


def run(args: argparse.Namespace) -> int:
    url = (args.url or "").strip()
    if not VIDEO.match(url):
        raise SystemExit("a public https://www.kuaishou.com/short-video/<id> URL is required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-sub-gate-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(url, args.proxy, args.timeout)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "target_url": url.split("?")[0],
        "authentication": "none", "cookies_read": False, "header_values_written": False,
        "automatic_retries": 0, "complete": False,
        **summarize(browser, out),
        "browser_error": browser.get("error"),
        "limitations": [
            "The site's own sub-comment RPC is observed, not replayed with a fabricated signature.",
            "A site-issued response can expose subCommentsV2 rows with pcursorV2=no_more; that is a bounded exhausted window, not a complete platform tree.",
            "Some pages return empty sub-comment arrays with a captcha pointer; no captcha was solved or bypassed.",
            "Rendered root comments and embedded previews are not a full reply tree.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "sub_comment_requests",
                                             "sub_comment_rows", "captcha_pointer_present",
                                             "complete")}, ensure_ascii=True))
    return 0 if result["sub_comment_requests"] else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=60)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
