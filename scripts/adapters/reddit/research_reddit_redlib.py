"""Read public Reddit comment trees through public Redlib frontends.

Uses a fresh non-persistent browser context. No login, Cookie, token, profile
or user action is used. Instances that show a challenge or parse error are
recorded and skipped; a successful page is parsed from its public DOM. Service
comment counts are hints only and every result is a bounded sample.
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
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import (bridge_path, file_sha256, node_executable,  # noqa: E402
                                   playwright_modules, utc_now)

SCHEMA = "research-reddit-redlib-v1"
INSTANCES = (
    "https://redlib.hbubli.cc",
    "https://redlib.zanity.net",
    "https://safereddit.com",
    "https://redlib.ducks.party",
    "https://redlib.tiekoetter.com",
    "https://redlib.privadency.com",
    "https://redlib.utilibre.org",
)

EXTRACT_JS = r"""(() => {
  const nodes = [...document.querySelectorAll('.comment')];
  const rows = nodes.map((el) => {
    let p = el.parentElement, depth = 0;
    while (p) { if (p.matches && p.matches('.comment')) depth++; p = p.parentElement; }
    const ancestor = el.parentElement && el.parentElement.closest('.comment');
    const author = el.querySelector('.comment_author');
    const body = el.querySelector('.comment_body');
    const created = el.querySelector('a.created');
    const score = el.querySelector('.comment_score');
    const attr = (x, name) => x ? (x.getAttribute(name) || '') : '';
    return {
      id: el.getAttribute('data-comment-id') || el.id || null,
      parent_id: ancestor ? (ancestor.getAttribute('data-comment-id') || ancestor.id || null) : null,
      depth: depth,
      author: author ? (author.textContent || '').trim() : null,
      body: body ? (body.innerText || '').trim() : null,
      created_at: attr(created, 'title') || null,
      permalink: attr(created, 'href') || null,
      score: score ? (score.textContent || '').trim() : null,
    };
  }).filter(row => row.body);
  const text = document.body ? document.body.innerText : '';
  const hintMatch = text.match(/(\d[\d,]*)\s+comments?\s+sorted by/i);
  const hint = hintMatch ? Number(hintMatch[1].replace(/,/g, '')) : null;
  return {
    rows: rows,
    rows_returned: rows.length,
    comment_count_hint: Number.isFinite(hint) ? hint : null,
    title: document.title || null,
    url: location.href,
    captcha: /确认你是不是机器人|正在进行安全验证|verify you are human|checking your browser|making sure you.{0,20}not a bot|verifying your browser|just a moment|access denied|oh noes/i.test(text),
    login_wall: rows.length === 0 && /log in|sign up|登录|注册/i.test(text),
  };
})()"""


def reddit_path(value: str) -> str:
    text = value.strip()
    parsed = urlsplit(text)
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ValueError("public_http_reddit_url_required")
    host = (parsed.hostname or "").casefold()
    if host not in {"reddit.com", "www.reddit.com", "old.reddit.com", "new.reddit.com"}:
        raise ValueError("reddit_host_required")
    path = parsed.path.rstrip("/")
    if "/comments/" not in path or not path.startswith("/r/"):
        raise ValueError("reddit_comment_post_url_required")
    return path + (("?" + parsed.query) if parsed.query else "")


def run_browser(url: str, script: str, timeout: int, proxy: str | None = None) -> dict:
    task = {
        "url": url,
        "persist": False,
        "headless": True,
        "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000,
        **({"proxy": proxy} if proxy else {}),
        "actions": [
            {"type": "wait", "ms": 2500},
            {"type": "evaluate", "js": script, "label": "comments"},
        ],
        "extract": {"title": False, "url": False, "text": False, "html": False, "links": False},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = __import__("subprocess").run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False),
        text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=timeout + 12, check=False, env=env,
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
        return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}
    if not parsed.get("ok"):
        return {"error": "bridge_failed", "bridge_error": parsed.get("error")}
    for item in parsed.get("results") or []:
        if item.get("label") == "comments":
            value = item.get("value")
            if isinstance(value, dict):
                return value
            if isinstance(value, str):
                try:
                    return json.loads(value)
                except ValueError:
                    pass
            return {"error": "comments_value_unavailable"}
    return {"error": "comments_action_missing"}


def run(args: argparse.Namespace) -> dict:
    out = Path(args.output_dir).resolve()
    marker = out / "reddit-redlib-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    try:
        path = reddit_path(args.url)
    except ValueError as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}
    receipts = []
    rows = []
    seen = set()
    sources = []
    payloads = {}
    started_mono = time.monotonic()
    max_instances = int(getattr(args, "max_instances", 0) or 0)
    budget = int(getattr(args, "budget", 0) or 0)
    target_instances = INSTANCES[:max_instances] if max_instances > 0 else INSTANCES
    for base in target_instances:
        if budget > 0 and (time.monotonic() - started_mono) >= budget:
            break
        per_req_timeout = args.timeout
        if budget > 0:
            rem = max(3, int(budget - (time.monotonic() - started_mono)))
            per_req_timeout = min(per_req_timeout, rem)
        if getattr(args, "proxy", None):
            raw = run_browser(base + path, EXTRACT_JS, per_req_timeout, args.proxy)
        else:
            raw = run_browser(base + path, EXTRACT_JS, per_req_timeout)
        instance_rows = raw.get("rows") or []
        receipt = {
            "instance": base,
            "error": raw.get("error"),
            "captcha": bool(raw.get("captcha")),
            "login_wall": bool(raw.get("login_wall")),
            "rows_returned": len(instance_rows),
            "comment_count_hint": raw.get("comment_count_hint"),
            "title": raw.get("title"),
            "url": raw.get("url"),
        }
        receipts.append(receipt)
        if instance_rows and not raw.get("captcha"):
            sources.append(base)
            payloads[base] = raw
            for row in instance_rows:
                key = row.get("id") or json.dumps(row, sort_keys=True, ensure_ascii=False)
                if key not in seen:
                    seen.add(key)
                    rows.append(row)
            if max_instances > 0:
                break
    out.mkdir(parents=True, exist_ok=True)
    raw_file = out / "reddit-redlib-raw.json"
    raw_file.write_text(json.dumps({"receipts": receipts, "payloads": payloads}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    roots = [row for row in rows if not row.get("parent_id")]
    children = [row for row in rows if row.get("parent_id")]
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "failed",
        "post_url": args.url,
        "redlib_instances": sources,
        "route": "public_redlib_anonymous_dom",
        "comments_returned": len(rows),
        "roots": len(roots),
        "children": len(children),
        "max_depth_observed": max([int(row.get("depth") or 0) for row in rows], default=0),
        "comment_count_hint": next((r["comment_count_hint"] for r in receipts if r.get("comment_count_hint")), None),
        "comments": rows,
        "instances": receipts,
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "cookie_values_persisted": False,
        "browser_profile_used": False,
        "automatic_retries": 0,
        "tool": {"name": "reddit-redlib-anonymous", "read_only": True},
        "files": [{"relative_path": raw_file.name, "bytes": raw_file.stat().st_size,
                   "sha256": file_sha256(raw_file)}],
        "limitations": [
            "Only public Redlib instances are tried; challenged instances are recorded and skipped.",
            "Page DOM may omit removed, collapsed or rate-limited comments; hint counts are clues only.",
            "No login, Cookie, profile, CAPTCHA solve or identity rotation is used; complete stays false. An explicitly supplied proxy applies to the fresh browser only and is not persisted.",
            "Anubis/Cloudflare challenge pages stop that instance; public-reader first pages are bounded samples, and a Redlib more_cursor replayed in Reddit GQL returned only already-known nodes in the 2026-11-19 probe.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=18)
    parser.add_argument("--max-instances", type=int, default=0, help="Cap Redlib mirrors tried (0 = all)")
    parser.add_argument("--budget", type=int, default=0, help="Soft total seconds cap across mirrors (0 = unlimited)")
    parser.add_argument("--proxy", help="Optional http(s)://host:port proxy passed to the fresh browser")
    args = parser.parse_args()
    result = run(args)
    print(json.dumps({key: result.get(key) for key in
                      ("schema", "status", "redlib_instances", "comments_returned", "roots",
                       "children", "comment_count_hint", "complete", "error")}, ensure_ascii=True))
    return 0 if result.get("status") == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
