"""CloakBrowser adapter — stealth Chromium that passes bot detection.

CloakBrowser (https://github.com/.../cloakbrowser, v0.6.3) is a drop-in Playwright
replacement with a stealth Chromium binary and source-level fingerprint patches: the browser
presents real Chrome/Edge fingerprints instead of the automation signature that Playwright's
stock Chromium leaks. It also ships an optional HumanConfig behavioural layer.

Where it sits in the ladder: this is the strongest browser rung — stronger than the plain
`browser_render` (stock headless) and stronger than scrapling's TLS impersonation, because a
real Chromium executes the page's JS *and* hides that it is automated. Cost: needs the
cloakbrowser venv and its Chromium binary.

Opt-in via CLOAKBROWSER_PYTHON env var, else auto-detected at
    ~/.agent-reach/tools/cloakbrowser/venv/Scripts/python.exe   (Windows)
or
    ~/.agent-reach/tools/cloakbrowser/venv/bin/python            (POSIX)

Never import cloakbrowser in-process here: it is called as a subprocess in its own venv, so
the default chain stays dependency-free.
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
import subprocess
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "research-cloakbrowser-v1"

# The runner executes inside the cloakbrowser venv, where `cloakbrowser` and `playwright`
# are importable. It launches the stealth Chromium, loads the page, waits for the network
# to settle, and extracts clean text (and, when asked, the background API responses that
# carry SPA data).
RUNNER = r'''
import json, sys
from cloakbrowser import launch
url = sys.argv[1]
wait_ms = int(sys.argv[2]) if len(sys.argv) > 2 else 3000

browser = launch(headless=True)
try:
    page = browser.new_page()
    # Block nothing; but do not wait forever on never-settling pages.
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=wait_ms)
    except Exception:
        pass
    title = page.title() or ""
    # Prefer article body text; fall back to the whole document.
    text = page.evaluate("""() => {
        const sel = 'article, main, [role=main], .content, .article-content, .post-content';
        const node = document.querySelector(sel);
        const root = node || document.body;
        return root ? root.innerText : '';
    }""")
    html = page.content()
    print(json.dumps({"title": title, "text": text[:100000], "html_len": len(html),
                      "url": page.url}))
finally:
    browser.close()
'''


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _playwright_chromium():
    """Last-resort local Chromium (Playwright cache) for display-less Android/Linux hosts."""
    roots = []
    if os.environ.get('PLAYWRIGHT_BROWSERS_PATH'):
        roots.append(Path(os.environ['PLAYWRIGHT_BROWSERS_PATH']))
    if os.environ.get('XDG_CACHE_HOME'):
        roots.append(Path(os.environ['XDG_CACHE_HOME']) / 'ms-playwright')
    try:
        home = Path.home()
    except RuntimeError:
        return None
    roots += [home / '.cache' / 'ms-playwright', home / 'AppData' / 'Local' / 'ms-playwright',
              home / 'Library' / 'Caches' / 'ms-playwright']
    hits = []
    for root in roots:
        if not root.is_dir():
            continue
        for pattern in ('chromium-*/chrome-linux*/chrome', 'chromium-*/chrome-win*/chrome.exe',
                        'chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium'):
            hits += sorted(root.glob(pattern))
    return sorted(hits)[-1] if hits else None


def existing_browser():
    """Resolve installed executables only. Do not install or open any profile."""
    for key in ('CLOAKBROWSER_BINARY_PATH', 'DEEP_RESEARCH_CLOAKBROWSER_EXE', 'CLOAKBROWSER_EXE'):
        if os.environ.get(key) and Path(os.environ[key]).is_file():
            return Path(os.environ[key])
    for root in (_SKILL_ROOT, _SKILL_ROOT.parent / 'deep-research-loop'):
        for exe in (root / 'vendor/browser/chromium/chrome.exe',
                    root / 'vendor/browser/chromium/chrome'):
            if exe.is_file():
                return exe
    try:
        home = Path.home()
    except RuntimeError:
        return None
    for base in (home / '.cloakbrowser', home / '.agent-reach' / 'cloak-binaries'):
        for pattern in ('chromium-*/chrome', 'chromium-*/chrome.exe', 'chromium-*/chrome-linux*/chrome'):
            hits = sorted(base.glob(pattern))
            if hits:
                return hits[-1]
    return _playwright_chromium()


def find_python() -> str:
    """Return a python in the cloakbrowser venv, or empty string."""
    explicit = os.environ.get("CLOAKBROWSER_PYTHON", "").strip()
    if explicit and Path(explicit).is_file():
        return explicit
    try:
        home = Path.home()
    except RuntimeError:
        return ''
    candidates = [
        home / ".agent-reach" / "tools" / "cloakbrowser" / "venv" / "Scripts" / "python.exe",
        home / ".agent-reach" / "tools" / "cloakbrowser" / "venv" / "bin" / "python",
    ]
    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--wait-ms", type=int, default=3000,
                    help="networkidle wait ceiling in ms (default 3000)")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    py = find_python()
    if not py:
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(), "status": "empty",
            "stop_reason": "UNAVAILABLE", "target": args.url,
            "note": ("cloakbrowser venv not found: set CLOAKBROWSER_PYTHON or install "
                     "agent-reach (which vendors it at ~/.agent-reach/tools/cloakbrowser)"),
            "rows_returned": 0, "items": [],
        }
    else:
        env = os.environ.copy()
        explicit_browser = (env.get('CLOAKBROWSER_BINARY_PATH') or env.get('DEEP_RESEARCH_CLOAKBROWSER_EXE')
                            or env.get('CLOAKBROWSER_EXE') or '')
        local_browser = existing_browser()
        if local_browser and not env.get('CLOAKBROWSER_BINARY_PATH'):
            # Avoid the free-license download path on unattended Android hosts.
            env['CLOAKBROWSER_BINARY_PATH'] = str(local_browser)
        patched_browser = bool(local_browser) and (
            'cloak' in str(local_browser).lower()
            or (bool(explicit_browser) and str(local_browser) == explicit_browser))
        if args.proxy:
            env["HTTP_PROXY"] = args.proxy
            env["HTTPS_PROXY"] = args.proxy
        note = ""
        if local_browser and not patched_browser:
            note = ("local stock Chromium fallback (no CloakBrowser-patched binary); "
                    "stealth quality is reduced")
        payload: dict[str, Any] = {}
        with tempfile.TemporaryDirectory(prefix="cloakbrowser-") as td:
            runner = Path(td) / "runner.py"
            runner.write_text(RUNNER, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [py, "-X", "utf8", str(runner), args.url, str(args.wait_ms)],
                    capture_output=True, timeout=args.timeout, env=env)
                stdout = proc.stdout.decode("utf-8", "replace").strip()
                if proc.returncode == 0 and stdout:
                    payload = json.loads(stdout)
                else:
                    note = proc.stderr.decode("utf-8", "replace")[-200:]
            except subprocess.TimeoutExpired:
                note = "timeout"
            except Exception as exc:  # noqa: BLE001
                note = f"{type(exc).__name__}: {str(exc)[:80]}"

        text = str(payload.get("text") or "").strip()
        ok = bool(text)
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if ok else "empty",
            "target": args.url, "title": payload.get("title", ""),
            "text_chars": len(text), "html_len": payload.get("html_len", 0),
            "final_url": payload.get("url", args.url),
            "items": [{
                "id": f"cloakbrowser:{args.url}",
                "kind": "article", "text": text[:100000],
                "title": payload.get("title", "") or text[:140],
                "url": args.url,
            }] if ok else [],
            "rows_returned": 1 if ok else 0,
            "stop_reason": "OK" if ok else "EMPTY",
            "note": note,
            "authentication": "none: anonymous stealth fetch; no login/identity",
            "cookies_read": False,
            "browser": str(local_browser) if 'local_browser' in locals() else None,
            "stealth_binary": bool(patched_browser),
            "limitations": [
                "Needs the cloakbrowser venv + stealth Chromium binary (free tier).",
                "License tier (license key) unlocks extra stealth; free binary still runs.",
                "Headless by default; the HumanConfig behavioural layer is not applied here.",
            ],
        }

    (out / "cloakbrowser-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                 "target", "text_chars", "note")},
                     ensure_ascii=True))
    return 0 if result.get("rows_returned") else 2


if __name__ == "__main__":
    raise SystemExit(main())
