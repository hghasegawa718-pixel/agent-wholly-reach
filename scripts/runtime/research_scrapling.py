"""Scrapling adapter — optional stealth/Cloudflare tier via an isolated venv.

Repo: D4Vinci/Scrapling, BSD-3-Clause (permissive). Version 0.5.1.
Already validated inside DRL (wechat 60,707 markdown chars); this wires it into AWR.

Measured 2026-11-29:
    Fetcher.get(impersonate=chrome)    static quotes     10 quotes, 2.2s
    StealthyFetcher.fetch (headless)   JS-only quotes    10 quotes, 6.6s
    StealthyFetcher solve_cloudflare   nopecha demo      174,595 chars, title read, 99s

Unique value over our trafilatura->Jina->Crawl4AI chain: TLS fingerprint impersonation
(chrome/edge/safari_ios/chrome_android) and Cloudflare Turnstile solving. Runs via SCRAPLING_PYTHON, a vendored tree, or (Android/Linux) the active interpreter
when scrapling + patchright are importable. A display-less host auto-starts Xvfb for
headed --solve-cloudflare when Xvfb is installed; otherwise it falls back to headless.
Never import scrapling in-process here.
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
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

SCHEMA = "research-scrapling-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


RUNNER = r"""
import json, os, sys
from pathlib import Path


def ensure_browser():
    if os.environ.get("SCRAPLING_EXECUTABLE_PATH"):
        return
    try:
        from patchright.sync_api import sync_playwright
        pw = sync_playwright().start()
        try:
            exe = pw.chromium.executable_path
        finally:
            pw.stop()
        if exe and os.path.isfile(exe):
            return
    except Exception:
        pass
    bases = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        bases.append(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]))
    if os.environ.get("XDG_CACHE_HOME"):
        bases.append(Path(os.environ["XDG_CACHE_HOME"]) / "ms-playwright")
    bases.append(Path.home() / ".cache" / "ms-playwright")
    bases.append(Path.home() / "AppData" / "Local" / "ms-playwright")
    hits = []
    for base in bases:
        for pattern in ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-win*/chrome.exe",
                        "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"):
            hits += sorted(base.glob(pattern))
    if hits:
        os.environ["SCRAPLING_EXECUTABLE_PATH"] = str(sorted(hits)[-1])

ensure_browser()
from scrapling.fetchers import Fetcher, StealthyFetcher, StealthySession
url = sys.argv[1]
mode = sys.argv[2]
impersonate = sys.argv[3] if len(sys.argv) > 3 else "chrome"
solve_cf = len(sys.argv) > 4 and sys.argv[4] == "1"
force_headless = len(sys.argv) > 5 and sys.argv[5] == "1"

page = None
api_capture = []
if mode == "stealth":
    # One browser session lets record_requests() collect the background API responses that
    # actually carry SPA data -- then network.search() reads them without re-sending.
    # Headed mode is materially more reliable for Turnstile/interstitial challenges;
    # keep headless only for plain JS rendering without an explicit solver request.
    with StealthySession(headless=(not solve_cf) or force_headless, record_requests=True) as session:
        page = session.fetch(url, solve_cloudflare=solve_cf)
        try:
            api_capture = [str(r.get("body") or "")[:4000]
                           for r in session.network.search(limit=20)]
        except Exception:
            api_capture = []
elif mode == "js":
    with StealthySession(headless=True, record_requests=True) as session:
        page = session.fetch(url)
        try:
            api_capture = [str(r.get("body") or "")[:4000]
                           for r in session.network.search(limit=20)]
        except Exception:
            api_capture = []
else:
    # Fetcher.get supports impersonate across chrome/edge/safari_ios/chrome_android.
    page = Fetcher.get(url, impersonate=impersonate)

markdown = ""
try:
    # page.markdown() is the advertised "clean, sanitized, LLM-ready Markdown" -- prefer it
    # over css-joined text so tables/lists/headings survive.
    markdown = page.markdown()
except Exception:
    markdown = ""
if not markdown:
    try:
        markdown = str(page.body)
    except Exception:
        markdown = ""

