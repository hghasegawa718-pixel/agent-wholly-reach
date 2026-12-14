"""Read public Kuaishou video comments from the rendered desktop page.

Kuaishou's short-video page renders anonymous comments into the DOM even when
its GraphQL comment API is captcha-gated. This adapter opens the public page in
a fresh non-persistent browser with a normal desktop UA, extracts the rendered
comment items and saves the projection with SHA-256. No cookie, login state,
token or browser profile is read; no challenge is solved.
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

SCHEMA = "research-kuaishou-dom-comments-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
VIDEO_RE = re.compile(r"/short-video/([A-Za-z0-9]+)")
EXTRACT_JS = """(() => Array.from(document.querySelectorAll('.comment-item')).map(el => {
  const body = el.querySelector('.comment-item-content');
  const head = el.querySelector('.comment-item-body');
  return {
    text: body ? body.innerText.trim() : '',
    head: head ? head.innerText.trim().split('\\n')[0] : '',
    all: el.innerText.trim().slice(0, 2000)
  };
}))()"""


def video_id(value: str) -> str:
    match = VIDEO_RE.search(value or "")
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9]{8,40}", (value or "").strip()):
        return value.strip()
    raise SystemExit("provide a public Kuaishou short-video URL or id")


def capture(url: str, proxy: str | None, timeout: int, expands: int = 8) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "userAgent": UA,
        "actions": [
            {"type": "wait", "ms": 12000},
            {"type": "waitFor", "selector": ".comment-item", "timeout": 15000},
            {"type": "wait", "ms": 1500},
            {"type": "evaluate", "js": EXTRACT_JS, "label": "comments"},
            {"type": "evaluate",
             "js": "(() => Array.from(document.querySelectorAll('*')).filter(e => /查看更多回复/.test(e.innerText||'') && (e.innerText||'').length < 30).slice(0,10).map(e => ({tag:e.tagName, cls:String(e.className)})))()",
             "label": "expanders"},
        ]
    }
    expand_js = "(() => { const els = Array.from(document.querySelectorAll('.more-sub-expand')); els.forEach(e => e.click()); return els.length; })()"
    for index in range(max(0, expands)):
        task["actions"].append({"type": "evaluate", "js": expand_js, "label": f"expand-{index}"})
        task["actions"].append({"type": "wait", "ms": 1500})
    task["actions"].append({"type": "evaluate", "js": EXTRACT_JS, "label": "comments_expanded"})
    task["extract"] = {"text": True, "html": False, "title": True, "url": True}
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
            if "results" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def run(args: argparse.Namespace) -> int:
    vid = video_id(args.video_id or args.url)
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-dom-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(f"https://www.kuaishou.com/short-video/{vid}", args.proxy, args.timeout,
                      args.expands)
    retries = 0
    if not any(row.get("label") == "comments" and row.get("value") for row in browser.get("results") or []):
        retries = 1
        browser = capture(f"https://www.kuaishou.com/short-video/{vid}", args.proxy, args.timeout,
                          args.expands)
    receipts: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    expanders: list[dict[str, Any]] = []
    for row in browser.get("results") or []:
        label = row.get("label")
        value = row.get("value")
        raw = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
        path = out / f"{label or 'result'}.json"
        path.write_bytes(raw)
        receipts.append({"label": label, "file": path.name, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
        if label in ("comments", "comments_expanded") and isinstance(value, list):
            if label == "comments_expanded" or not comments:
                comments = value
        if label == "expanders" and isinstance(value, list):
            expanders = value
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": vid, "url": browser.get("url"), "title": browser.get("title"),
        "authentication": "none", "cookies_read": False, "automatic_retries": retries,
        "complete": False, "comments_read": len(comments),
        "expander_nodes": len(expanders),
        "comments": comments, "receipts": receipts,
        "browser_error": browser.get("error"),
        "limitations": ["DOM shows a bounded anonymous comment window; service totals and nested reply trees are not proven.",
                        "No cookie, token, login state or browser profile is read; no challenge is solved."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "video_id", "comments_read",
                                             "expander_nodes", "complete")}, ensure_ascii=True))
    return 0 if comments else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="public Kuaishou short-video URL")
    parser.add_argument("--video-id", help="bare Kuaishou video id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--expands", type=int, default=8,
                        help="maximum anonymous '查看更多回复' expansions")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
