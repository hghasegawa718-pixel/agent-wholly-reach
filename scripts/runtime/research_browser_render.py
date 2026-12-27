"""Headless-browser renderer: the last rung for pages that ship no data in the HTML.

SPA pricing pages (即梦 / 可灵) return HTTP 200 with a shell and zero embedded state, so
every HTTP-only transport fails: there is simply no price in the bytes. A real browser
executes the page's own JS, which also produces the signatures (x-s/x-t, a_bogus, X-Bogus,
x-zse-96) that pure-Python clients cannot forge.

Why this is safe to run unattended:
  * anonymous — no cookies are loaded from the user's profile, no login is attempted;
  * read-only — it loads a URL and reads visible text + HTML, nothing is typed or clicked;
  * expensive — images/fonts/media are blocked by default to keep a render near 2-4 s.

Usage:
    python scripts/research_browser_render.py URL [--wait-ms 1500] [--wait-selector CSS]
           [--patchright] [--save out.txt] [--json]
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
import sys
import time
from pathlib import Path
from typing import Any

SKILL_ROOT = _SKILL_ROOT
VENDOR = SKILL_ROOT / "vendor" / "runtime" / "scrapling"

DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

BLOCKED_RESOURCES = ("image", "media", "font", "stylesheet")

#: Extracted from the rendered DOM, ordered by precision (same idea as fetch_fallback).
PRICE_PATTERNS = (
    r'"?(?:discountPrice|originalPrice|salePrice|unitPrice|price|amount)"?\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?',
    r"[¥￥]\s*([0-9]+(?:\.[0-9]+)?)",
    r"([0-9]+(?:\.[0-9]+)?)\s*元\s*(?:/|每)?\s*(?:月|年|次|天)?",
    r"([0-9]+)\s*积分",
)


def _ensure_vendor_on_path() -> None:
    if VENDOR.is_dir() and str(VENDOR) not in sys.path:
        sys.path.insert(0, str(VENDOR))


def browser_available() -> dict[str, Any]:
    """Report whether a usable automation stack is present, without launching it."""
    _ensure_vendor_on_path()
    report: dict[str, Any] = {"playwright": False, "patchright": False, "chromium": None}
    try:
        import playwright  # noqa: F401

        report["playwright"] = True
    except ImportError:
        pass
    try:
        import patchright  # noqa: F401

        report["patchright"] = True
    except ImportError:
        pass
    cache = Path.home() / "AppData" / "Local" / "ms-playwright"
    if not cache.is_dir():
        cache = Path.home() / ".cache" / "ms-playwright"
    if cache.is_dir():
        found = sorted(p.name for p in cache.glob("chromium*"))
        report["chromium"] = found[:4] or None
        report["cache"] = str(cache)
    return report


def extract_prices(text: str, limit: int = 40) -> list[str]:
    import re

    found: list[str] = []
    for pattern in PRICE_PATTERNS:
        for match in re.finditer(pattern, text or ""):
            value = match.group(1)
            try:
                if float(value) <= 0:
                    continue
            except ValueError:
                continue
            if value not in found:
                found.append(value)
            if len(found) >= limit:
                return found
    return found


def render(
    url: str,
    *,
    timeout: float = 30.0,
    wait_ms: int = 1200,
    wait_selector: str | None = None,
    block_assets: bool = True,
    use_patchright: bool = False,
    headless: bool = True,
    proxy: str | None = None,
    scroll: bool = True,
    return_cookies: bool = False,
) -> dict[str, Any]:
    """Render a URL in a local headless browser and return visible text + prices."""
    _ensure_vendor_on_path()
    started = time.time()
    launch_errors: list[str] = []

    try:
        if use_patchright:
            from patchright.sync_api import sync_playwright  # type: ignore
        else:
            from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError as exc:
        return {"ok": False, "via": "browser_render", "reason": "browser_stack_missing",
                "error": f"{type(exc).__name__}: {exc}",
                "hint": "playwright/patchright 未安装；vendor/runtime/scrapling 已随包提供，"
                        "确认其路径已加入 sys.path",
                "available": browser_available()}

    try:
        with sync_playwright() as pw:
            launch_kwargs: dict[str, Any] = {
                "headless": headless,
                "args": ["--disable-blink-features=AutomationControlled",
                         "--no-first-run", "--no-default-browser-check",
                         "--disable-dev-shm-usage"],
            }
            if proxy:
                launch_kwargs["proxy"] = {"server": proxy}
            browser = pw.chromium.launch(**launch_kwargs)
            try:
                context = browser.new_context(
                    user_agent=DEFAULT_UA,
                    locale="zh-CN",
                    timezone_id="Asia/Shanghai",
                    viewport={"width": 1366, "height": 900},
                    java_script_enabled=True,
                )
                page = context.new_page()
                if block_assets:
                    page.route(
                        "**/*",
                        lambda route: route.abort()
                        if route.request.resource_type in BLOCKED_RESOURCES
                        else route.continue_(),
                    )
                page.goto(url, wait_until="domcontentloaded", timeout=int(timeout * 1000))
                if wait_selector:
                    try:
                        page.wait_for_selector(wait_selector, timeout=int(timeout * 1000))
                    except Exception as exc:  # noqa: BLE001 - selector is best-effort
                        launch_errors.append(f"selector {wait_selector}: {type(exc).__name__}")
                if scroll:
                    for _ in range(3):
                        page.mouse.wheel(0, 1200)
                        page.wait_for_timeout(250)
                page.wait_for_timeout(wait_ms)
                text = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
                html = page.content()
                title = page.title()
                final_url = page.url
                cookies = context.cookies()
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - a missing browser binary must not crash callers
        return {"ok": False, "via": "browser_render", "reason": "browser_launch_failed",
                "error": f"{type(exc).__name__}: {exc}"[:400],
                "warnings": launch_errors, "available": browser_available()}

    prices = extract_prices("\n".join([text, html]))
    # A login/challenge page renders perfectly and yields no data. egress_probe already knows
    # these signatures (the zhihu case matches "安全验证 - 知乎" and "account/unhuman"), but this
    # rung never consulted it, so a wall came back as ok=True with text like
    # "请您登录后查看更多专业优质内容" -- the same class of bug as old.reddit's 340 KB login shell.
    try:
        import research_egress_probe as _eg
        _probe_text = " ".join(str(v) for v in (title, text, final_url) if v)
        _walls = _eg.detect_walls(_probe_text)
    except Exception:  # noqa: BLE001
        _walls = []
    result = {
        "ok": bool(text.strip()) and not _walls,
        "via": "browser_render",
        "url": url,
        "final_url": final_url,
        "title": title,
        "text": text,
        "html_bytes": len(html),
        "prices": prices,
        "cookie_count": len(cookies),
        # Names always; values only when the caller explicitly asked for a challenge bridge.
        # A JS challenge (mafengwo answers 202 + /<token>/probe.js) is solved by *running*
        # probe.js and letting it set its cookie -- which is exactly what this gives back.
        "cookie_names": sorted({c["name"] for c in cookies})[:24],
        **({"cookies": [{"name": c["name"], "value": c["value"], "domain": c.get("domain")}
                        for c in cookies]}
           if return_cookies else {}),
        "warnings": launch_errors,
        "ms": int((time.time() - started) * 1000),
        "engine": "patchright" if use_patchright else "playwright",
        "blocked_assets": block_assets,
    }
    if _walls:
        result["walls"] = _walls
        result["stop_reason"] = "WALL:" + str(_walls[0]).split(":")[0]
    # Some SPAs start hidden behind a stylesheet-driven initial state: with CSS blocked the
    # body renders as an empty string. Measured on 即梦 /ai-tool/pricing -- blocked gave 0
    # chars, unblocked gave 1400 chars with the real price banner. Pay the extra ~3 s once.
    if not result["ok"] and block_assets:
        retry = render(url, timeout=timeout, wait_ms=wait_ms, wait_selector=wait_selector,
                       block_assets=False, use_patchright=use_patchright, headless=headless,
                       proxy=proxy, scroll=scroll, return_cookies=return_cookies)
        retry["retried_without_asset_block"] = True
        retry["first_attempt_ms"] = result["ms"]
        return retry
    return result


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("url", nargs="?")
    parser.add_argument("--check", action="store_true", help="only report whether the stack is usable")
    parser.add_argument("--wait-ms", type=int, default=1200)
    parser.add_argument("--wait-selector", default=None)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--patchright", action="store_true", help="use the anti-detection fork")
    parser.add_argument("--no-block-assets", action="store_true")
    parser.add_argument("--no-scroll", action="store_true")
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--save", default=None)
    parser.add_argument("--preview", type=int, default=400)
    parser.add_argument("--json", action="store_true", help="emit JSON report (default; compatibility flag)")
    args = parser.parse_args(argv)

    if args.check or not args.url:
        print(json.dumps(browser_available(), ensure_ascii=False, indent=2))
        return 0

    result = render(args.url, timeout=args.timeout, wait_ms=args.wait_ms,
                    wait_selector=args.wait_selector, block_assets=not args.no_block_assets,
                    use_patchright=args.patchright, proxy=args.proxy, scroll=not args.no_scroll)
    report = dict(result)
    if args.save and result.get("text"):
        path = Path(args.save)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result["text"], encoding="utf-8")
        report["text_file"] = str(path)
    report["chars"] = len(result.get("text") or "")
    report["text"] = (result.get("text") or "")[: args.preview]
    report.pop("html_bytes", None) if report.get("ok") else None
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 3


if __name__ == "__main__":
    raise SystemExit(main())
