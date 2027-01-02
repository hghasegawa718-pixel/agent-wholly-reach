#!/usr/bin/env python3
"""Anonymous SMZDM (什么值得买) keyword search via CloakBrowser.

The search page is protected by a small JS probe; ordinary HTTP returns a
probe shell.  CloakBrowser (stealth Chromium) renders the real result cards,
from which this adapter projects only public title/link/price hints.  No
login, cookie or profile is read.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _browser_runtime import venv_interpreter

SCHEMA = "research-smzdm-search-v1"
RUNNER = r'''
import json, sys
from cloakbrowser import launch
url = sys.argv[1]
blocked = bool(int(sys.argv[2])) if len(sys.argv) > 2 else False
browser = launch(headless=True)
try:
    page = browser.new_page()
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=12000)
    except Exception:
        pass
    page.wait_for_timeout(2500)
    data = page.evaluate("""() => {
      const seen = new Set(); const out = [];
      for (const a of document.querySelectorAll('a[href]')) {
        const href = a.href || ''; const txt = (a.innerText || '').trim().replace(/\\s+/g, ' ');
        if (!txt || !href) continue;
        if (!/smzdm\\.com\\/(p\\/|article|wiki|youhui)/.test(href)) continue;
        if (href.includes('#comments') || href.includes('/wiki/')) continue;
        const m = href.match(/^(https?:\\/\\/[^/]+\\/(?:p\\/|article)[^/?#]+)/);
        const key = m ? m[1] : href;
        if (seen.has(key)) continue; seen.add(key);
        let card = a.closest('li, article, .feed-row, .search-result, .z-feed, [class*="feed"]');
        let meta = card ? (card.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean).slice(0, 12) : [];
        out.push({href: key, title: txt.slice(0, 220), meta: meta.slice(0, 12)});
        if (out.length >= 60) break;
      }
      return {title: document.title || '', url: location.href, links: out};
    }""")
    print(json.dumps(data, ensure_ascii=False))
finally:
    browser.close()
'''


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_python() -> str:
    return venv_interpreter("CLOAKBROWSER_PYTHON", Path.home() / ".agent-reach/tools/cloakbrowser/venv")


def normalize_links(payload: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in (payload.get("links") or []):
        href = str(item.get("href") or "").strip()
        title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()
        if not href or not title or href in seen:
            continue
        seen.add(href)
        meta = [str(x).strip() for x in (item.get("meta") or []) if str(x).strip()]
        price = next((x for x in meta if "¥" in x or x.startswith("原价")), None)
        source = next((x for x in meta if x in ("京东", "天猫精选", "天猫", "抖音商城", "拼多多", "淘宝")), None)
        rows.append({
            "title": title, "url": href, "price_hint": price, "source": source,
            "meta": meta[:12],
        })
        if len(rows) >= max(1, limit):
            break
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=90)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    py = find_python()
    if not py:
        payload = {"schema": SCHEMA, "retrieved_at": now(), "query": args.query,
                   "status": "unavailable", "stop_reason": "CLOAKBROWSER_UNAVAILABLE",
                   "items": [], "complete": False}
        (out / "smzdm-search-result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "unavailable", "items_returned": 0}))
        return 2
    url = "https://search.smzdm.com/?" + "c=home&s=" + __import__("urllib.parse").parse.quote(args.query)
    with tempfile.TemporaryDirectory(prefix="smzdm-search-") as td:
        runner = Path(td) / "runner.py"
        runner.write_text(RUNNER, encoding="utf-8")
        try:
            proc = subprocess.run([py, str(runner), url, "0"], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=args.timeout)
            raw = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
            payload = json.loads(raw) if raw.startswith("{") else {}
        except Exception as exc:  # noqa: BLE001
            payload = {}
            err = f"{type(exc).__name__}: {exc}"[:240]
        else:
            if proc.returncode:
                detail = (proc.stderr or "").strip()[-180:]
                err = (f"runner_exit_{proc.returncode}" + (f": {detail}" if detail else ""))[:240]
                payload = {}
            else:
                err = ""
    items = normalize_links(payload, args.limit)
    result = {
        "schema": SCHEMA, "retrieved_at": now(), "query": args.query,
        "target_url": url, "final_url": payload.get("url"),
        "page_title": payload.get("title"), "status": "failed" if err else ("ok" if items else "empty"),
        "stop_reason": None if items and not err else ("RUNNER_FAILED" if err else ("PLATFORM_BLOCKED" if not payload else "EMPTY")),
        "items": items, "items_returned": len(items), "complete": False,
        "authentication": "none: CloakBrowser stealth Chromium anonymous page",
        "cookies_read": False, "error": err or None,
        "runner_stdout_sha256": hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest(),
        "limitations": [
            "Rendered public search cards; price hints may be coupons/promotions and need detail-page verification.",
            "Browsing is bounded to one page and no login state is used.",
        ],
    }
    (out / "smzdm-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "items_returned": len(items)}))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
