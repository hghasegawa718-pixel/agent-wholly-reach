"""Read public Tumblr notes/replies through the site's own anonymous page API.

The public HTML note pane uses ``window.tumblr.apiFetch`` on the post page.
That in-page client receives a site-issued anonymous session; no user cookie,
login state, browser profile or API key is read or stored. Pagination follows
the server-provided ``links.next.href`` (before_timestamp for replies, cursor
for likes), bounded by --pages. Counts reported by the service are hints; a
nested conversation tree is not claimed.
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
import tempfile
import zipfile
from typing import Any

SCHEMA = "research-tumblr-notes-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_post(value: str) -> tuple[str, str]:
    text = str(value or "").strip()
    from urllib.parse import urlsplit
    parts = text.split("/")
    if text.isdigit() and len(parts) == 1 and len(text) >= 12:
        raise ValueError("blog_required_for_bare_post_id")
    parsed = urlsplit(text)
    if parsed.scheme and parsed.hostname:
        segments = [s for s in parsed.path.split("/") if s]
        if (len(segments) >= 2 and segments[0] == "post" and segments[1].isdigit()
                and parsed.hostname and parsed.hostname.endswith(".tumblr.com")):
            return parsed.hostname.split(".")[0], segments[1]
        if len(segments) >= 2 and segments[1].isdigit():
            return segments[0], segments[1]
        if len(segments) >= 2 and segments[0] == "post" and segments[1].isdigit():
            raise ValueError("blog_required_for_short_post_url")
    if len(parts) >= 2 and parts[-1].isdigit() and parts[-2]:
        return parts[-2], parts[-1]
    raise ValueError("public_tumblr_blog_post_required")


def evaluate_js(blog: str, post_id: str, modes: list[str], pages: int,
                sorts: tuple[str, ...] = ("desc", "asc")) -> str:
    return """
