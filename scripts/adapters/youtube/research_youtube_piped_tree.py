"""Read YouTube comment parent/child pages from public Piped API instances.

Piped exposes anonymous GET /comments/{video_id} (20 roots/page) and
GET /nextpage/comments/{video_id}?nextpage=<token> (reply pages or further
root pages). Continuation values stay in memory and are replaced by SHA-256
and length before any file is written. No login, cookie, token, header or
browser profile is read; no captcha is bypassed. Samples are bounded and
always recorded as complete=false.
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
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

SCHEMA = "research-youtube-piped-tree-v1"
DEFAULT_INSTANCE = "api.piped.private.coffee"
TOKEN_KEYS = frozenset({"nextpage", "repliesPage", "continuation"})
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if key in TOKEN_KEYS and isinstance(item, str):
                out[key] = {"sha256": digest(item), "length": len(item), "redacted": True}
            elif key in TOKEN_KEYS and item is not None:
                out[key] = {"redacted": True, "type": type(item).__name__}
            else:
                out[key] = redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(redact(data), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def node(row: dict[str, Any], parent_id: str | None) -> dict[str, Any]:
    return {
        "id": str(row.get("commentId") or ""),
        "parent_id": parent_id,
        "author": row.get("author"),
        "text": row.get("commentText") or "",
        "like_count": row.get("likeCount"),
        "published": row.get("commentedTime"),
        "reply_count_hint": row.get("replyCount"),
    }


def fetch(video_id: str, instance: str, token: str | None, reply: bool,
          proxy: str | None, timeout: int) -> dict[str, Any]:
    if reply:
        route = f"/nextpage/comments/{video_id}"
    else:
        route = f"/comments/{video_id}"
    if token:
        route += "?nextpage=" + quote(token, safe="")
    url = "https://" + instance + route
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = requests.get(url, headers={"User-Agent": UA, "Accept": "application/json"},
                                proxies=proxies, timeout=timeout)
    except Exception as exc:
        return {"ok": False, "route": route, "status": None,
                "error": "transport_" + type(exc).__name__, "raw": b"", "data": {}}
    raw = response.content
    entry: dict[str, Any] = {"ok": response.status_code == 200, "route": route,
                            "status": response.status_code, "raw": raw, "data": {},
                            "raw_sha256": hashlib.sha256(raw).hexdigest(),
                            "content_type": response.headers.get("Content-Type")}
    if response.status_code == 429:
        entry["error"] = "rate_limited"
        return entry
    if response.status_code != 200:
        entry["error"] = "http_error"
        return entry
    try:
        data = response.json()
    except ValueError:
        entry["error"] = "invalid_json"
        return entry
    if not isinstance(data, dict) or not isinstance(data.get("comments"), list):
        entry["error"] = "unexpected_json"
        return entry
    entry["data"] = data
    return entry


def page_record(index: int, got: dict[str, Any], token: str | None) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "page": index,
        "route_kind": "reply" if got["route"].startswith("/nextpage/") else "root",
        "status": got["status"],
        "raw_sha256": got.get("raw_sha256"),
        "content_type": got.get("content_type"),
        "rows": len(got["data"].get("comments") or []),
    }
    if "error" in got:
        rec["error"] = got["error"]
    if token:
        rec["request_nextpage_sha256"] = digest(token)
        rec["request_nextpage_length"] = len(token)
    next_token = got["data"].get("nextpage")
    if isinstance(next_token, str) and next_token:
        rec["response_nextpage_sha256"] = digest(next_token)
        rec["response_nextpage_length"] = len(next_token)
    return rec


def save_page(out: Path, prefix: str, index: int, got: dict[str, Any]) -> None:
    write_json(out / f"{prefix}-{index:03d}.json", got["data"])


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    root_rows: list[dict[str, Any]] = []
    root_pages: list[dict[str, Any]] = []
    reply_pages: list[dict[str, Any]] = []
    seen_root_tokens: set[str] = set()
    seen_reply_tokens: set[str] = set()
    root_token: str | None = None
    root_stop = "budget_reached"
    root_hint = None
    nodes: list[dict[str, Any]] = []

    for index in range(args.root_pages + 1):
        got = fetch(args.video_id, args.instance, root_token, False, args.proxy, args.timeout)
        rec = page_record(index, got, root_token)
        root_pages.append(rec)
        if not got["ok"]:
            root_stop = got.get("error", "http_error")
            break
        save_page(out, "roots", index, got)
        if index == 0:
            root_hint = got["data"].get("commentCount")
        rows = got["data"].get("comments") or []
        root_rows.extend(row for row in rows if isinstance(row, dict))
        next_token = got["data"].get("nextpage")
        if not isinstance(next_token, str) or not next_token or not rows:
            root_stop = "empty_batch"
            break
        if next_token in seen_root_tokens:
            root_stop = "repeated_nextpage"
            break
        seen_root_tokens.add(next_token)
        root_token = next_token
        if args.pace:
            time.sleep(args.pace)

    seen_root_ids: set[str] = set()
    unique_roots: list[dict[str, Any]] = []
    for row in root_rows:
        cid = str(row.get("commentId") or "")
        if not cid or cid in seen_root_ids:
            continue
        seen_root_ids.add(cid)
        unique_roots.append(row)
        nodes.append(node(row, None))
        if len(unique_roots) >= args.max_roots:
            break

    reply_count = 0
    reply_stop = "budget_reached"
    for parent_index, parent in enumerate(unique_roots):
        if reply_count >= args.max_reply_pages:
            reply_stop = "budget_reached"
            break
        parent_id = str(parent.get("commentId") or "")
        token = parent.get("repliesPage")
        if not parent.get("replyCount") or not isinstance(token, str) or not token:
            continue
        for depth in range(args.max_reply_pages_per_root):
            if reply_count >= args.max_reply_pages or not isinstance(token, str) or not token:
                break
            if token in seen_reply_tokens:
                reply_stop = "repeated_nextpage"
                break
            seen_reply_tokens.add(token)
            got = fetch(args.video_id, args.instance, token, True, args.proxy, args.timeout)
            reply_count += 1
            rec = page_record(reply_count, got, token)
            rec["parent_id"] = parent_id
            reply_pages.append(rec)
            if not got["ok"]:
                reply_stop = got.get("error", "http_error")
                break
            save_page(out, f"replies-{parent_index:03d}", depth, got)
            for row in got["data"].get("comments") or []:
                if isinstance(row, dict):
                    nodes.append(node(row, parent_id))
            next_token = got["data"].get("nextpage")
            if not isinstance(next_token, str) or not next_token:
                break
            token = next_token
            if args.pace:
                time.sleep(args.pace)

    unique_ids = {n["id"] for n in nodes if n["id"]}
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if nodes else "failed",
        "video_id": args.video_id, "instance": args.instance, "proxy": args.proxy,
        "root_page_budget": args.root_pages, "root_pages_fetched": len(root_pages),
        "root_stop_reason": root_stop, "root_pages": root_pages,
        "comment_count_hint": root_hint,
        "root_rows_read": len(root_rows), "unique_roots": len(unique_roots),
        "roots_with_reply_hint": sum(1 for r in unique_roots if r.get("replyCount")),
        "reply_pages_fetched": reply_count, "reply_stop_reason": reply_stop,
        "reply_pages": reply_pages,
        "nodes": nodes, "unique_ids": len(unique_ids),
        "parent_child_edges": sum(1 for n in nodes if n["parent_id"]),
        "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "no_captcha_bypass": True,
        "automatic_retries": 0, "complete": False,
        "limitations": [
            "Piped public instances expose bounded anonymous windows; this is not a complete comment tree.",
            "Parent/child edges are established by fetching a named parent's repliesPage, not by a parent field in reply rows.",
            "Platform comment counts are hints, not proof of equal coverage.",
            "nextpage and repliesPage values stay in memory and are replaced with SHA-256 and length before disk writes.",
        ],
    }
    path = out / "youtube-piped-tree-result.json"
    write_json(path, result)
    print(json.dumps({"result": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "roots": len(unique_roots), "reply_pages": reply_count,
                      "nodes": len(nodes), "unique_ids": len(unique_ids),
                      "complete": False}, ensure_ascii=False))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video-id", required=True)
    p.add_argument("--instance", default=DEFAULT_INSTANCE)
    p.add_argument("--root-pages", type=int, default=5)
    p.add_argument("--max-roots", type=int, default=200)
    p.add_argument("--max-reply-pages", type=int, default=30)
    p.add_argument("--max-reply-pages-per-root", type=int, default=2)
    p.add_argument("--pace", type=float, default=0.0)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default=None)
    p.add_argument("--timeout", type=int, default=25)
    args = p.parse_args(argv)
    if not 0 <= args.root_pages <= 100 or not 1 <= args.max_roots <= 5000:
        p.error("root_pages 0-100 and max_roots 1-5000 required")
    if not 0 <= args.max_reply_pages <= 1000 or not 1 <= args.max_reply_pages_per_root <= 10:
        p.error("invalid reply page budget")
    if args.pace < 0:
        p.error("pace must be non-negative")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
