"""Read public Xiaohongshu note comments from an ephemeral stealth browser.

Uses the bundled CloakBrowser + Playwright bridge with a fresh in-memory
profile. It never reads or reuses a user profile, cookies, tokens or login
state. Anonymous expand attempts are recorded; the login wall is reported.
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

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
PW_ZIP = (SKILL_ROOT / "assets" / "agent-reach" / "runtime-tools"
          / "playwright-node-modules.zip")
SCHEMA = "research-xhs-browser-v1"

EXTRACT_JS = r'''(()=>{
  const one = (el) => {
    if (!el) return null;
    const q = (s) => el.querySelector(s);
    const txt = (s) => (q(s)?.textContent || '').trim();
    const id = (el.id || '').replace(/^comment-/, '');
    return {
      id: id || null,
      author: txt('.author .name') || txt('.name'),
      text: txt('.note-text') || txt('.content'),
      date: txt('.date'),
      likes: txt('.like .count'),
      reply_count: txt('.reply .count'),
      labels: [...el.querySelectorAll('.labels span')].map(x => x.textContent.trim()),
      reply_hint: txt('.show-more') || null,
      replies: [...(el.parentElement?.querySelectorAll('.reply-container .comment-item-sub') || [])].map(sub => ({
        id: (sub.id || '').replace(/^comment-/, '') || null,
        author: (sub.querySelector('.author .name')?.textContent || '').trim(),
        text: (sub.querySelector('.note-text')?.textContent || '').trim(),
        date: (sub.querySelector('.date')?.textContent || '').trim(),
        likes: (sub.querySelector('.like .count')?.textContent || '').trim(),
      })),
    };
  };
  const roots = [...document.querySelectorAll('.comment-item:not(.comment-item-sub)')]
    .map(one).filter(x => x && x.text);
  return JSON.stringify({
    title: document.title,
    url: location.href,
    login_wall: document.body.innerText.includes('登录查看全部评论内容'),
    total_hint: (document.body.innerText.match(/共\s*([\d.万]+)\s*条评论/) || [])[1] || null,
    roots: roots,
    root_count: roots.length,
    reply_count: roots.reduce((n, r) => n + r.replies.length, 0),
  });
})()'''
EXPAND_JS = r'''(()=>{
  const nodes = [...document.querySelectorAll('.show-more')];
  if (!nodes.length) return 'none';
  nodes[0].click();
  return nodes[0].textContent.trim();
})()'''
EXPAND_ALL_JS = r"""(async (maxClicks) => {
  const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));
  const attempts = [];
  const clicked = new Set();
  for (let i = 0; i < maxClicks; i++) {
    const nodes = [...document.querySelectorAll('.show-more')]
      .filter(n => /展开|更多/.test(n.textContent || '') && !clicked.has(n));
    if (!nodes.length) break;
    const node = nodes[0];
    clicked.add(node);
    const label = (node.textContent || '').trim();
    const before = document.querySelectorAll('.comment-item-sub').length;
    node.click();
    await sleep(700);
    const after = document.querySelectorAll('.comment-item-sub').length;
    attempts.push({ label, before, replies: after });
  }
  return JSON.stringify({ attempts });
})(%d)"""
COUNT_JS = r'''(()=>JSON.stringify({
  roots: document.querySelectorAll('.comment-item:not(.comment-item-sub)').length,
  replies: document.querySelectorAll('.comment-item-sub').length,
  hints: [...document.querySelectorAll('.show-more')].map(x=>x.textContent.trim()),
}))()'''


SCROLL_JS = r"""(() => {
  const before = document.querySelectorAll('.comment-item:not(.comment-item-sub)').length;
  const candidates = [...document.querySelectorAll('*')].filter(el => {
    const st = getComputedStyle(el);
    return (st.overflowY === 'auto' || st.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 40;
  });
  let target = null, best = 0;
  for (const el of candidates) {
    if (el.scrollHeight - el.clientHeight > best && el.clientHeight > 120) { target = el; best = el.scrollHeight - el.clientHeight; }
  }
  if (target) target.scrollTop = target.scrollHeight;
  window.scrollTo(0, document.body.scrollHeight);
  return JSON.stringify({ before, container: target ? (target.className || target.tagName) : null, scrolled: best });
})()"""


def _node_exe() -> str:
    found = shutil.which("node")
    if found:
        return found
    for candidate in (r"C:/Program Files/nodejs/node.exe", r"C:/Program Files (x86)/nodejs/node.exe"):
        if Path(candidate).is_file():
            return candidate
    raise RuntimeError("node_not_found")


def _node_modules() -> Path:
    explicit = os.environ.get("PLAYWRIGHT_NODE_MODULES")
    if explicit and (Path(explicit) / "playwright" / "package.json").is_file():
        return Path(explicit)
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("playwright-modules")
    modules = base / "node_modules"
    if not (modules / "playwright" / "package.json").is_file():
        safe_extract_zip(PW_ZIP, base, ready_marker="node_modules/playwright/package.json")
    if not (modules / "playwright" / "package.json").is_file():
        raise RuntimeError("playwright_node_modules_unavailable")
    return modules


def _cloak_exe() -> Path:
    try:
        from research_agent_reach_setup import find_browser
        found = find_browser()
        if found:
            return Path(found)
    except Exception:
        pass
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("cloak-browser")
    candidate = base / "chrome.exe"
    if not candidate.is_file():
        archive = SKILL_ROOT / "assets" / "agent-reach" / "browser" / "cloakbrowser-windows-x64.zip"
        if not archive.is_file():
            for cand in (
                SKILL_ROOT.parent / "deep-research-loop" / "assets" / "agent-reach" / "browser" / "cloakbrowser-windows-x64.zip",
                Path.home() / ".codex" / "skills" / "deep-research-loop" / "assets" / "agent-reach" / "browser" / "cloakbrowser-windows-x64.zip",
            ):
                if cand.is_file():
                    archive = cand
                    break
        if archive.is_file():
            safe_extract_zip(archive, base, ready_marker="chrome.exe")
    if not candidate.is_file():
        raise RuntimeError("cloak_browser_unavailable")
    return candidate


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "failed", "url": args.url, "route": "persistent_browser_dom" if args.persist else "ephemeral_cloak_browser_dom",
        "authentication": "site_session" if args.persist else "none", "cookies_read": False, "profile_reused": bool(args.persist),
        "login_cookie_used": False, "proxy_used": bool(args.proxy), "proxy": args.proxy,
        "automatic_retries": 0, "browser": str(_cloak_exe()), "error": None,
        "comments": [], "limitations": [],
    }
    try:
        modules = _node_modules()
        node = _node_exe()
    except Exception as exc:
        result["error"] = f"runtime_unavailable:{type(exc).__name__}"
        (out / "xhs-browser-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": result["error"]}))
        return 2
    actions = [
        {"type": "wait", "ms": args.wait_ms},
        {"type": "evaluate", "js": EXTRACT_JS, "label": "before"},
    ]
    for step in range(args.scroll_steps):
        actions += [
            {"type": "evaluate", "js": SCROLL_JS, "label": f"scroll_{step}"},
            {"type": "wait", "ms": args.scroll_ms},
            {"type": "evaluate", "js": EXTRACT_JS, "label": f"scroll_extract_{step}"},
        ]
    if args.try_expand:
        actions += [
            {"type": "evaluate", "js": EXPAND_ALL_JS % args.expand_clicks, "label": "expand"},
            {"type": "wait", "ms": 2000},
            {"type": "evaluate", "js": EXTRACT_JS, "label": "after_extract"},
            {"type": "evaluate", "js": COUNT_JS, "label": "after"},
        ]
    task = {
        "url": args.url, "persist": args.persist, "headless": not args.headed,
        "timeout": args.timeout, "waitUntil": "domcontentloaded",
        "actions": actions,
        "extract": {"title": True, "url": True, "text": True},
    }
    if args.proxy:
        task["proxy"] = args.proxy
    task["executablePath"] = result["browser"]
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    try:
        proc = subprocess.run([node, str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                              text=True, encoding="utf-8", errors="replace",
                              capture_output=True, timeout=args.timeout + 60, env=env)
        raw_out = proc.stdout.strip()
        browser = json.loads(raw_out) if raw_out else {}
    except Exception as exc:
        result["error"] = f"browser_error:{type(exc).__name__}"
        browser = {}
    (out / "browser-bridge-stdout.json").write_text(proc.stdout if "proc" in locals() else "", encoding="utf-8", errors="replace")
    if "proc" in locals():
        (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    results = browser.get("results") or []
    labels = {r.get("label"): r.get("value") for r in results if isinstance(r, dict)}
    try:
        before = json.loads(labels["before"]) if isinstance(labels.get("before"), str) else {}
    except (ValueError, TypeError):
        before = {}
    result["before"] = before
    accumulated = {r.get("id") or r.get("text"): r for r in (before.get("roots") or [])}
    scroll_trace = []
    for step in range(args.scroll_steps):
        snap = {}
        try:
            snap = json.loads(labels[f"scroll_extract_{step}"]) if isinstance(labels.get(f"scroll_extract_{step}"), str) else {}
        except (ValueError, TypeError):
            snap = {}
        for root in (snap.get("roots") or []):
            accumulated[root.get("id") or root.get("text")] = root
        scroll_trace.append({"step": step, "scroll": labels.get(f"scroll_{step}"),
                             "roots": snap.get("root_count"), "replies": snap.get("reply_count")})
    result["comments"] = list(accumulated.values())
    result["root_count"] = len(result["comments"])
    result["reply_count"] = max([before.get("reply_count") or 0] + [int(x.get("replies") or 0) for x in scroll_trace]) if scroll_trace else (before.get("reply_count") or 0)
    result["scroll_trace"] = scroll_trace
    result["total_hint"] = before.get("total_hint")
    result["login_wall_visible"] = bool(before.get("login_wall"))
    result["page_title"] = browser.get("title")
    result["final_url"] = browser.get("url")
    if args.try_expand:
        after = {}
        try:
            after = json.loads(labels["after_extract"]) if isinstance(labels.get("after_extract"), str) else {}
        except (ValueError, TypeError):
            after = {}
        expanded_replies = after.get("reply_count") or 0
        if expanded_replies > result["reply_count"] and after.get("roots"):
            result["comments"] = after["roots"]
            result["root_count"] = after.get("root_count") or len(after["roots"])
            result["reply_count"] = expanded_replies
        result["expand"] = {"attempted": labels.get("expand"), "after": labels.get("after"),
                            "extracted_reply_count": expanded_replies}
    # A deleted or unavailable note redirects to /404 with a "页面不见了" title.
    # That is NOT a login wall and NOT a rendering failure; reporting it as
    # either hides the real reason the run returned nothing.
    final_url = str(result["final_url"] or "")
    title = str(result["page_title"] or "")
    note_missing = ("/404" in final_url
                    or "页面不见了" in title
                    or "page not found" in title.lower())
    login_redirect = "/login" in final_url or "登录" in title
    if before.get("roots"):
        result["status"] = "ok"
    elif result["login_wall_visible"] or login_redirect:
        result["status"] = "login_required"
        result["error"] = "login_wall"
        result["login_wall_visible"] = True
    elif note_missing:
        result["status"] = "not_found"
        result["error"] = "note_not_found"
        result["note_missing"] = True
    else:
        result["error"] = "no_comments_rendered"
    result["limitations"] = [
        "Only comments rendered in the current page are retained; platform counters are hints, not proof of a complete tree.",
        "Expand clicks may reveal additional site-provided reply samples; deeper replies may remain hidden and are never fabricated.",
        "Cookie values, tokens and credentials are never read or written; --persist only reuses the local browser profile after the user has logged in.",
    ]
    marker = out / "xhs-browser-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "root_count": result["root_count"], "reply_count": result["reply_count"],
                      "login_wall_visible": result["login_wall_visible"],
                      "note_missing": bool(result.get("note_missing")),
                      "error": result["error"]}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public note URL carrying xsec_token")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional local proxy URL")
    parser.add_argument("--wait-ms", type=int, default=5000)
    parser.add_argument("--timeout", type=int, default=60000)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--try-expand", action="store_true")
    parser.add_argument("--expand-clicks", type=int, default=12)
    parser.add_argument("--scroll-steps", type=int, default=0,
                        help="Scroll comment container and merge newly rendered roots")
    parser.add_argument("--scroll-ms", type=int, default=1200)
    parser.add_argument("--persist", action="store_true",
                        help="Reuse the local persistent browser profile after user login; no cookie value is read")
    args = parser.parse_args(argv)
    if "xsec_token" not in args.url:
        parser.error("note URL must carry xsec_token")
    if not 2000 <= args.wait_ms <= 30000 or not 10000 <= args.timeout <= 180000:
        parser.error("wait-ms 2000-30000 and timeout 10000-180000 required")
    if not 1 <= args.expand_clicks <= 50:
        parser.error("expand-clicks 1-50 required")
    if not 0 <= args.scroll_steps <= 40 or not 300 <= args.scroll_ms <= 10000:
        parser.error("scroll-steps 0-40 and scroll-ms 300-10000 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
