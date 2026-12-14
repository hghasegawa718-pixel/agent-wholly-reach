"""Download a public Douyin video via the anonymous browser's media URL.

yt-dlp's Douyin detail API needs fresh signature cookies. The ephemeral
browser can render the video page and exposes the signed mp4 source; this
adapter captures that source and downloads it with a hard byte cap.
Comments are explicitly marked login-gated when the page shows that overlay.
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

import argparse, datetime, hashlib, json, os
from pathlib import Path
import shutil, subprocess, sys, tempfile, zipfile
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
PW_ZIP = SKILL_ROOT / "assets" / "agent-reach" / "runtime-tools" / "playwright-node-modules.zip"
SCHEMA = "research-douyin-video-v1"

EXTRACT_JS = r'''(()=>{
  const text = (s) => (document.querySelector(s)?.innerText || '').trim();
  const video = document.querySelector('video');
  const sources = [...document.querySelectorAll('source')].map(s => s.src).filter(Boolean);
  if (video && (video.currentSrc || video.src)) sources.unshift(video.currentSrc || video.src);
  const unique = [...new Set(sources)];
  return JSON.stringify({
    url: location.href,
    title: document.title.replace(/\s*-\s*抖音\s*$/, ''),
    description: text('[data-e2e="video-desc"]') || text('h1') || '',
    sources: unique.slice(0, 8),
    comment_login_required: /登录后即可参与互动讨论|请先登录后发表评论/.test(document.body.innerText),
    body_excerpt: (document.body.innerText || '').slice(0, 4000),
  });
})()'''


def node_exe() -> str:
    found = shutil.which("node")
    if found: return found
    for c in (r"C:/Program Files/nodejs/node.exe", r"C:/Program Files (x86)/nodejs/node.exe"):
        if Path(c).is_file(): return c
    raise RuntimeError("node_not_found")


def node_modules() -> Path:
    explicit = os.environ.get("PLAYWRIGHT_NODE_MODULES")
    if explicit and (Path(explicit) / "playwright" / "package.json").is_file(): return Path(explicit)
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("playwright-modules")
    modules = base / "node_modules"
    if not (modules / "playwright" / "package.json").is_file():
        safe_extract_zip(PW_ZIP, base, ready_marker="node_modules/playwright/package.json")
    return modules


def cloak_exe() -> Path:
    try:
        from research_agent_reach_setup import find_browser
        found = find_browser()
        if found: return Path(found)
    except Exception:
        pass
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("cloak-browser")
    candidate = base / "chrome.exe"
    if not candidate.is_file():
        safe_extract_zip(SKILL_ROOT / "assets" / "agent-reach" / "browser" / "cloakbrowser-windows-x64.zip",
                         base, ready_marker="chrome.exe")
    return candidate


def choose_source(sources: list[str]) -> str | None:
    def rank(u):
        try:
            q = __import__("urllib.parse", fromlist=["parse_qs"]).parse_qs(urlsplit(u).query)
            return int((q.get("br") or ["0"])[0])
        except Exception:
            return 0
    return max(sources, key=rank) if sources else None


def download(url: str, proxy: str | None, max_bytes: int, target: Path) -> dict:
    import requests
    s = requests.Session()
    if proxy: s.proxies = {"http": proxy, "https": proxy}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140 Safari/537.36",
               "Referer": "https://www.douyin.com/"}
    with s.get(url, headers=headers, stream=True, timeout=60) as response:
        ctype = response.headers.get("Content-Type", "")
        declared = response.headers.get("Content-Length")
        total = 0
        with target.open("wb") as fh:
            for chunk in response.iter_content(1024 * 256):
                if not chunk: continue
                if total + len(chunk) > max_bytes:
                    return {"status": "too_large", "http_status": response.status_code,
                            "content_type": ctype, "bytes": total, "declared": declared}
                fh.write(chunk); total += len(chunk)
        return {"status": "ok", "http_status": response.status_code,
                "content_type": ctype, "bytes": total, "declared": declared}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--max-bytes", type=int, default=50_000_000)
    p.add_argument("--wait-ms", type=int, default=9000)
    p.add_argument("--timeout", type=int, default=90)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    task = {"url": args.url, "persist": False, "headless": True,
            "timeout": args.timeout * 1000, "executablePath": str(cloak_exe()),
            "waitUntil": "domcontentloaded",
            "actions": [{"type": "wait", "ms": args.wait_ms},
                        {"type": "evaluate", "js": EXTRACT_JS, "label": "media"}],
            "extract": {"title": True, "url": True, "text": False}}
    if args.proxy: task["proxy"] = args.proxy
    env = os.environ.copy(); env["PLAYWRIGHT_NODE_MODULES"] = str(node_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([node_exe(), str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                          text=True, encoding="utf-8", errors="replace", capture_output=True,
                          timeout=args.timeout * 2, env=env)
    (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
    (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    page = {}
    try:
        browser = json.loads(proc.stdout.strip())
        for row in browser.get("results") or []:
            if row.get("label") == "media" and isinstance(row.get("value"), str):
                page = json.loads(row["value"])
    except (ValueError, TypeError):
        pass
    source = choose_source(page.get("sources") or [])
    media = {"status": "no_media_url", "bytes": 0}
    if source:
        target = out / "video.mp4"
        media = download(source, args.proxy, args.max_bytes, target)
        if media["status"] == "ok":
            media["sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
            media["file"] = "video.mp4"
    result = {"schema": SCHEMA,
              "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "url": args.url, "title": page.get("title") or browser.get("title"),
              "description": page.get("description"),
              "source_candidates": len(page.get("sources") or []),
              "selected_source_host": urlsplit(source).netloc if source else None,
              "status": "ok" if media["status"] == "ok" else "failed",
              "authentication": "none", "cookies_read": False, "profile_reused": False,
              "proxy_used": bool(args.proxy), "browser": str(cloak_exe()),
              "media": media,
              "comments": {"login_required": bool(page.get("comment_login_required")),
                           "items": [], "note": "Douyin page shows a login overlay for comments; no comment bodies are fabricated."},
              "limitations": [
                  "The signed media URL is captured from an ephemeral anonymous browser session and can expire.",
                  "Only the chosen source is downloaded, with a hard byte cap; no transcoding or content理解 is performed.",
                  "No user cookies, login state or profile is read.",
              ]}
    (out / "douyin-video-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "bytes": media.get("bytes"), "login_required": result["comments"]["login_required"]}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
