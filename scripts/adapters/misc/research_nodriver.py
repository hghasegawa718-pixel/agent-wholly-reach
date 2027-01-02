#!/usr/bin/env python3
"""Optional browser fallback via nodriver (AGPL-3.0, subprocess-isolated).

Runs a REAL headless Chrome to defeat JS challenges / TLS-fingerprint blocks
that defeat plain HTTP.  Kept in a separate process so nodriver's AGPL license
does not attach to the plugin core.  Reads only public page HTML — no cookies,
no login, no profile.  Only invoked by research_generic_article.py's 6th tier
when AWR_NODRIVER=1 is explicitly set.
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
import asyncio
import datetime
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "awr-nodriver-v1"

def find_chrome() -> str:
    import os
    for p in (os.environ.get("AWR_CHROME_EXE", ""),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if p and Path(p).is_file():
            return p
    # Android/Linux: use a Chromium already installed for Playwright/Patchright.
    roots = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        roots.append(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))
    if os.environ.get("XDG_CACHE_HOME"):
        roots.append(Path(os.environ["XDG_CACHE_HOME"]) / "ms-playwright")
    try:
        home = Path.home()
        roots += [home / ".cache" / "ms-playwright", home / "AppData" / "Local" / "ms-playwright"]
    except RuntimeError:
        pass
    hits = []
    for root in roots:
        if not root.is_dir():
            continue
        for pattern in ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-win*/chrome.exe"):
            hits += sorted(root.glob(pattern))
    return str(sorted(hits)[-1]) if hits else ""

async def _html(url: str, proxy: str, wait: float, timeout: int) -> str:
    import nodriver as uc
    from nodriver import cdp
    args = ["--disable-blink-features=AutomationControlled", "--no-sandbox"]
    if proxy:
        args.append("--proxy-server=" + proxy)
    kw: dict[str, Any] = {"headless": True, "browser_args": args}
    chrome = find_chrome()
    if chrome:
        kw["browser_executable_path"] = chrome
    browser = await uc.start(**kw)
    try:
        page = await browser.get("about:blank")
        await page.get(url)
        await page.wait(wait)
        return await page.get_content()
    finally:
        try:
            browser.stop()
        except Exception:
            pass

def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "status": "empty", "ok": False, "schema": SCHEMA, "result_count": 0,
        "item_kind": "article", "complete": False, "login_free": True,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "text": "", "chars": 0, "items": [],
    }
    try:
        html = asyncio.run(asyncio.wait_for(
            _html(args.url, args.proxy, args.wait, args.timeout),
            timeout=args.timeout + 30))
    except Exception as exc:
        result["error"] = {"code": "BROWSER_ERROR",
                           "hint": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
        print(json.dumps(result, ensure_ascii=True)); return 2
    if html and len(html) >= args.min_chars:
        result["status"] = "ok"; result["ok"] = True
        result["text"] = html; result["chars"] = len(html)
        result["result_count"] = 1
        result["items"] = [{"id": hashlib.sha256(args.url.encode()).hexdigest()[:16],
                            "kind": "article", "url": args.url, "text": html[:args.max_chars],
                            "chars": len(html), "source": "nodriver"}]
    else:
        result["error"] = {"code": "NO_DATA", "hint": "browser returned thin/empty HTML"}
    digest = hashlib.sha256(json.dumps(result, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    result["result_sha256"] = digest
    (out / "nodriver-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["ok"] else 1

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default="")
    p.add_argument("--wait", type=float, default=2.0)
    p.add_argument("--timeout", type=int, default=40)
    p.add_argument("--min-chars", type=int, default=200)
    p.add_argument("--max-chars", type=int, default=200000)
    return run(p.parse_args())

if __name__ == "__main__":
    raise SystemExit(main())
