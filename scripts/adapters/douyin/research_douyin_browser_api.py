"""Read public Douyin comments through the page's own same-origin fetch.

An ephemeral browser loads a public video with no saved profile. JavaScript
running on douyin.com then calls the site's public comment-list endpoint with
the site's own session and request context. No cookie value, token or login
state is read, exported or reused. Reply threads remain a bounded embedded
sample; the separate reply endpoint is not claimed to work.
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
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
from _browser_runtime import MissingRuntime, browser_exe
from research_xhs_browser import PW_MJS, _node_exe, _node_modules  # noqa: E402

SCHEMA = "research-douyin-browser-api-v1"

FETCH_JS = r'''(async () => {
  const pages = Number(PAGES), count = Number(COUNT), id = AWEME_ID;
  const out = [];
  let cursor = 0;
  for (let i = 0; i < pages; i++) {
    const url = "/aweme/v1/web/comment/list/?aid=6383&device_platform=webapp&aweme_id=" +
      encodeURIComponent(id) + "&cursor=" + cursor + "&count=" + count;
    let payload;
    try {
      const response = await fetch(url, {credentials: "include"});
      payload = await response.json();
    } catch (e) {
      out.push({page: i + 1, cursor: cursor, error: String(e).slice(0, 160)});
      break;
    }
    const rows = payload.comments || [];
    out.push({
      page: i + 1, cursor: cursor, status_code: payload.status_code,
      has_more: payload.has_more, total_hint: payload.total,
      next_cursor: payload.cursor,
      comments: rows.map((c) => ({
        id: c.cid || c.id || null,
        text: c.text || null,
        create_time: c.create_time || null,
        likes: c.digg_count || null,
        reply_count: c.reply_count || null,
        author: c.user ? {
          nickname: c.user.nickname || null,
          unique_id: c.user.unique_id || null,
          uid: c.user.uid || null,
        } : null,
        embedded_replies: (c.reply_list || []).map((r) => ({
          id: r.cid || r.id || null,
          text: r.text || null,
          create_time: r.create_time || null,
          likes: r.digg_count || null,
          author: r.user ? {nickname: r.user.nickname || null,
                            unique_id: r.user.unique_id || null} : null,
        })),
      })),
    });
    if (!rows.length || !payload.has_more) break;
    const next = Number(payload.cursor);
    if (!Number.isFinite(next) || next <= cursor) break;
    cursor = next;
  }
  return JSON.stringify({pages: out, title: document.title || null, url: location.href});
})()'''


def video_id(value: str) -> str:
    text = value.strip()
    if re.fullmatch(r"[0-9]{1,25}", text):
        return text
    parsed = urlsplit(text)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("public_https_douyin_url_required")
    if (parsed.hostname or "").casefold() not in {"douyin.com", "www.douyin.com"}:
        raise ValueError("douyin_host_required")
    parts = [part for part in parsed.path.split("/") if part]
    for index, part in enumerate(parts):
        if part == "video" and index + 1 < len(parts) and re.fullmatch(r"[0-9]{1,25}", parts[index + 1]):
            return parts[index + 1]
    raise ValueError("video_id_not_found_in_url")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--pages", type=int, default=50)
    parser.add_argument("--count", type=int, default=5, help="Site-native page size observed in public page requests")
    parser.add_argument("--wait-ms", type=int, default=5000)
    parser.add_argument("--timeout", type=int, default=60000, help="Playwright timeout in milliseconds")
    parser.add_argument("--proxy", help="optional http(s)://host:port proxy")
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 50 or not 1 <= args.count <= 50:
        parser.error("pages 1-50 and count 1-50 required")
    if not 1000 <= args.wait_ms <= 30000 or not 30000 <= args.timeout <= 600000:
        parser.error("wait_ms 1000-30000 and timeout 30000-600000 ms required")
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-browser-api-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        vid = video_id(args.url)
        node = _node_exe()
        browser_path = str(browser_exe())
        modules = _node_modules()
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc) if isinstance(exc, MissingRuntime) else f"runtime_unavailable:{type(exc).__name__}"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    js = FETCH_JS.replace("PAGES", str(args.pages)).replace("COUNT", str(args.count)).replace("AWEME_ID", json.dumps(vid))
    task = {"url": f"https://www.douyin.com/video/{vid}", "headless": True, "persist": False,
            "waitUntil": "domcontentloaded", "timeout": args.timeout, "executablePath": browser_path,
            "actions": [{"type": "wait", "ms": args.wait_ms},
                        {"type": "evaluate", "js": js, "label": "comments"}],
            "extract": {"title": True, "url": True, "text": False}}
    if args.proxy:
        task["proxy"] = args.proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    stdout = stderr = ""
    browser = {}
    try:
        proc = subprocess.run([node, str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                              text=True, encoding="utf-8", errors="replace",
                              capture_output=True, timeout=(args.timeout // 1000) + 60, env=env)
        stdout, stderr = proc.stdout, proc.stderr
        browser = json.loads(stdout.strip()) if stdout.strip() else {}
    except Exception as exc:
        stderr += f"\nbridge_error:{type(exc).__name__}"
    (out / "browser-bridge-stdout.json").write_text(stdout, encoding="utf-8", errors="replace")
    (out / "browser-bridge-stderr.txt").write_text(stderr, encoding="utf-8", errors="replace")
    rows = next((r for r in browser.get("results") or []
                 if isinstance(r, dict) and r.get("label") == "comments"), {})
    try:
        value = json.loads(rows.get("value")) if isinstance(rows.get("value"), str) else {}
    except (ValueError, TypeError):
        value = {}
    pages = [p for p in value.get("pages", []) if isinstance(p, dict)]
    comments, seen = [], set()
    for page in pages:
        for row in page.get("comments") or []:
            if not isinstance(row, dict):
                continue
            key = row.get("id")
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            comments.append(row)
    hints = [p.get("total_hint") for p in pages if isinstance(p.get("total_hint"), int)]
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if comments else ("no_gain" if pages else "failed"),
        "video_id": vid, "route": "ephemeral_browser_same_origin_public_comment_api",
        "authentication": "none", "cookies_read": False, "profile_reused": False,
        "proxy_used": bool(args.proxy), "automatic_retries": 0,
        "title": value.get("title"), "page_receipts": pages,
        "comments_returned": len(comments), "replies_returned": sum(
            len(c.get("embedded_replies") or []) for c in comments),
        "total_hint": hints[-1] if hints else None, "comments": comments,
        "complete": False,
        "limitations": [
            "Only the public comment-list endpoint is called from an ephemeral page; no login state, cookie value or token is read.",
            "The separate native reply endpoint is not used; embedded replies are service previews and are not a complete reply tree.",
            "A public total hint does not prove the same number of comments was read; complete stays false.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "video_id", "comments_returned",
                                             "replies_returned", "total_hint", "complete")}, ensure_ascii=True))
    return 0 if result["status"] in {"ok", "no_gain"} else 2


if __name__ == "__main__":
    raise SystemExit(main())


