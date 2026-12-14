"""Read a B站 dynamic comment tree through anonymous public web endpoints.

The dynamic detail API resolves an opus/dynamic id to its real comment oid.
Root comments come from /x/v2/reply/main in two anonymous sorts; every root
whose rcount hint is positive is then expanded through /x/v2/reply/reply,
which returns real child nodes with explicit parent ids, including deeper
reply-to-reply chains. No login, cookie, token or browser profile is read.
Every raw response is saved with SHA-256; platform totals are hints only and
every result stays complete=false.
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
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, ProxyHandler, build_opener

SCHEMA = "research-bilibili-dynamic-reply-tree-v1"
DETAIL = "https://api.bilibili.com/x/polymer/web-dynamic/v1/detail"
REPLY = "https://api.bilibili.com/x/v2/reply/main"
CHILDREN = "https://api.bilibili.com/x/v2/reply/reply"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"}
PROXY_RE = re.compile(r"^https?://[^\s:/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def dynamic_id(value: str) -> str:
    match = re.search(r"(?:opus/|dynamic/)(\d+)", value)
    return match.group(1) if match else (value.strip() if value.strip().isdigit() else "")


def fetch(url: str, timeout: int, proxy: str | None = None) -> tuple[dict[str, Any], bytes]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    raw = build_opener(*handlers).open(Request(url, headers=HEADERS), timeout=timeout).read()
    return json.loads(raw.decode("utf-8", "replace")), raw


def root_url(ctype: int, oid: str, mode: int, cursor: int, page_size: int) -> str:
    """Build one anonymous root-comment page URL with an explicit page size."""
    return REPLY + "?" + urlencode({"type": ctype, "oid": oid, "mode": mode,
                                    "next": cursor, "ps": page_size})


def node(row: dict[str, Any], source: str) -> dict[str, Any]:
    parent = row.get("parent")
    root = row.get("root")
    return {
        "id": str(row.get("rpid") or row.get("id") or ""),
        "parent_id": str(parent) if parent else (str(root) if root else None),
        "root_id": str(root) if root else None,
        "author": (row.get("member") or {}).get("uname"),
        "text": (row.get("content") or {}).get("message"),
        "like_count": row.get("like"),
        "reply_count_hint": row.get("rcount"),
        "source": source,
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    marker = out / "bilibili-dynamic-reply-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    ident = dynamic_id(args.dynamic_id)
    if not ident:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "invalid_dynamic_id"}))
        return 2
    detail_url = DETAIL + "?" + urlencode({"timezone_offset": -480, "id": ident})
    detail, raw_detail = fetch(detail_url, args.timeout, getattr(args, "proxy", None))
    (out / "detail.json").write_bytes(raw_detail)
    item = ((detail.get("data") or {}).get("item") or {})
    oid = str(item.get("comment_id_str") or (item.get("basic") or {}).get("comment_id_str") or "")
    ctype = item.get("comment_type") or (item.get("basic") or {}).get("comment_type") or 1
    if not oid:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "comment_oid_not_resolved", "detail_code": detail.get("code")}))
        return 2

    receipts: list[dict[str, Any]] = []
    nodes: dict[str, dict[str, Any]] = {}
    hint: int | None = None
    root_rows: list[dict[str, Any]] = []

    page_sizes = getattr(args, "page_sizes", None) or [getattr(args, "page_size", 20)]
    for page_size in page_sizes:
        for mode in args.root_modes:
            cursor = 0
            empty_streak = 0
            for page in range(args.max_root_pages):
                url = root_url(ctype, oid, mode, cursor, page_size)
                try:
                    data, raw = fetch(url, args.timeout, getattr(args, "proxy", None))
                except Exception as exc:
                    receipts.append({"kind": "root", "mode": mode, "page": page,
                                     "status": "failed", "error": type(exc).__name__})
                    break
                filename = f"roots-s{page_size}-m{mode}-p{page}.json"
                (out / filename).write_bytes(raw)
                payload = data.get("data") or {}
                batch = payload.get("replies") or []
                cursor_data = payload.get("cursor") or {}
                if isinstance(cursor_data.get("all_count"), int):
                    hint = cursor_data["all_count"]
                for row in batch:
                    if not isinstance(row, dict):
                        continue
                    root_rows.append(row)
                    n = node(row, "root")
                    if n["id"]:
                        nodes.setdefault(n["id"], n)
                receipts.append({"kind": "root", "page_size": page_size, "mode": mode,
                             "page": page, "status": "ok",
                                 "rows": len(batch), "http_sha256": hashlib.sha256(raw).hexdigest(),
                                 "raw_file": filename, "is_end": cursor_data.get("is_end"),
                                 "next": cursor_data.get("next")})
                nxt = cursor_data.get("next")
                if cursor_data.get("is_end") or not isinstance(nxt, int) or nxt == cursor:
                    break
                if not batch:
                    empty_streak += 1
                    if empty_streak > args.max_empty_pages:
                        break
                else:
                    empty_streak = 0
                cursor = nxt

    expanded = 0
    child_count = 0
    candidates = sorted({str(r.get("rpid")): r for r in root_rows
                         if (r.get("rcount") or 0) > 0}.values(),
                        key=lambda r: -(r.get("rcount") or 0))[:args.max_child_roots]
    for root in candidates:
        root_id = str(root.get("rpid"))
        for page in range(args.child_pages):
            url = CHILDREN + "?" + urlencode({"type": ctype, "oid": oid,
                                              "root": root_id, "ps": 20, "pn": page + 1})
            try:
                data, raw = fetch(url, args.timeout, getattr(args, "proxy", None))
            except Exception as exc:
                receipts.append({"kind": "child", "root_id": root_id, "page": page,
                                 "status": "failed", "error": type(exc).__name__})
                break
            filename = f"children-{root_id}-p{page}.json"
            (out / filename).write_bytes(raw)
            payload = data.get("data") or {}
            batch = payload.get("replies") or []
            added = 0
            for row in batch:
                if not isinstance(row, dict):
                    continue
                n = node(row, "child")
                if n["id"] and n["id"] not in nodes:
                    nodes[n["id"]] = n
                    added += 1
                    child_count += 1
            receipts.append({"kind": "child", "root_id": root_id, "page": page,
                             "status": "ok", "rows": len(batch), "added": added,
                             "http_sha256": hashlib.sha256(raw).hexdigest(),
                             "raw_file": filename})
            expanded += 1
            if len(batch) < 20 or added == 0:
                break

    edge_count = sum(1 for n in nodes.values() if n.get("parent_id"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if nodes else "failed",
        "dynamic_id": ident, "resolved_oid": oid, "comment_type": ctype,
        "detail_url": detail_url, "detail_sha256": hashlib.sha256(raw_detail).hexdigest(),
        "comment_count_hint": hint, "root_candidates_with_replies": len(candidates),
        "expanded_root_requests": expanded, "unique_nodes": len(nodes),
        "child_nodes_added": child_count, "parent_edges": edge_count,
        "root_modes": args.root_modes, "page_sizes": page_sizes,
        "proxy_used": bool(getattr(args, "proxy", None)),
        "receipts": receipts,
        "comments": sorted(nodes.values(), key=lambda n: n["id"]),
        "complete": False, "authentication": "none", "cookies_read": False,
        "limitations": [
            "Platform totals are hints; hidden, deleted and rate-limited nodes are not proven.",
            "Only roots with a positive rcount hint are expanded, within the configured budget.",
            "No login, cookie, token or browser profile is read; verification pages are not bypassed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "resolved_oid",
                                            "comment_count_hint", "unique_nodes",
                                            "child_nodes_added", "parent_edges", "complete")},
                     ensure_ascii=True))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dynamic-id", required=True, help="B站 dynamic id or opus URL")
    p.add_argument("--root-modes", default="2,3")
    p.add_argument("--max-root-pages", type=int, default=20)
    p.add_argument("--max-child-roots", type=int, default=200)
    p.add_argument("--child-pages", type=int, default=5)
    p.add_argument("--page-sizes", default="20",
                   help="comma-separated root page sizes to union (each 1-49)")
    p.add_argument("--max-empty-pages", type=int, default=3,
                   help="continue past bounded empty root pages while is_end is false")
    p.add_argument("--proxy", default=None,
                   help="optional explicit anonymous HTTP proxy host:port (no credentials)")
    p.add_argument("--deep", action="store_true",
                   help="widen the anonymous window: 90 root pages, page size 30, 300 child roots")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--timeout", type=int, default=25)
    args = p.parse_args(argv)
    if args.proxy and not PROXY_RE.match(args.proxy):
        p.error("--proxy must be http://host:port or https://host:port without credentials")
    if args.deep:
        if args.max_root_pages == 20:
            args.max_root_pages = 90
        if args.page_sizes == [20] or args.page_sizes == "20":
            args.page_sizes = "30"
        if args.max_child_roots == 200:
            args.max_child_roots = 300
    args.root_modes = [int(x) for x in args.root_modes.split(",") if x.strip()]
    args.page_sizes = [int(x) for x in args.page_sizes.split(",") if x.strip()]
    if not args.page_sizes or any(not 1 <= size <= 49 for size in args.page_sizes):
        p.error("page-sizes must be a comma-separated list of values 1-49")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