print(json.dumps({
    "body_len": len(getattr(page, "body", "") or ""),
    "markdown": markdown[:100000],
    "api_capture": api_capture,
}))
"""



def _start_virtual_display():
    """Start Xvfb on a free display for headed solving on display-less hosts."""
    if os.name == "nt":
        return "", None
    exe = shutil.which("Xvfb")
    if not exe:
        return "", None
    for number in range(90, 140):
        sock = Path(f"/tmp/.X11-unix/X{number}")
        if sock.exists():
            continue
        try:
            proc = subprocess.Popen(
                [exe, f":{number}", "-screen", "0", "1440x900x24", "-ac", "-nolisten", "tcp"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return "", None
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and proc.poll() is None:
            if sock.exists():
                return f":{number}", proc
            time.sleep(0.1)
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    return "", None


def _stop_virtual_display(proc) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--mode", choices=("fast", "js", "stealth"), default="fast")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--python", default=os.environ.get("SCRAPLING_PYTHON", ""))
    ap.add_argument("--impersonate", default="chrome",
                    choices=("chrome", "edge", "safari_ios", "chrome_android"),
                    help="TLS fingerprint target (default: chrome)")
    ap.add_argument("--solve-cloudflare", action="store_true",
                    help="opt-in: let stealth mode solve Cloudflare Turnstile (slow, needs patchright chromium)")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    py = args.python
    vendor_path = ""
    if not py or not Path(py).is_file():
        # Auto-fallback: the vendored scrapling-runtime is a pure-Python package
        # tree; the current interpreter can import it via PYTHONPATH.  This makes
        # the tier WORK by default instead of a permanent no-op when no external
        # venv was configured.  An explicit SCRAPLING_PYTHON still wins.
        cand = _SKILL_ROOT / "vendor" / "runtime" / "scrapling"
        if (cand / "scrapling").is_dir():
            py = _sys.executable
            vendor_path = str(cand)
    if not py or not Path(py).is_file():
        # Android/Linux hosts commonly install Scrapling into the active interpreter
        # (pip / pipx); do not require a separate venv there.
        try:
            import importlib.util as _ilu
            if (_ilu.find_spec("scrapling") is not None
                    and _ilu.find_spec("patchright") is not None):
                py = _sys.executable
        except Exception:
            pass
    if not py or not Path(py).is_file():
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(), "status": "empty",
            "stop_reason": "UNAVAILABLE", "target": args.url,
            "note": ("scrapling runtime unavailable: no SCRAPLING_PYTHON, vendored "
                     "scrapling-runtime, or importable scrapling in this interpreter; "
                     "this tier is optional"),
            "rows_returned": 0, "items": [],
        }
    else:
        env = os.environ.copy()
        if vendor_path:
            env["PYTHONPATH"] = vendor_path + os.pathsep + env.get("PYTHONPATH", "")
        if args.proxy:
            env["HTTP_PROXY"] = args.proxy
            env["HTTPS_PROXY"] = args.proxy
        # Headed mode is materially more reliable for Turnstile, but display-less
        # Android/Linux hosts have no DISPLAY. Start a private Xvfb when available;
        # otherwise fall back to headless instead of dying at browser launch.
        display_used, headless_forced, xvfb_proc = "", False, None
        if args.solve_cloudflare and args.mode == "stealth":
            if env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
                display_used = env.get("DISPLAY") or "wayland"
            elif env.get("AWR_SCRAPLING_HEADLESS") == "1":
                headless_forced = True
            else:
                display_used, xvfb_proc = _start_virtual_display()
                if display_used:
                    env["DISPLAY"] = display_used
                else:
                    headless_forced = True
        note = ""
        payload: dict[str, Any] = {}
        with tempfile.TemporaryDirectory(prefix="scrapling-") as td:
            runner = Path(td) / "runner.py"
            runner.write_text(RUNNER, encoding="utf-8")
            try:
                impersonate = getattr(args, "impersonate", "chrome") or "chrome"
                run_argv = [py, "-X", "utf8", str(runner), args.url, args.mode, impersonate]
                if args.solve_cloudflare:
                    run_argv.append("1")
                if headless_forced:
                    run_argv.append("1")
                proc = subprocess.run(run_argv, capture_output=True, timeout=args.timeout, env=env)
                stdout = proc.stdout.decode("utf-8", "replace").strip()
                if proc.returncode == 0 and stdout:
                    payload = json.loads(stdout)
                else:
                    note = proc.stderr.decode("utf-8", "replace")[-200:]
            except subprocess.TimeoutExpired:
                note = "timeout"
            except Exception as e:
                note = f"{type(e).__name__}: {str(e)[:80]}"
            finally:
                _stop_virtual_display(xvfb_proc)

        markdown = str(payload.get("markdown") or "")
        api_capture = payload.get("api_capture") or []
        text = markdown  # markdown is the text; css-joined text is gone
        ok = bool(text)
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "ok" if ok else "empty",
            "target": args.url,
            "mode": args.mode,
            "solve_cloudflare": bool(args.solve_cloudflare),
            "browser_mode": ("headless" if (not args.solve_cloudflare or headless_forced
                                            or args.mode != "stealth") else "headed"),
            "display": display_used,
            "headless_forced": bool(headless_forced),
            "body_len": payload.get("body_len", 0),
            "text_chars": len(text),
            "api_capture_count": len(api_capture),
            "items": [{
                "id": f"scrapling:{args.url}",
                "kind": "article",
                "text": text[:30000],
                "title": text[:140],
                "url": args.url,
            }] if ok else [],
            "rows_returned": 1 if ok else 0,
            "stop_reason": "OK" if ok else "EMPTY",
            "note": note,
            "authentication": "none: public page fetch; no login/identity rotation",
            "cookies_read": False,
            "limitations": [
                "Optional tier: needs scrapling[fetchers] + patchright via SCRAPLING_PYTHON, "
                "vendor/runtime/scrapling, or the active interpreter, plus a Chromium binary.",
                "Headless fallback is used when no DISPLAY/WAYLAND_DISPLAY and Xvfb is absent.",
                "stealth mode can take ~100s on a Cloudflare challenge page.",
                "BSD-3-Clause: called as a subprocess, source not vendored into AWR.",
            ],
        }

    (out / "scrapling-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "target", "text_chars", "note")},
                     ensure_ascii=True))
    return 0 if result.get("rows_returned") else 2


if __name__ == "__main__":
    raise SystemExit(main())
