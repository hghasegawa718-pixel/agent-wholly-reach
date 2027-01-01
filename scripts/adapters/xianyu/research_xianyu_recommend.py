"""Discover Xianyu items through the anonymous recommendation feed on a known item page.

Search pages and the search MTOP API require login on this route.  A public item
page still renders a bounded "为你推荐" grid without login.  This adapter opens
that page in a fresh browser context, collects item links and card hints, and
saves the raw browser return.  It never reads cookies, tokens, login state or a
browser profile, and it does not claim a complete search result set.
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
from _browser_runtime import MissingRuntime, node_browser_env

import argparse, datetime, hashlib, json, pathlib, subprocess, sys
SCHEMA = "research-xianyu-recommend-v1"
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--item-id", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=40)
    ap.add_argument("--scrolls", type=int, default=3)
    ap.add_argument("--headless", action="store_true")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.output_dir).resolve()
    marker = out / "xianyu-recommend-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    mjs = pathlib.Path(__file__).with_name("research_xianyu_recommend.mjs")
    cfg = {"item_id": a.item_id, "timeout": a.timeout * 1000, "scrolls": a.scrolls, "headless": a.headless}
    cfg_path = out / "browser-config.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        node, env = node_browser_env()
    except MissingRuntime as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2
    proc = subprocess.run([node, str(mjs), str(cfg_path)], env=env, capture_output=True, text=True,
                          encoding="utf-8", timeout=a.timeout + 90)
    raw = proc.stdout.strip()
    (out / "browser-raw.json").write_text(raw + "\n", encoding="utf-8")
    payload = {}
    if raw:
        try: payload = json.loads(raw)
        except ValueError: pass
    cards = payload.get("cards") or []
    result = {"schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if cards else "failed", "seed_item_id": a.item_id,
        "error": payload.get("error") or ("browser_runner_failed" if proc.returncode else None),
        "browser_url": payload.get("url"), "page_title": payload.get("title"),
        "cards": cards, "card_count": len(cards), "complete": False,
        "authentication": "anonymous_fresh_browser_context",
        "cookies_read": False, "credential_values_persisted": False, "profile_persisted": False,
        "limitations": ["Recommendation feed is a bounded anonymous window, not full search",
                        "Card title/price/want/seller are UI hints; use research_xianyu_item_mtop.py for detail",
                        "Search page and search API still return login/security challenges"]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "card_count": len(cards), "error": result["error"]}))
    return 0 if cards else 2
if __name__ == "__main__":
    raise SystemExit(main())
