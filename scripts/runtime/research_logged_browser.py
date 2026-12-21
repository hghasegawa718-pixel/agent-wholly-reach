"""Read a public or user-authorized page in the local persistent browser.

The user explicitly authorized using cookies and login state. This adapter
never reads, prints or persists cookie values, tokens or credentials; it only
drives an existing browser profile and saves visible page text with a receipt.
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
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
SCHEMA = "research-logged-browser-v1"


def _runtime():
    import research_xhs_browser as xb
    return xb._node_exe(), xb._node_modules(), xb._cloak_exe()


EXTRACT_JS = r"""(() => {
  const t = document.body.innerText || '';
  return JSON.stringify({
    title: document.title,
    url: location.href,
    length: t.length,
    text: t.slice(0, 30000),
    login_hint: /Log in|Sign in|登录|Please log in/.test(t.slice(0, 2500)),
    links: document.querySelectorAll('a').length,
    buttons: document.querySelectorAll('button,[role=button]').length
  });
})()"""


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "url": args.url,
        "status": "failed",
        "route": "persistent_browser_dom",
        "authentication": "existing_browser_profile",
        "cookies_read": False,
        "credential_values_persisted": False,
        "profile_dir_used": bool(args.profile_dir),
        "proxy_used": bool(args.proxy),
        "automatic_retries": 0,
        "error": None,
        "limitations": [
            "Only visible page text is retained; a platform counter is a hint, not proof of a complete tree.",
            "Cookie values, tokens and credentials are never read or written; the browser profile is used only by the browser process.",
            "Automatic waiting is bounded; dynamic comment trees may need additional selectors or clicks.",
        ],
    }
    try:
        node, modules, browser = _runtime()
    except Exception as exc:
        result["error"] = f"runtime_unavailable:{type(exc).__name__}"
        (out / "logged-browser-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 2
    actions = [{"type": "wait", "ms": args.wait_ms}]
    for selector in args.click:
        actions += [
            {"type": "evaluate", "js": "(()=>{const e=document.querySelector(%s);if(e){e.click();return 'clicked'}return 'not_found'})()" % json.dumps(selector),
             "label": "click_" + str(len(actions))},
            {"type": "wait", "ms": args.click_wait_ms},
        ]
    for step in range(args.scroll_steps):
        actions += [
            {"type": "evaluate", "js": "window.scrollTo(0,document.body.scrollHeight);'scrolled'", "label": f"scroll_{step}"},
            {"type": "wait", "ms": args.scroll_ms},
        ]
    actions.append({"type": "evaluate", "js": EXTRACT_JS, "label": "extract"})
    task = {"url": args.url, "persist": True, "headless": not args.headed,
            "timeout": args.timeout, "waitUntil": "domcontentloaded", "actions": actions,
            "extract": {"title": True, "url": True}}
    env = dict(os.environ, PLAYWRIGHT_NODE_MODULES=str(modules),
               CLOAKBROWSER_EXE=str(browser), RESEARCH_PUBLIC_BROWSER_EXE=str(browser))
    if args.profile_dir:
        env["RESEARCH_PUBLIC_BROWSER_PROFILE"] = str(Path(args.profile_dir).resolve())
    if args.proxy:
        task["proxy"] = args.proxy
    try:
        proc = subprocess.run([str(node), str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=env, timeout=args.timeout + 90)
        page = json.loads(proc.stdout.strip().splitlines()[-1]) if proc.stdout.strip() else {}
        (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
        (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
        rows = [row for row in (page.get("results") or []) if row.get("label") == "extract"]
        payload = json.loads(rows[-1]["value"]) if rows and isinstance(rows[-1].get("value"), str) else {}
        if payload:
            (out / "page.txt").write_text(payload.get("text", ""), encoding="utf-8")
            result.update({"status": "ok", "page": {k: v for k, v in payload.items() if k != "text"},
                           "text_sha256": hashlib.sha256(payload.get("text", "").encode("utf-8")).hexdigest(),
                           "clicks": [r.get("value") for r in (page.get("results") or []) if str(r.get("label", "")).startswith("click_")]})
        else:
            result["error"] = str(page.get("error") or "no_extract")
    except Exception as exc:
        result["error"] = f"browser_error:{type(exc).__name__}"
    (out / "logged-browser-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "error": result["error"],
                      "length": (result.get("page") or {}).get("length")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--profile-dir", help="Optional copy of the persistent browser profile")
    parser.add_argument("--wait-ms", type=int, default=6000)
    parser.add_argument("--click", action="append", default=[], help="CSS selector to click, repeatable")
    parser.add_argument("--click-wait-ms", type=int, default=2000)
    parser.add_argument("--scroll-steps", type=int, default=0)
    parser.add_argument("--scroll-ms", type=int, default=1200)
    parser.add_argument("--timeout", type=int, default=90000)
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args(argv)
    if not 1000 <= args.wait_ms <= 30000 or not 10000 <= args.timeout <= 180000:
        parser.error("wait-ms 1000-30000 and timeout 10000-180000 required")
    if not 0 <= args.scroll_steps <= 50:
        parser.error("scroll-steps 0-50 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
