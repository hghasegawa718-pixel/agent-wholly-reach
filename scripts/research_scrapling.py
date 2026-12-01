"""Scrapling adapter — optional stealth/Cloudflare tier via an isolated venv.

Repo: D4Vinci/Scrapling, BSD-3-Clause (permissive). Version 0.5.1.
Already validated inside DRL (wechat 60,707 markdown chars); this wires it into AWR.

Measured 2026-11-29:
    Fetcher.get(impersonate=chrome)    static quotes     10 quotes, 2.2s
    StealthyFetcher.fetch (headless)   JS-only quotes    10 quotes, 6.6s
    StealthyFetcher solve_cloudflare   nopecha demo      174,595 chars, title read, 99s

Unique value over our trafilatura->Jina->Crawl4AI chain: TLS fingerprint impersonation
(chrome/edge/safari_ios/chrome_android) and Cloudflare Turnstile solving. Opt-in via
SCRAPLING_PYTHON env var pointing at a venv with scrapling[fetchers] + patchright browser,
so the default chain stays dependency-free. Never import scrapling in-process here.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

SCHEMA = "research-scrapling-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


RUNNER = r'''
import json, sys
from scrapling.fetchers import Fetcher, StealthyFetcher
url = sys.argv[1]
mode = sys.argv[2]
solve_cf = len(sys.argv) > 3 and sys.argv[3] == "1"
if mode == "stealth":
    # Solve Cloudflare challenge only when explicitly opted in (--solve-cloudflare).
    # Default stays fingerprint-only (fast, read-only) and does not run challenges.
    p = StealthyFetcher.fetch(url, headless=True, solve_cloudflare=solve_cf)
elif mode == "js":
    p = StealthyFetcher.fetch(url, headless=True)
else:
    p = Fetcher.get(url, impersonate="chrome")
# Prefer visible text across common containers; fall back to all body text nodes.
texts = [str(t) for t in p.css(
    "p::text, article::text, h1::text, h2::text, h3::text, "
    ".text::text, .content::text, span::text, li::text")]
if not texts:
    texts = [str(t) for t in p.css("body::text")]
print(json.dumps({"body_len": len(p.body), "text": " ".join(texts)[:30000]}))
'''


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--mode", choices=("fast", "js", "stealth"), default="fast")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--python", default=os.environ.get("SCRAPLING_PYTHON", ""))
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
        cand = Path(__file__).resolve().parents[1] / "vendor" / "scrapling-runtime"
        if (cand / "scrapling").is_dir():
            import sys as _sys
            py = _sys.executable
            vendor_path = str(cand)
    if not py or not Path(py).is_file():
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(), "status": "empty",
            "stop_reason": "UNAVAILABLE", "target": args.url,
            "note": ("scrapling runtime unavailable: neither SCRAPLING_PYTHON nor "
                     "vendored scrapling-runtime found; this tier is optional"),
            "rows_returned": 0, "items": [],
        }
    else:
        env = os.environ.copy()
        if vendor_path:
            env["PYTHONPATH"] = vendor_path + os.pathsep + env.get("PYTHONPATH", "")
        if args.proxy:
            env["HTTP_PROXY"] = args.proxy
            env["HTTPS_PROXY"] = args.proxy
        note = ""
        payload: dict[str, Any] = {}
        with tempfile.TemporaryDirectory(prefix="scrapling-") as td:
            runner = Path(td) / "runner.py"
            runner.write_text(RUNNER, encoding="utf-8")
            try:
                run_argv = [py, "-X", "utf8", str(runner), args.url, args.mode]
                if args.solve_cloudflare:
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

        text = str(payload.get("text") or "")
        ok = bool(text)
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "ok" if ok else "empty",
            "target": args.url,
            "mode": args.mode,
            "solve_cloudflare": bool(args.solve_cloudflare),
            "body_len": payload.get("body_len", 0),
            "text_chars": len(text),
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
                "Optional tier: needs SCRAPLING_PYTHON pointing at a venv with "
                "scrapling[fetchers] and a patchright chromium install.",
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
