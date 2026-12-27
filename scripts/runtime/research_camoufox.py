"""Camoufox/camoucat bridge: the Firefox-based anti-detect browser, optional tier.

The Python package is vendored; the browser binary itself (~2.4GB, MPL-2.0) is fetched
on demand with `camoucat fetch` and cached under the vendor dir. Until the operator
fetches it, this tier reports NEED_SETUP with the exact one-shot command.

Usage:
    python research_camoufox.py --health            check package + browser readiness
    python research_camoufox.py --install           run camoucat fetch (downloads browser)
    python research_camoufox.py <url> [--json]      fetch a page through Camoufox

Firefox-based fingerprint rotation is the fallback when Chromium-based stealth
(cloakbrowser/crawl4ai) is blocked.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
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

SCHEMA = "research-camoufox-v1"


def browser_dir() -> Path:
    """Where camoucat stores its Firefox build (vendored preference, then user cache)."""
    env = os.environ.get("CAMOUCAT_PATH")
    if env:
        return Path(env)
    vendored = _SKILL_ROOT / "vendor" / "browser" / "camoucat"
    if vendored.is_dir() and list(vendored.rglob("firefox*")):
        return vendored
    # camoucat's normal install cache (observed on Windows; camoucat path).
    local = os.environ.get("LOCALAPPDATA")
    if local:
        for cand in (Path(local) / "camoufox" / "camoufox" / "Cache",
                     Path(local) / "camoucat" / "camoucat" / "Cache",
                     Path(local) / "camoucat" / "Cache"):
            if cand.is_dir() and list(cand.rglob("firefox*")):
                return cand
    return vendored


def health() -> dict:
    out = {"ok": True, "package": None, "browser": None}
    try:
        import camoucat
        out["package"] = str(getattr(camoucat, "__version__", "installed"))
    except Exception as exc:  # noqa: BLE001
        out["ok"] = False
        out["error"] = f"camoucat import failed: {exc}"
        return out
    if browser_dir().is_dir() and list(browser_dir().rglob("firefox*")):
        out["browser"] = str(browser_dir())
    else:
        out["browser"] = None
        out["ok"] = False
        out["hint"] = ("Camoufox 浏览器本体未安装：运行 "
                       "`python research_camoufox.py --install`（下载 ~2.4GB）")
    return out


def install() -> dict:
    browser_dir().mkdir(parents=True, exist_ok=True)
    os.environ["CAMOUCAT_PATH"] = str(browser_dir())
    try:
        import camoucat
        # fetch the browser into the vendored dir
        from camoucat import fetch
        fetch()
        return health()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def fetch_page(url: str, timeout: int = 60) -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": h.get("error"), "hint": h.get("hint"),
                "health": h}
    os.environ["CAMOUCAT_PATH"] = str(browser_dir())
    try:
        from camoucat import Camoucat
        with Camoucat(headless=True) as browser:
            page = browser.new_page()
            page.goto(url, timeout=timeout * 1000)
            return {"ok": True, "title": page.title(),
                    "content": page.content(), "url": page.url}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args(argv)

    if args.install:
        result = install()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1
    if not args.url:
        ap.print_usage()
        return 2

    result = fetch_page(args.url, timeout=args.timeout)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("ok"):
        print(result["content"])
    else:
        print(f"error: {result.get('error')} {result.get('hint') or ''}",
              file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
