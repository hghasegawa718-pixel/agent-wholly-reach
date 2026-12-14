"""Bounded Douyin comments from the page's own signed request stream.

A fresh non-persistent browser loads the public video, then scrolls the site's
own route container. The page issues its own signed comment/list requests; the
bridge records only URL, status and public response body from the same-origin
page context. No Cookie value, token, login state or browser profile is read.
Reply expansion buttons are observed but not used because the anonymous page
shows a login cover; embedded replies are preserved when present.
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
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import (bridge_path, file_sha256, node_executable,  # noqa: E402
                                   playwright_modules, utc_now)

SCHEMA = "research-douyin-native-scroll-v1"

PATCH_JS = r"""(() => {
  if (window.__dyCommentCap) return 'already';
  window.__dyCommentCap = [];
  const keep = (url, status, text) => {
    if (/\/aweme\/v1\/web\/comment\/list/.test(String(url || '')))
      window.__dyCommentCap.push({url: String(url), status: status, text: String(text || '').slice(0, 200000)});
  };
  const of = window.fetch;
  window.fetch = async function (...args) {
    let url = '';
    try { url = typeof args[0] === 'string' ? args[0] : ((args[0] && args[0].url) || ''); } catch (e) {}
    const response = await of.apply(this, args);
    try { const text = await response.clone().text(); keep(url, response.status, text); } catch (e) {}
    return response;
  };
  const oo = XMLHttpRequest.prototype.open, os = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    this.__dyUrl = url; return oo.apply(this, [method, url, ...rest]);
  };
  XMLHttpRequest.prototype.send = function (body) {
    const self = this;
    this.addEventListener('load', () => keep(self.__dyUrl, self.status, self.responseText), {once: true});
    return os.call(this, body);
  };
  return 'patched';
})()"""

SCROLL_JS = r"""(async (steps) => {
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const el = document.querySelector('.parent-route-container') || document.scrollingElement;
  const out = [];
  for (let i = 0; i < steps; i++) {
    if (el) el.scrollTop = el.scrollHeight;
    window.scrollTo(0, document.body.scrollHeight);
    await sleep(900);
    out.push({step: i + 1, captures: window.__dyCommentCap.length, scrollTop: el ? el.scrollTop : null});
  }
  return {steps: out, captures: window.__dyCommentCap.length};
})(%d)"""

REPORT_JS = r"""(() => JSON.stringify({
  captures: window.__dyCommentCap || [],
  title: document.title || null,
  url: location.href,
  login_cover: !!document.querySelector('.video-comment-cover'),
  reply_expand_buttons: document.querySelectorAll('button.comment-reply-expand-btn').length,
}))()"""


def run_browser(url: str, steps: int, timeout: int, proxy: str | None) -> dict:
    task = {
        "url": url,
        "persist": False,
        "headless": True,
        "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000,
        "actions": [
            {"type": "evaluate", "js": PATCH_JS, "label": "patch"},
            {"type": "wait", "ms": 5000},
            {"type": "evaluate", "js": SCROLL_JS % int(steps), "label": "scroll"},
            {"type": "wait", "ms": 1500},
            {"type": "evaluate", "js": REPORT_JS, "label": "report"},
        ],
        "extract": {"title": False, "url": False, "text": False, "html": False, "links": False},
    }
    if proxy:
        task["proxy"] = proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False),
        text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=timeout + 90, check=False, env=env,
    )
    lines = [line for line in process.stdout.splitlines() if line.strip().startswith("{")]
    parsed = None
    for line in reversed(lines):
        try:
            value = json.loads(line)
            if "results" in value:
                parsed = value
                break
        except ValueError:
            continue
    if parsed is None:
        return {"error": "bridge_unparseable", "stderr": process.stderr[-1200:]}
    if not parsed.get("ok"):
        return {"error": "bridge_failed", "bridge_error": parsed.get("error")}
    for item in parsed.get("results") or []:
        if item.get("label") == "report":
            value = item.get("value")
            if isinstance(value, dict):
                return value
            if isinstance(value, str):
                try:
                    return json.loads(value)
                except ValueError:
                    pass
            return {"error": "report_value_unavailable"}
    return {"error": "report_action_missing"}


def normalize(row: dict) -> dict:
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    replies = []
    for reply in row.get("reply_list") or []:
        if not isinstance(reply, dict):
            continue
        reply_user = reply.get("user") if isinstance(reply.get("user"), dict) else {}
        replies.append({
            "id": reply.get("cid") or reply.get("id"),
            "text": reply.get("text"),
            "author": reply_user.get("nickname"),
            "created_at": reply.get("create_time"),
            "likes": reply.get("digg_count"),
        })
    return {
        "id": row.get("cid") or row.get("id"),
        "text": row.get("text"),
        "author": user.get("nickname"),
        "author_id": user.get("uid"),
        "created_at": row.get("create_time"),
        "likes": row.get("digg_count"),
        "reply_count": row.get("reply_count"),
        "embedded_replies": replies,
    }


def run(args: argparse.Namespace) -> dict:
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-native-scroll-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    url = args.url.strip()
    if "/video/" not in url:
        return {"schema": SCHEMA, "status": "failed", "error": "public_douyin_video_url_required"}
    raw = run_browser(url, args.steps, args.timeout, args.proxy)
    out.mkdir(parents=True, exist_ok=True)
    raw_file = out / "douyin-native-scroll-raw.json"
    raw_file.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if raw.get("error"):
        result = {"schema": SCHEMA, "status": "failed", "error": raw["error"]}
    else:
        comments, seen = [], set()
        hints = []
        pages = []
        for capture in raw.get("captures") or []:
            try:
                payload = json.loads(capture.get("text") or "")
            except ValueError:
                continue
            if not isinstance(payload, dict):
                continue
            rows = payload.get("comments") or []
            pages.append({
                "url": capture.get("url"), "status": capture.get("status"),
                "rows": len(rows), "total": payload.get("total"),
                "has_more": payload.get("has_more"), "cursor": payload.get("cursor"),
            })
            if isinstance(payload.get("total"), int):
                hints.append(payload["total"])
            for row in rows:
                if not isinstance(row, dict):
                    continue
                item = normalize(row)
                key = item.get("id") or json.dumps(item, sort_keys=True, ensure_ascii=False)
                if key not in seen:
                    seen.add(key)
                    comments.append(item)
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(),
            "status": "ok" if comments else "failed",
            "url": url, "route": "ephemeral_browser_site_signed_comment_stream",
            "authentication": "none", "cookies_read": False, "cookie_values_persisted": False,
            "browser_profile_used": False, "proxy_used": bool(args.proxy),
            "automatic_retries": 0,
            "page_title": raw.get("title"), "page_url": raw.get("url"),
            "login_cover_present": bool(raw.get("login_cover")),
            "reply_expand_buttons": raw.get("reply_expand_buttons"),
            "scroll_steps": args.steps, "pages_read": len(pages), "page_receipts": pages,
            "comments_returned": len(comments),
            "embedded_replies_returned": sum(len(row.get("embedded_replies") or []) for row in comments),
            "comment_count_hint": hints[-1] if hints else None,
            "comments": comments,
            "complete": False,
            "tool": {"name": "douyin-native-scroll", "read_only": True},
            "files": [{"relative_path": raw_file.name, "bytes": raw_file.stat().st_size,
                       "sha256": file_sha256(raw_file)}],
            "limitations": [
                "Only same-origin public comment/list responses issued by the page during scrolling are retained.",
                "No Cookie value, token, login state or browser profile is read.",
                "Reply expansion is behind the anonymous login cover; embedded replies are service previews only.",
                "Platform total counts are hints and do not prove the same number of comments was read.",
            ],
        }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=150)
    parser.add_argument("--proxy")
    args = parser.parse_args()
    if not 1 <= args.steps <= 120 or not 60 <= args.timeout <= 600:
        parser.error("steps 1-120 and timeout 60-600 seconds required")
    result = run(args)
    print(json.dumps({key: result.get(key) for key in
                      ("schema", "status", "pages_read", "comments_returned", "comment_count_hint",
                       "login_cover_present", "complete", "error")}, ensure_ascii=True))
    return 0 if result.get("status") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
