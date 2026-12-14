"""Read a public Ctrip Q&A page in an anonymous real browser.

Plain HTTP gets a verification shell on this route in some networks. A fresh
non-persistent browser context renders the site's own page normally; this
adapter only projects what the rendered DOM contains. It never reads a cookie,
token, browser profile or login state, and it performs no manual CAPTCHA
action. Counts are hints and every result is complete=false.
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
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-ctrip-ask-browser-v1"
URL_RE = re.compile(r"^https://you\.ctrip\.com/asks/detail\?askId=\d+")
EXTRACT_JS = r"""
(() => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const h1 = document.querySelector('h1');
  const title = h1 ? clean(h1.innerText) : '';
  const h2 = [...document.querySelectorAll('h2')].find(e => clean(e.textContent).includes('全部回答'));
  const hintMatch = h2 ? clean(h2.innerText).match(/\((\d+)\)/) : null;
  const wrap = h2 ? h2.parentElement.parentElement : null;
  const answers = [];
  if (wrap) {
    for (const el of [...wrap.children]) {
      const cls = (el.className || '').toString();
      if (!cls.includes('border-b') || !cls.includes('p-4')) continue;
      const lines = (el.innerText || '').split('\n').map(clean).filter(Boolean);
      const stampIndex = lines.findIndex(x => x.startsWith('发布于 '));
      const useful = lines.find(x => x.startsWith('有用 '));
      const body = lines.slice(stampIndex >= 0 ? stampIndex + 1 : 1)
        .filter(x => !x.startsWith('有用 ')).join(' ').trim();
      answers.push({
        author: lines[0] || '',
        time: stampIndex >= 0 ? lines[stampIndex].slice(3) : '',
        body: body,
        useful_hint: useful ? useful.slice(3) : '',
        text_chars: body.length,
      });
    }
  }
  const related = [...document.querySelectorAll('a[href*="/asks/"]')]
    .map(a => ({text: clean(a.innerText), href: a.href}))
    .filter(x => x.text && /\d+\s*个回答/.test(x.text))
    .slice(0, 30);
  return {title, answer_count_hint: hintMatch ? Number(hintMatch[1]) : null,
          answers, related_questions: related, body_text: clean(document.body.innerText).slice(0, 20000)};
})()
"""


def project(page: dict[str, Any] | None) -> dict[str, Any]:
    page = page if isinstance(page, dict) else {}
    answers = page.get("answers") if isinstance(page.get("answers"), list) else []
    related = page.get("related_questions") if isinstance(page.get("related_questions"), list) else []
    return {
        "title": str(page.get("title") or ""),
        "answer_count_hint": page.get("answer_count_hint"),
        "answers": answers,
        "answers_read": len(answers),
        "related_questions": related,
        "body_text": str(page.get("body_text") or "")[:20000],
    }


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def capture(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000,
        "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["you.ctrip.com"],
                           "maxEntries": 20, "maxBodyBytes": 4_000_000},
        "actions": [{"type": "wait", "ms": 9000},
                    {"type": "evaluate", "js": EXTRACT_JS, "label": "ctrip"}],
        "extract": {"text": False, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if not line.strip().startswith("{"):
            continue
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if "results" in value:
            return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1200:]}


def run(args: argparse.Namespace) -> dict[str, Any]:
    if not URL_RE.match((args.url or "").strip()):
        raise SystemExit("a public https://you.ctrip.com/asks/detail?askId=<id> URL is required")
    out = Path(args.output_dir).resolve()
    marker = out / "ctrip-ask-browser-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}
    out.mkdir(parents=True, exist_ok=True)
    bridge = capture(args.url, args.proxy, args.timeout)
    page = None
    for item in bridge.get("results") or []:
        if item.get("label") == "ctrip" and isinstance(item.get("value"), dict):
            page = item["value"]
            break
    receipts: list[dict[str, Any]] = []
    if page is not None:
        raw = json.dumps(page, ensure_ascii=False, indent=2).encode("utf-8")
        (out / "rendered-page.json").write_bytes(raw)
        receipts.append({"kind": "rendered_dom", "file": "rendered-page.json",
                         "bytes": len(raw), "sha256": sha256(raw)})
    for index, net in enumerate(bridge.get("network") or []):
        body = net.get("body") or ""
        if not body:
            continue
        raw = body.encode("utf-8")
        name = f"network-{index + 1}.body"
        (out / name).write_bytes(raw)
        receipts.append({"kind": "network_response", "url": str(net.get("url", ""))[:300],
                         "file": name, "bytes": len(raw), "sha256": sha256(raw)})
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "captcha_solved_by_human": False,
        "automatic_retries": 0, "proxy_explicit": bool(args.proxy),
        "route": "fresh anonymous browser context, site-rendered DOM only",
        "status": "ok" if page is not None else "failed",
        **project(page),
        "receipts": receipts, "complete": False,
        "limitations": [
            "Only the currently rendered public answers and related links are collected.",
            "The site may clear its own JavaScript verification in a normal browser; no human CAPTCHA action is performed or claimed.",
            "Counts are hints; hidden, deleted and unrendered answers are not claimed.",
            "No login, cookie value, token or browser profile is read.",
        ],
    }
    if page is None:
        result["error"] = bridge.get("error") or "rendered_dom_unavailable"
        result["bridge_stderr"] = bridge.get("stderr", "")[-800:]
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=60)
    result = run(parser.parse_args())
    print(json.dumps({k: v for k, v in result.items() if k in (
        "schema", "status", "answers_read", "answer_count_hint", "title", "error", "complete")},
        ensure_ascii=False))


if __name__ == "__main__":
    main()
