"""Deep anonymous DOM extraction for Xiaohongshu/rednote public note comments.

Reuses the bundled CloakBrowser + Playwright bridge with a fresh in-memory
profile. Adds a broader reply-expander selector set and extracts comment media
(images) as evidence, matching the current public page DOM. Never reads user
cookies, tokens, profile or login state. All results are bounded complete=false.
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
import re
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
SCHEMA = "research-xhs-dom-full-v1"

DEEP_EXTRACT_JS = r"""(async (opts) => {
  const wait = (ms) => new Promise(r => setTimeout(r, ms));
  const clean = (el) => (el?.textContent || '').replace(/\s+/g, ' ').trim();
  const body = document.body?.innerText || '';
  const loginWall = /登录后查看全部评论内容|登录后查看|请登录/.test(body);
  const securityBlock = /安全限制|访问链接异常|网络存在风险/.test(body)
    || /error_code=300012|error_code=300017|error_code=300031/.test(location.href);
  const totalHint = (body.match(/共\s*([\d.万]+)\s*条评论/) || [])[1] || null;

  const driveScroll = () => {
    const scroller = document.querySelector('.note-scroller') || document.querySelector('.container');
    if (scroller) scroller.scrollTo(0, scroller.scrollHeight);
    const parents = document.querySelectorAll('.parent-comment, .comment-item:not(.comment-item-sub)');
    const last = parents[parents.length - 1];
    if (last && typeof last.scrollIntoView === 'function') last.scrollIntoView({ block: 'end' });
    window.scrollTo(0, document.body.scrollHeight);
  };
  let stall = 0;
  for (let i = 0; i < opts.scrollRounds; i++) {
    const before = document.querySelectorAll('.parent-comment').length;
    if (before >= opts.targetRoots) break;
    driveScroll();
    await wait(opts.scrollMs);
    const after = document.querySelectorAll('.parent-comment').length;
    if (after <= before) { stall++; if (stall >= opts.stallLimit) break; }
    else stall = 0;
  }

  const expandReplyThreads = async (root) => {
    if (!opts.withReplies || !root) return [];
    const clicked = new Set();
    const trace = [];
    for (let round = 0; round < opts.expandRounds; round++) {
      const nodes = Array.from(root.querySelectorAll('button, [role="button"], span, div')).filter(el => {
        if (!(el instanceof HTMLElement)) return false;
        const t = clean(el);
        if (!t || t.length > 24) return false;
        if (!/(展开|更多回复|全部回复|查看.*回复|共\d+条回复)/.test(t)) return false;
        if (clicked.has(t)) return false;
        return true;
      });
      if (!nodes.length) break;
      for (const el of nodes) {
        const t = clean(el);
        const before = root.querySelectorAll('.comment-item-sub, .sub-comment-list .comment-item').length;
        try { el.click(); } catch (e) {}
        clicked.add(t);
        await wait(opts.expandMs);
        const after = root.querySelectorAll('.comment-item-sub, .sub-comment-list .comment-item').length;
        trace.push({ label: t, before, after });
      }
    }
    return trace;
  };

  const extractImages = (el) => {
    if (!el) return [];
    const urls = [];
    el.querySelectorAll('img').forEach(img => {
      if (img.classList.contains('avatar-item')) return;
      if (img.closest('.content, .note-text')) return;
      if (!img.closest('.comment-pic, .reply-pic, .comment-image, .reply-image, .comment-img, .reply-img, [class*="comment-pic"], [class*="reply-pic"], [class*="comment-image"], [class*="reply-image"]')) return;
      const src = img.currentSrc || img.src || img.getAttribute('data-src') || '';
      if (src && !urls.includes(src)) urls.push(src);
    });
    return urls;
  };

  const rows = [];
  const expandTrace = [];
  const parents = [...new Set(document.querySelectorAll('.parent-comment, .comment-item:not(.comment-item-sub)'))];
  for (const p of parents) {
    const rootItem = p.querySelector('.comment-item') || (p.classList && p.classList.contains('comment-item') ? p : null);
    if (!rootItem) continue;
    const author = clean(rootItem.querySelector('.author-wrapper .name, .author .name, .user-name'));
    const text = clean(rootItem.querySelector('.content, .note-text'));
    if (!text) continue;
    const likes = clean(rootItem.querySelector('.like .count, .count'));
    const date = clean(rootItem.querySelector('.date, .time'));
    const images = extractImages(rootItem);
    rows.push({ author, text, likes, date, is_reply: false, reply_to: '', images });
    const trace = await expandReplyThreads(p);
    if (trace.length) expandTrace.push(...trace);
    p.querySelectorAll('.reply-container .comment-item-sub, .sub-comment-list .comment-item').forEach(sub => {
      const sAuthor = clean(sub.querySelector('.author-wrapper .name, .author .name, .name, .user-name'));
      const sContent = sub.querySelector('.content, .note-text');
      const sText = clean(sContent);
      if (!sText) return;
      const sReplyTo = clean(sContent?.querySelector(':scope > .nickname')) || author;
      rows.push({
        author: sAuthor, text: sText,
        likes: clean(sub.querySelector('.like .count, .count')),
        date: clean(sub.querySelector('.date, .time')),
        is_reply: true, reply_to: sReplyTo, images: extractImages(sub),
      });
    });
  }
  return JSON.stringify({
    pageUrl: location.href, loginWall, securityBlock, totalHint,
    rootNodes: parents.length,
    rows, expandTrace,
  });
})(%s)"""


def _node_exe() -> str:
    import shutil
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


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "failed",
        "note_url": re.sub(r"(xsec_token=)[^&]+", r"\1<redacted>", args.url),
        "authentication": "none", "cookies_read": False, "profile_reused": False,
        "login_cookie_used": False, "proxy_used": bool(args.proxy),
        "automatic_retries": 0, "complete": False,
        "rows": [], "expand_trace": [], "error": None,
        "limitations": [
            "Ephemeral in-memory browser profile; no user cookie, token or login state is read.",
            "Only comments and media rendered after the bounded scroll/expand window are retained.",
            "Platform hinted totals are not coverage evidence; complete=false always.",
            "Captcha or IP-risk responses stop the attempt; no challenge solving or identity rotation.",
        ],
    }
    try:
        modules = _node_modules()
        node = _node_exe()
        cloak = _cloak_exe()
    except Exception as exc:
        result["error"] = f"runtime_unavailable:{type(exc).__name__}"
        (out / "xhs-dom-full-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": result["error"]}))
        return 2
    opts = {
        "scrollRounds": args.scroll_rounds, "scrollMs": args.scroll_ms,
        "stallLimit": args.stall_limit, "targetRoots": args.target_roots,
        "withReplies": not args.no_replies, "expandRounds": args.expand_rounds,
        "expandMs": args.expand_ms,
    }
    js = DEEP_EXTRACT_JS % json.dumps(opts)
    task = {
        "url": args.url, "headless": True, "persist": False,
        "timeout": args.timeout, "waitUntil": "domcontentloaded",
        "actions": [
            {"type": "wait", "ms": args.wait_ms},
            {"type": "evaluate", "js": js, "label": "deep"},
        ],
        "extract": {"title": True, "url": True, "text": False},
        "executablePath": str(cloak),
    }
    if args.proxy:
        task["proxy"] = args.proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    try:
        proc = subprocess.run([node, str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                              text=True, encoding="utf-8", errors="replace",
                              capture_output=True, timeout=args.timeout + 90, env=env)
        (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
        (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
        browser = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except Exception as exc:
        result["error"] = f"browser_error:{type(exc).__name__}"
        browser = {}
    evals = [r for r in (browser.get("results") or []) if isinstance(r, dict) and r.get("label") == "deep"]
    if evals and isinstance(evals[0].get("value"), str):
        try:
            payload = json.loads(evals[0]["value"])
            result.update({k: payload.get(k) for k in ("loginWall", "securityBlock", "totalHint", "rootNodes", "rows", "expandTrace")})
            seen = set()
            deduped = []
            for r in (result.get("rows") or []):
                key = (r.get("author", ""), r.get("text", ""), r.get("is_reply"), r.get("reply_to", ""))
                if key in seen:
                    continue
                seen.add(key)
                deduped.append(r)
            result["rows"] = deduped
            result["final_url"] = re.sub(r"(xsec_token=)[^&]+", r"\1<redacted>", str(payload.get("pageUrl") or ""))
            result["page_title"] = browser.get("title")
            result["root_count"] = sum(1 for r in result["rows"] if not r.get("is_reply"))
            result["reply_count"] = sum(1 for r in result["rows"] if r.get("is_reply"))
            result["image_count"] = sum(len(r.get("images") or []) for r in result["rows"])
            result["status"] = "ok" if result["rows"] else "no_comments_rendered"
        except (ValueError, TypeError) as exc:
            result["error"] = f"payload_parse_error:{type(exc).__name__}"
    else:
        result["error"] = result["error"] or "no_evaluate_result"
    final = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if re.search(rb"xsec_token=[A-Za-z0-9_-]{20,}", final):
        raise RuntimeError("receipt contains a live xsec_token")
    (out / "xhs-dom-full-result.json").write_bytes(final)
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "root_count": result.get("root_count"), "reply_count": result.get("reply_count"),
                      "image_count": result.get("image_count"),
                      "total_hint": result.get("totalHint"), "error": result.get("error")},
                     ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default="")
    p.add_argument("--wait-ms", type=int, default=6000)
    p.add_argument("--timeout", type=int, default=120000)
    p.add_argument("--scroll-rounds", type=int, default=20)
    p.add_argument("--scroll-ms", type=int, default=1000)
    p.add_argument("--stall-limit", type=int, default=6)
    p.add_argument("--target-roots", type=int, default=50)
    p.add_argument("--expand-rounds", type=int, default=4)
    p.add_argument("--expand-ms", type=int, default=400)
    p.add_argument("--no-replies", action="store_true")
    args = p.parse_args(argv)
    if "xsec_token" not in args.url:
        p.error("--url must carry xsec_token")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())



