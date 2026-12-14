"""Read public B站 user dynamics through the site's own anonymous browser.

A fresh non-persistent browser opens a public space/dynamic page. The page signs
its own feed requests in memory; this adapter retains only the public response
body and a sanitized URL. No user cookie, token, login state or browser profile
is read. Results are bounded samples and remain complete=false.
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

SCHEMA = "research-bilibili-dynamic-browser-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SECRET_QUERY = re.compile(r"(w_rid|wts|dm_img_list|dm_img_str|dm_cover_img_str|dm_img_inter)=[^&]*")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize_url(url: str) -> str:
    return SECRET_QUERY.sub(r"\1=<redacted>", url or "")


def run_browser(mid: str, steps: int, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": f"https://space.bilibili.com/{mid}/dynamic",
        "persist": False, "headless": True, "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["/x/polymer/web-dynamic/v1/feed/space"],
                           "maxEntries": 50, "maxBodyBytes": 4_000_000},
        "actions": [
            {"type": "wait", "ms": 8000},
            {"type": "scroll", "y": 2000}, {"type": "wait", "ms": 2500},
            {"type": "scroll", "y": 4000}, {"type": "wait", "ms": 2500},
        ],
    }
    for _ in range(max(0, steps - 2)):
        task["actions"].extend([{"type": "scroll", "y": 6000}, {"type": "wait", "ms": 1800}])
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
    return {"error": "bridge_unparseable", "stderr": process.stderr[-2000:]}


def normalize(payload: dict[str, Any]) -> list[dict[str, Any]]:
    data = payload.get("data") if isinstance(payload, dict) else None
    rows: list[dict[str, Any]] = []
    for item in (data or {}).get("items") or []:
        if not isinstance(item, dict):
            continue
        basic = item.get("basic") if isinstance(item.get("basic"), dict) else {}
        modules = item.get("modules") if isinstance(item.get("modules"), dict) else {}
        author = modules.get("module_author") if isinstance(modules.get("module_author"), dict) else {}
        dynamic = modules.get("module_dynamic") if isinstance(modules.get("module_dynamic"), dict) else {}
        desc = dynamic.get("desc") if isinstance(dynamic.get("module_dynamic") or dynamic.get("desc"), dict) else {}
        if not isinstance(desc, dict):
            desc = {}
        rows.append({
            "id": item.get("id_str"),
            "type": item.get("type"),
            "comment_id": basic.get("comment_id_str"),
            "author": author.get("name"),
            "timestamp": author.get("pub_ts"),
            "text": desc.get("text"),
            "jump_url": item.get("jump_url"),
        })
    return rows


def run(args: argparse.Namespace) -> int:
    if not re.fullmatch(r"\d{1,20}", args.mid.strip()):
        raise ValueError("numeric_host_mid_required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dynamic-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = run_browser(args.mid.strip(), args.steps, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    offsets: list[str] = []
    for index, net in enumerate(browser.get("network") or []):
        if net.get("status") != 200 or not net.get("body"):
            continue
        try:
            payload = json.loads(net["body"])
        except ValueError:
            continue
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or "items" not in data:
            continue
        raw_path = out / f"dynamic-response-{index + 1}.json"
        raw_path.write_text(net["body"], encoding="utf-8")
        fresh = 0
        for row in normalize(payload):
            key = str(row.get("id") or "")
            if key and key not in seen:
                seen.add(key); rows.append(row); fresh += 1
        if data.get("offset"):
            offsets.append(str(data["offset"]))
        receipts.append({"page": index + 1, "http_status": net.get("status"),
                         "url": sanitize_url(net.get("url", "")),
                         "raw_file": raw_path.name, "raw_bytes": len(net["body"]),
                         "raw_sha256": hashlib.sha256(net["body"].encode()).hexdigest(),
                         "rows": len(data.get("items") or []), "new": fresh,
                         "has_more": bool(data.get("has_more")),
                         "offset_advanced": bool(data.get("offset"))})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if rows else "failed",
        "host_mid": args.mid, "pages": receipts, "items": rows,
        "items_returned": len(rows), "offsets_seen": len(offsets),
        "complete": False, "authentication": "anonymous_browser",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "The page signs its own requests with in-memory site keys; signatures and device parameters are redacted from saved URLs.",
            "Dynamic items are a bounded public window; pagination stops after the configured scroll steps.",
            "No user login, cookie, token value or browser profile is read or persisted.",
        ],
    }
    if browser.get("error"):
        result["error"] = browser["error"]
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "host_mid", "items_returned", "pages")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mid", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 2 <= args.steps <= 30 or not 30 <= args.timeout <= 300:
        parser.error("steps_2_30_timeout_30_300_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
