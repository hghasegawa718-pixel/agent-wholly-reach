#!/usr/bin/env python3
"""Drive alperien/xianyu-mcp (no-account Goofish MCP) over stdio.

Modes:
  feed            -> browse_feed (public homepage feed; measured working)
  recommendations -> recommendations (homepage "猜你喜欢" rail; measured working)
  search          -> search_items (keyword search; in this network Goofish
                     answered searchbox with RGV587 rate-limit, replay timed out;
                     adapter reports the exact error, never substitutes feed for search)

Requires Node >=22.18 and a checkout of https://github.com/alperien/xianyu-mcp
(with npm ci completed). Locate via XIANYU_MCP_DIR or default candidate paths.
A Chromium/Edge path can be supplied with XIANYU_BROWSER_PATH.  On Windows set
XIANYU_DISPLAY=:0 so the upstream server skips its Linux Xvfb helper.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCHEMA = "research-xianyu-mcp-v1"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_mcp_dir() -> str:
    cands: list[Path] = []
    if os.environ.get("XIANYU_MCP_DIR"):
        cands.append(Path(os.environ["XIANYU_MCP_DIR"]).expanduser())
    cands += [
        Path.home() / ".agent-reach" / "tools" / "xianyu-mcp",
        Path.cwd() / "_boundary-fix-tools" / "xianyu-mcp",
        Path.home() / "Documents" / "deepseek-harness" / "default-workspace" / "_boundary-fix-tools" / "xianyu-mcp",
    ]
    for c in cands:
        if (c / "src" / "index.ts").is_file() and (c / "node_modules" / "@modelcontextprotocol" / "sdk").exists():
            return str(c)
    return ""


def find_browser() -> str:
    if os.environ.get("XIANYU_BROWSER_PATH"):
        return os.environ["XIANYU_BROWSER_PATH"]
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(p).is_file():
            return p
    return ""


def tool_for_mode(mode: str, query: str = "", item_id: str = "") -> tuple[str, dict[str, Any]]:
    if mode == "feed":
        return "browse_feed", {"page_number": 1, "pages": 1, "limit": 20}
    if mode == "recommendations":
        return "recommendations", {"limit": 20}
    if mode == "item":
        return "item_view", {"item_id": item_id}
    if mode == "related":
        return "related_items", {"item_id": item_id}
    if mode == "suggest":
        return "search_suggest", {"query": query, "limit": 20}
    return "search_items", {"query": query, "limit": 20, "pages": 1, "timeout_s": 55}


def run_mcp(mode: str, query: str, limit: int, timeout_s: int, pages: int = 1, item_id: str = "") -> tuple[dict[str, Any] | None, str | None]:
    mcp_dir = find_mcp_dir()
    node = shutil.which("node")
    if not mcp_dir:
        return None, "XIANYU_MCP_DIR_MISSING (clone alperien/xianyu-mcp and npm ci)"
    if not node:
        return None, "NODE_MISSING"
    tool, args = tool_for_mode(mode, query, item_id)
    args = dict(args)
    if mode in ("feed", "recommendations", "search", "related", "suggest"):
        args["limit"] = max(1, limit)
    if mode in ("item", "related"):
        args["item_id"] = item_id
    if mode == "suggest":
        args["query"] = query
    if mode == "feed":
        args["pages"] = max(1, min(pages, 5))
    elif mode == "search":
        args["query"] = query; args["pages"] = max(1, min(pages, 3)); args["timeout_s"] = max(15, min(timeout_s, 180))
    env = dict(os.environ)
    browser = find_browser()
    if browser:
        env["XIANYU_BROWSER_PATH"] = browser
    if os.name == "nt" and not env.get("XIANYU_DISPLAY"):
        env["XIANYU_DISPLAY"] = ":0"  # skip Linux Xvfb helper; Playwright launches windowed on Windows
    env.setdefault("XIANYU_CALL_TIMEOUT_S", str(max(60, timeout_s + 15)))
    env.setdefault("XIANYU_SEARCH_BUDGET_S", str(max(30, timeout_s)))
    env.setdefault("XIANYU_RECOMMENDATIONS_BUDGET_S", "40")
    proc = subprocess.Popen([node, "src/index.ts"], cwd=mcp_dir, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)

    def send(obj: dict[str, Any]) -> None:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n"); proc.stdin.flush()

    import threading, queue
    q: "queue.Queue[str | None]" = queue.Queue()

    def reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            q.put(line)
        q.put(None)

    threading.Thread(target=reader, daemon=True).start()

    def wait_id(req_id: int, deadline: float) -> dict[str, Any] | None:
        while time.time() < deadline:
            try:
                line = q.get(timeout=max(0.1, deadline - time.time()))
            except Exception:  # noqa: BLE001
                return None
            if line is None:
                return None
            try:
                j = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if j.get("id") == req_id:
                return j
        return None

    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "awr-xianyu-probe", "version": "0.1"}}})
        if wait_id(1, time.time() + 20) is None:
            return None, "MCP_INITIALIZE_TIMEOUT"
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args}})
        res = wait_id(2, time.time() + timeout_s + 25)
        if res is None:
            return None, "MCP_TOOL_TIMEOUT"
        content = ((res.get("result") or {}).get("content") or [{}])[0].get("text", "")
        try:
            return json.loads(content), None
        except Exception as exc:  # noqa: BLE001
            return None, f"MCP_NON_JSON:{type(exc).__name__}:{str(content)[:120]}"
    finally:
        try:
            proc.terminate(); proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            proc.kill()
        try:
            if proc.stderr:
                _ = proc.stderr.read()
        except Exception:  # noqa: BLE001
            pass


def normalize(envelope: dict[str, Any]) -> dict[str, Any]:
    data = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
    raw_items = data.get("items") if isinstance(data.get("items"), list) else []
    if not raw_items and isinstance(data.get("suggestions"), list):
        raw_items = data.get("suggestions") or []
    if not raw_items and isinstance(data.get("item"), dict):
        raw_items = [data.get("item")]
    if not raw_items and (data.get("item_id") or data.get("title")):
        raw_items = [data]
    items: list[dict[str, Any]] = []
    for x in raw_items:
        if not isinstance(x, dict):
            continue
        if ("suggest" in x or ("text" in x and "bucket_num" in x)) and not x.get("title"):
            items.append({"id": None, "title": x.get("suggest") or x.get("text"), "price": None, "city": None,
                          "seller": None, "url": None, "want_count": None, "image_count": None,
                          "source": data.get("source") or "xianyu-mcp"})
            continue
        title = x.get("title") or x.get("display_title") or x.get("description") or ""
        iid = str(x.get("item_id") or x.get("id") or "")
        url = x.get("url") or (f"https://www.goofish.com/item?id={iid}" if iid else None)
        items.append({"id": iid or None, "title": title, "price": x.get("price"), "city": x.get("city"),
                      "seller": x.get("seller"), "url": url, "want_count": x.get("want_count"),
                      "image_count": x.get("image_count"), "source": data.get("source") or "xianyu-mcp",
                      "raw_keys": sorted(x.keys())[:40]})
    return {"items": items, "data_meta": {k: data.get(k) for k in ("source", "rail", "count", "raw_cards", "unique_items") if k in data}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["feed", "recommendations", "search", "item", "related", "suggest"], default="recommendations")
    ap.add_argument("--query", default="")
    ap.add_argument("--item-id", default="")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--pages", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=70)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args(argv)
    if args.mode in ("search", "suggest") and not args.query.strip():
        raise SystemExit("--query required for search/suggest")
    if args.mode in ("item", "related") and not args.item_id.strip():
        raise SystemExit("--item-id required for item/related")
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    envelope, err = run_mcp(args.mode, args.query.strip(), args.limit, args.timeout, args.pages, args.item_id.strip())
    if envelope is None:
        envelope = {"ok": False, "status": "adapter_error", "error_type": "AdapterError", "message": err or "no response", "count": 0, "data": None}
    norm = normalize(envelope)
    ok = bool(envelope.get("ok")) and bool(norm["items"])
    diag = envelope.get("diagnostics") if isinstance(envelope.get("diagnostics"), dict) else {}
    status = "ok" if ok else ("rate_limited" if diag.get("reason") == "rate_limited" or "RGV587" in json.dumps(diag, ensure_ascii=False) else str(envelope.get("status") or "error"))
    result = {
        "schema": SCHEMA, "retrieved_at": _now(), "mode": args.mode, "query": args.query or None,
        "status": status, "items": norm["items"] if ok else [], "items_returned": len(norm["items"]) if ok else 0,
        "envelope": envelope, "normalized_meta": norm["data_meta"], "error": err,
        "upstream": {"name": "alperien/xianyu-mcp", "version": (envelope.get("build") or {}).get("version"),
                     "commit": (envelope.get("build") or {}).get("commit")},
        "authentication": "none: anonymous visitor browser, no Xianyu account/cookies read",
        "complete": False,
        "limitations": [
            "feed = public homepage feed (not keyword search); recommendations = homepage 猜你喜欢 rail.",
            "search may be rejected by Goofish RGV587 rate-limit; the adapter reports rate_limited and does not substitute feed for search.",
            "The upstream server drives a windowed Chromium/Edge; XIANYU_DISPLAY=:0 on Windows skips its Linux Xvfb helper.",
        ],
    }
    (out / "xianyu-mcp-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": args.mode, "status": status, "items_returned": result["items_returned"]}, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
