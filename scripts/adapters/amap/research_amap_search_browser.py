"""Capture the anonymous Amap search response through the site's own browser.

Amap's public search page issues its own /service/poiInfo request. This adapter
uses a fresh non-persistent browser, saves that response body and a redacted
URL. It does not read cookies, tokens or profiles and does not solve challenges.
The observed anti-automation response is recorded as a typed boundary.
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

SCHEMA = "research-amap-search-browser-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SECRET = re.compile(r"(x5secdata|token|kww|__NS_hxfalcon)=[^&]*")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(url: str) -> str:
    return SECRET.sub(lambda m: m.group(1) + "=<redacted>", url or "")


def capture(query: str, city: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    from urllib.parse import quote
    url = f"https://www.amap.com/search?query={quote(query)}&city={city}"
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["/service/poiInfo"],
                           "maxEntries": 20, "maxBodyBytes": 2_000_000},
        "actions": [{"type": "wait", "ms": 9000}],
        "extract": {"text": True, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "amap-search-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(args.query, args.city, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    classification = "no_poi_response"
    for index, net in enumerate(browser.get("network") or []):
        body = net.get("body") or ""
        if not body:
            continue
        path = out / f"poi-info-{index + 1}.txt"
        path.write_text(body, encoding="utf-8")
        if "FAIL_SYS_USER_VALIDATE" in body or "RGV587_ERROR" in body:
            classification = "anti_automation_challenge"
        elif "\"ret\":[\"SUCCESS\"" in body or "\"poi_list\"" in body:
            classification = "public_poi_response"
        receipts.append({"url": sanitize(net.get("url", "")),
                         "http_status": net.get("status"), "bytes": len(body),
                         "raw_file": path.name,
                         "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "query": args.query, "city": args.city,
        "status": "ok" if receipts else "failed", "classification": classification,
        "receipts": receipts, "final_url": sanitize(browser.get("url", "")),
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "A single fresh anonymous browser page is used; only its own site-signed request is captured.",
            "Token-like query values are redacted; no cookie or browser profile is read.",
            "An anti-automation response is a boundary, not a reason to bypass the challenge.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "classification", "receipts")}, ensure_ascii=True))
    return 0 if receipts else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default="火锅")
    parser.add_argument("--city", default="110000")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 180:
        parser.error("timeout_30_180_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
