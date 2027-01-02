"""Crawl4AI vendor tier: LLM-optimized Markdown extraction with a real browser.

Uses crawl4ai from the vendor tree (or the active interpreter) and a local Chromium
engine: vendored builds first, then the Playwright/Patchright cache (Linux/Android).

Usage:
    python research_crawl4ai.py <url>                    crawl to Markdown
    python research_crawl4ai.py <url> --json             JSON envelope (markdown+metadata)
    python research_crawl4ai.py --health                 check vendored readiness
    --wait-for "selector"  --timeout N  --no-js          extraction controls

This tier renders JavaScript pages; it never reads cookies, tokens or browser profiles
and uses a disposable session. Optional-LLM features of crawl4ai (litellm) are available
when an API key is provided via env; extraction itself needs no key.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
import time
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

for _sub in ("runtime/crawl4ai", "runtime/extract", "runtime/scrapling"):
    _sp = _SKILL_ROOT / "vendor" / _sub / "Lib" / "site-packages"
    if _sp.is_dir() and str(_sp) not in sys.path:
        sys.path.insert(0, str(_sp))
if str(_SKILL_ROOT / "vendor" / "runtime" / "scrapling") not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT / "vendor" / "runtime" / "scrapling"))

SCHEMA = "research-crawl4ai-v1"


def _browser_roots() -> list[Path]:
    roots = []
    for value in (os.environ.get("PLAYWRIGHT_BROWSERS_PATH"),):
        if value:
            roots.append(Path(value))
    if os.environ.get("XDG_CACHE_HOME"):
        roots.append(Path(os.environ["XDG_CACHE_HOME"]) / "ms-playwright")
    home = Path.home()
    roots += [home / ".cache" / "ms-playwright", home / "AppData" / "Local" / "ms-playwright",
              home / "Library" / "Caches" / "ms-playwright"]
    seen, unique = set(), []
    for root in roots:
        if root.is_dir() and str(root) not in seen:
            seen.add(str(root)); unique.append(root)
    return unique


def chromium_path() -> Path | None:
    """Locate a Chromium executable: vendored builds first, then Playwright/Patchright caches."""
    direct = [os.environ.get("AWR_CHROME"), os.environ.get("CHROME_PATH")]
    for value in direct:
        if value and Path(value).is_file():
            return Path(value)
    cands = [
        _SKILL_ROOT / "vendor" / "browser" / "chromium",
        _SKILL_ROOT.parent / "deep-research-loop" / "vendor" / "browser" / "chromium",
        _SKILL_ROOT.parent / "agent-wholly-reach" / "vendor" / "browser" / "chromium",
    ]
    for base in cands:
        if not base.is_dir():
            continue
        for name in ("chrome.exe", "chrome"):
            for exe in sorted(base.rglob(name)):
                if exe.is_file():
                    return exe
    hits = []
    for root in _browser_roots():
        for pattern in ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-win*/chrome.exe",
                        "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"):
            hits += sorted(root.glob(pattern))
    return sorted(hits)[-1] if hits else None


def pw_browsers_layout() -> Path:
    """Return a PLAYWRIGHT_BROWSERS_PATH containing the discovered Chromium.

    Windows keeps the legacy junction layout; Linux/macOS use the Playwright cache
    as-is (the Android rootfs ships an aarch64 chromium there)."""
    import subprocess
    target = chromium_path()
    if target is None:
        raise RuntimeError("chromium not found (vendor/browser/chromium or Playwright cache)")
    if os.name != "nt":
        for parent in target.parents:
            if parent.name.startswith("chromium-"):
                return parent.parent
        return target.parent
    pw = _SKILL_ROOT / "vendor" / "pw-browsers"
    layout = pw / "chromium-1248" / "chrome-win64"
    # a dangling junction reports exists()==False but mklink then fails; verify the
    # actual exe inside before trusting the layout
    if not (layout / "chrome.exe").is_file():
        layout.parent.mkdir(parents=True, exist_ok=True)
        if layout.exists() or layout.parent.exists() and any(layout.parent.iterdir()):
            subprocess.run(["cmd", "/c", "rmdir", str(layout)],
                           capture_output=True, timeout=30)
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(layout),
                            str(target.parent)],
                           capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError(f"junction creation failed: {r.stderr or r.stdout}")
        if not (layout / "chrome.exe").is_file():
            raise RuntimeError("chromium layout unusable after junction creation")
    return pw


def health() -> dict:
    out = {
        "ok": True,
        "chromium": str(chromium_path()) if chromium_path() else None,
        "runtime": str(_SKILL_ROOT / "vendor" / "runtime" / "crawl4ai"),
    }
    try:
        import crawl4ai
        out["crawl4ai_version"] = str(getattr(crawl4ai, "__version__", "0.9.x"))
    except Exception as exc:  # noqa: BLE001
        out["ok"] = False
        out["error"] = f"crawl4ai import failed: {exc}"
    if not chromium_path():
        out["ok"] = False
        out["error"] = "chromium not found"
    return out


def _launch_cdp_endpoint():
    """Start Chromium with --remote-debugging-port; return (ws URL, process, profile)."""
    import random
    import subprocess
    import tempfile
    import urllib.request

    exe = chromium_path()
    port = random.randint(9222, 19999)
    profile = Path(tempfile.mkdtemp(prefix="drl-c4a-"))
    proc = subprocess.Popen(
        [str(exe), "--headless=new", f"--remote-debugging-port={port}",
         f"--user-data-dir={profile}", "--no-sandbox", "--disable-dev-shm-usage",
         "--disable-gpu", "--no-first-run", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/json/version", timeout=2) as resp:
                import json as _json
                info = _json.loads(resp.read())
                info["_pid"] = proc.pid
                info["_profile"] = str(profile)
                return info["webSocketDebuggerUrl"], proc, str(profile)
        except Exception:  # noqa: BLE001
            time.sleep(0.3)
    proc.kill()
    raise RuntimeError("chromium CDP endpoint did not come up")


def crawl(url: str, timeout: int = 60, wait_for: str | None = None,
          no_js: bool = False) -> dict:
    """Run crawl4ai on one URL, returning markdown + metadata."""
    return asyncio.run(_crawl(url, timeout, wait_for, no_js))


async def _crawl(url: str, timeout: int, wait_for: str | None,
                 no_js: bool) -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": h.get("error"), "health": h}
    import os
    from crawl4ai import AsyncWebCrawler
    from crawl4ai.async_configs import BrowserConfig, CrawlerRunConfig

    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(pw_browsers_layout()))
    # Start our own Chromium (channel=chromium -> the vendored full build) and hand
    # crawl4ai a CDP endpoint: avoids its headless-shell resolution entirely.
    ws, cdp_proc, cdp_profile = _launch_cdp_endpoint()
    bcfg = BrowserConfig(
        browser_mode="cdp",
        cdp_url=ws,
        headless=True,
        verbose=False,
    )
    cfg = CrawlerRunConfig(
        page_timeout=timeout * 1000,
        wait_for=wait_for or None,
        # cache disabled for reproducibility
    )
    try:
        async with AsyncWebCrawler(config=bcfg) as crawler:
            result = await crawler.arun(url=url, config=cfg)
        if not result.success:
            return {"ok": False, "error": result.error_message or "crawl failed"}
        return {
            "ok": True,
            "url": result.url or url,
            "title": getattr(result.metadata, "title", "") if result.metadata else "",
            "markdown": result.markdown or "",
            "chars": len(result.markdown or ""),
            "content_hash": getattr(result, "content_hash", None),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    finally:
        try:
            cdp_proc.terminate()
            cdp_proc.wait(timeout=5)
        except Exception:
            cdp_proc.kill()
        shutil.rmtree(cdp_profile, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--wait-for", default=None, help="CSS selector to wait for")
    ap.add_argument("--no-js", action="store_true")
    args = ap.parse_args(argv)

    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1
    if not args.url:
        ap.print_usage()
        return 2

    result = crawl(args.url, timeout=args.timeout,
                   wait_for=args.wait_for, no_js=args.no_js)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("ok"):
        if result.get("title"):
            print(f"# {result['title']}\n")
        print(result["markdown"])
    else:
        print(f"error: {result.get('error')}", file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