(async () => {
  if (!window.tumblr || typeof window.tumblr.apiFetch !== 'function') {
    return { error: 'tumblr_api_unavailable' };
  }
  const blog = %s, postId = %s, modes = %s, maxPages = %d, sorts = %s;
  const out = [];
  for (const mode of modes) {
   for (const sort of sorts) {
    let href = `/v2/blog/${blog}/notes?id=${postId}&mode=${mode}&sort=${sort}`;
    const notes = [], pageReceipts = [];
    let meta = null, counts = null, error = null, firstHref = href;
    const seen = new Set();
    for (let page = 1; page <= maxPages; page++) {
      let payload;
      try { payload = await window.tumblr.apiFetch(href); }
      catch (e) { error = String(e); break; }
      meta = payload && payload.meta ? payload.meta : null;
      const response = payload && payload.response ? payload.response : {};
      counts = {
        totalNotes: response.totalNotes ?? null,
        totalLikes: response.totalLikes ?? null,
        totalReblogs: response.totalReblogs ?? null,
        totalReplies: response.totalReplies ?? null,
      };
      const batch = Array.isArray(response.notes) ? response.notes : [];
      for (const note of batch) {
        const key = [note.type, note.timestamp, note.blogName,
                     note.replyText || '', note.postId || ''].join('|');
        if (seen.has(key)) continue;
        seen.add(key);
        notes.push({
          type: note.type || null,
          timestamp: note.timestamp ?? null,
          blog_name: note.blogName || null,
          blog_uuid: note.blogUuid || null,
          blog_url: note.blogUrl || null,
          reply_text: note.replyText || null,
          post_id: note.postId || null,
          reblog_parent_blog_name: note.reblogParentBlogName || null,
        });
      }
      const next = response.links && response.links.next ? response.links.next.href : null;
      pageReceipts.push({ page, href, rows: batch.length, next: next || null, meta });
      if (!next || next === href || !batch.length) break;
      href = next;
    }
    out.push({ mode, sort, first_href: firstHref, notes, page_receipts: pageReceipts,
               counts, error, pages_read: pageReceipts.length });
   }
  }
  return { modes: out };
})()
""" % (
        json.dumps(blog), json.dumps(post_id), json.dumps(modes), int(pages),
        json.dumps(list(sorts))
    )


def node_executable() -> str:
    found = shutil.which("node")
    if found:
        return found
    for candidate in (r"C:\Program Files\nodejs\node.exe", "/usr/bin/node"):
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("node_unavailable")


def bridge_path() -> Path:
    return _SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"


def playwright_modules() -> Path:
    explicit = os.environ.get("PLAYWRIGHT_NODE_MODULES")
    if explicit and (Path(explicit) / "playwright" / "package.json").is_file():
        return Path(explicit)
    archive_path = (_SKILL_ROOT / "assets" / "agent-reach"
                    / "runtime-tools" / "playwright-node-modules.zip")
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("playwright-modules")
    modules = base / "node_modules"
    if not (modules / "playwright" / "package.json").is_file():
        safe_extract_zip(archive_path, base, ready_marker="node_modules/playwright/package.json")
    if not (modules / "playwright" / "package.json").is_file():
        raise RuntimeError("playwright_node_modules_unavailable")
    return modules


def run_browser(url: str, script: str, timeout: int, proxy: str | None = None) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        **({"proxy": proxy} if proxy else {}),
        "actions": [
            {"type": "wait", "ms": 2000},
            {"type": "evaluate", "js": script, "label": "notes"},
        ],
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    process = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False), text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=timeout + 30, check=False, env=env,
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
        return {"error": "bridge_unparseable", "returncode": process.returncode,
                "stderr": process.stderr[-2000:]}
    if not parsed.get("ok"):
        return {"error": "bridge_failed", "bridge": parsed}
    for item in parsed.get("results") or []:
        if item.get("label") == "notes":
            value = item.get("value")
            if isinstance(value, dict):
                return value
            return {"error": "notes_value_unavailable", "raw": value}
    return {"error": "notes_action_missing", "bridge": parsed}


def normalize(payload: dict[str, Any]) -> dict[str, Any]:
    modes = payload.get("modes") or []
    all_notes: list[dict[str, Any]] = []
    seen: set[str] = set()
    receipts = []
    for mode in modes:
        for note in mode.get("notes") or []:
            key = json.dumps(note, sort_keys=True, ensure_ascii=False)
            if key in seen:
                continue
            seen.add(key)
            all_notes.append(note)
        receipts.append({
            "mode": mode.get("mode"), "sort": mode.get("sort"),
            "pages_read": mode.get("pages_read"),
            "rows": len(mode.get("notes") or []), "counts": mode.get("counts"),
            "error": mode.get("error"),
            "page_receipts": mode.get("page_receipts") or [],
        })
    counts = next((row.get("counts") for row in receipts if row.get("counts")), {}) or {}
    replies = [row for row in all_notes if row.get("type") == "reply"]
    total_replies = counts.get("totalReplies")
    match = (isinstance(total_replies, int) and len(replies) == total_replies)
    return {
        "notes": all_notes, "notes_returned": len(all_notes),
        "replies_returned": len(replies), "reply_count_hint": total_replies,
        "reply_sample_matches_hint": match,
        "count_hints": counts, "modes": receipts,
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    blog, post_id = parse_post(args.post)
    out = Path(args.output_dir).resolve()
    marker = out / "tumblr-notes-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    raw_response = run_browser(
        f"https://www.tumblr.com/{blog}/{post_id}",
        evaluate_js(blog, post_id, args.modes, args.pages), args.timeout,
        getattr(args, "proxy", None),
    )
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "tumblr-notes-raw.json"
    raw.write_text(json.dumps(raw_response, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if raw_response.get("error"):
        result = {"schema": SCHEMA, "status": "failed", "error": raw_response["error"],
                  "cookie_values_persisted": False, "cookies_read": False,
                  "automatic_retries": 0}
    else:
        normalized = normalize(raw_response)
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(),
            "status": "ok" if normalized["notes_returned"] else "failed",
            "post": args.post, "blog": blog, "post_id": post_id,
            "page_url": f"https://www.tumblr.com/{blog}/{post_id}",
            "modes_requested": args.modes, "pages_per_mode": args.pages,
            **normalized,
            "complete": False, "cookies_read": False,
            "cookie_values_persisted": False, "automatic_retries": 0,
            "tool": {"name": "tumblr-anonymous-notes", "read_only": True},
            "files": [{"relative_path": raw.name, "bytes": raw.stat().st_size,
                       "sha256": file_sha256(raw)}],
            "limitations": [
                "Notes are the service's public note feed; a nested conversation tree is not claimed.",
                "Page count is bounded by --pages and the server-provided links.next href.",
                "The in-page site client uses a site-issued anonymous session; no user cookie, login, token, API key or browser profile is read.",
                "Total counts are service hints; reply_sample_matches_hint compares a bounded sample only.",
            ],
        }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", required=True, help="Public Tumblr post URL or blog + id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--modes", nargs="+", default=["replies", "conversation"],
                        choices=("replies", "conversation", "likes", "reblogs", "all"))
    parser.add_argument("--pages", type=int, default=10)
    parser.add_argument("--proxy", help="Optional http(s)://host:port proxy for both page and in-page API requests")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 1 <= args.pages <= 50 or not 10 <= args.timeout <= 300:
        parser.error("pages 1-50 and timeout 10-300 required")
    result = run(args)
    print(json.dumps({key: result.get(key) for key in (
        "schema", "status", "blog", "post_id", "notes_returned",
        "replies_returned", "reply_count_hint", "reply_sample_matches_hint", "error")},
        ensure_ascii=True))
    return 0 if result.get("status") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
