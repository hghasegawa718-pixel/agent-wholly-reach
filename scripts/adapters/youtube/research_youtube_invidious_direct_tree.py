"""Read YouTube comment parent/child structure directly from a public Invidious instance.

Unlike the Jina-wrapped tree reader, this adapter calls the instance's own
/api/v1/comments endpoint over plain HTTP, follows the root continuation and
each parent's replies continuation, and keeps explicit parent_id edges.
No login, cookie, token or browser profile is read. Requests are paced and a
429/HTML response stops that phase without retry, so the result stays a
bounded anonymous sample with complete=false.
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

SCHEMA = "research-youtube-invidious-direct-tree-v1"
DEFAULT_INSTANCE = "inv.nadeko.net"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch_json(url: str, proxy: str | None, timeout: int) -> tuple[dict[str, Any], dict[str, Any]]:
    import requests

    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        response = requests.get(
            url,
            headers={"User-Agent": UA, "Accept": "application/json, text/plain, */*"},
            proxies=proxies,
            timeout=timeout,
        )
    except Exception as exc:
        return {}, {"url": url, "status": None, "bytes": 0, "sha256": digest(b""),
                    "error": "transport_" + type(exc).__name__}
    raw = response.content
    meta = {"url": url, "status": response.status_code, "bytes": len(raw), "sha256": digest(raw)}
    if response.status_code != 200:
        meta["error"] = "http_" + str(response.status_code)
        return {}, meta
    try:
        data = response.json()
    except ValueError:
        meta["error"] = "not_json"
        return {}, meta
    if not isinstance(data, dict) or not isinstance(data.get("comments"), list):
        meta["error"] = "unexpected_shape"
        return {}, meta
    meta["rows"] = len(data["comments"])
    meta["continuation"] = bool(data.get("continuation"))
    return data, meta


def node(row: dict[str, Any], parent_id: str | None) -> dict[str, Any] | None:
    identifier = str(row.get("commentId") or "").strip()
    text = row.get("content")
    if not identifier or not isinstance(text, str) or not text.strip():
        return None
    replies = row.get("replies") if isinstance(row.get("replies"), dict) else {}
    return {
        "id": identifier,
        "text": text.strip(),
        "author": row.get("author"),
        "published": row.get("published"),
        "published_text": row.get("publishedText"),
        "like_count": row.get("likeCount"),
        "parent_id": parent_id,
        "reply_count_hint": replies.get("replyCount"),
        "has_reply_continuation": bool(replies.get("continuation")),
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "youtube-direct-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    raw_dir = out / "raw"
    raw_dir.mkdir(exist_ok=True)

    base = f"https://{args.instance}/api/v1/comments/{args.video_id}"
    nodes: dict[str, dict[str, Any]] = {}
    root_pages: list[dict[str, Any]] = []
    reply_pages: list[dict[str, Any]] = []
    reply_continuations: dict[str, str] = {}
    comment_count_hint: int | None = None
    continuation: str | None = None
    root_stop = "budget_reached"

    def scrub(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: scrub(item) for key, item in value.items() if key != "continuation"}
        if isinstance(value, list):
            return [scrub(item) for item in value]
        return value

    def save_page(kind: str, index: int, meta: dict[str, Any], data: dict[str, Any]) -> None:
        path = raw_dir / f"{kind}-{index:03d}.json"
        clean = scrub(data)
        path.write_bytes(json.dumps(clean, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        meta["file"] = path.relative_to(out).as_posix()
        meta["file_sha256"] = digest(path.read_bytes())
        meta["continuation_sha256"] = digest(data["continuation"].encode("utf-8")) if isinstance(data.get("continuation"), str) else None

    for page in range(args.root_pages + 1):
        target = base + ("?continuation=" + quote(continuation, safe="") if continuation else "")
        data, meta = fetch_json(target, args.proxy, args.timeout)
        if not data:
            root_stop = meta.get("error", "empty_page")
            root_pages.append(meta)
            break
        save_page("roots", page, meta, data)
        root_pages.append(meta)
        if comment_count_hint is None and isinstance(data.get("commentCount"), int):
            comment_count_hint = data["commentCount"]
        for row in data["comments"]:
            parsed = node(row, None)
            if parsed:
                nodes.setdefault(parsed["id"], parsed)
                replies = row.get("replies") if isinstance(row.get("replies"), dict) else {}
                if isinstance(replies.get("continuation"), str):
                    reply_continuations[parsed["id"]] = replies["continuation"]
        if len(nodes) >= args.max_roots:
            root_stop = "max_roots_reached"
            break
        continuation = data.get("continuation") if isinstance(data.get("continuation"), str) else None
        if not continuation:
            root_stop = "continuation_exhausted"
            break
        if page < args.root_pages:
            time.sleep(args.pace)

    reply_stop = "budget_reached"
    fetched = 0
    parents = [row for row in nodes.values() if row.get("has_reply_continuation")]
    for parent in parents:
        if fetched >= args.max_reply_pages:
            break
        # The signed continuation lives in memory only; raw pages store digests.
        cont = reply_continuations.get(parent["id"])
        if not cont:
            continue
        target = base + "?continuation=" + quote(cont, safe="")
        data, meta = fetch_json(target, args.proxy, args.timeout)
        meta["parent_id"] = parent["id"]
        if not data:
            reply_stop = meta.get("error", "empty_page")
            reply_pages.append(meta)
            break
        save_page("replies", fetched, meta, data)
        reply_pages.append(meta)
        fetched += 1
        for row in data["comments"]:
            parsed = node(row, parent["id"])
            if parsed:
                nodes.setdefault(parsed["id"], parsed)
        if fetched < args.max_reply_pages:
            time.sleep(args.pace)

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if nodes else "failed",
        "video_id": args.video_id,
        "instance": args.instance,
        "direct_transport": True,
        "root_pages_fetched": len([row for row in root_pages if "file" in row]),
        "root_stop_reason": root_stop,
        "reply_pages_fetched": fetched,
        "reply_stop_reason": reply_stop,
        "unique_ids": len(nodes),
        "parent_child_edges": sum(1 for row in nodes.values() if row.get("parent_id")),
        "comment_count_hint": comment_count_hint,
        "nodes": list(nodes.values()),
        "root_pages": root_pages,
        "reply_pages": reply_pages,
        "proxy_used": bool(args.proxy),
        "authentication": "none",
        "cookies_read": False,
        "credential_values_persisted": False,
        "automatic_retries": 0,
        "complete": False,
        "limitations": [
            "A public Invidious instance exposes a bounded anonymous window; this is not the complete YouTube tree.",
            "Parent edges come from fetching a named parent's replies continuation; reply rows may still nest further.",
            "Continuation strings stay in memory; only digests are persisted. No login, cookie, token or profile is read.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "root_pages_fetched", "unique_ids", "reply_pages_fetched",
        "parent_child_edges", "root_stop_reason", "reply_stop_reason", "complete")}, ensure_ascii=True))
    return 0 if nodes else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--instance", default=DEFAULT_INSTANCE)
    parser.add_argument("--root-pages", type=int, default=5)
    parser.add_argument("--max-roots", type=int, default=500)
    parser.add_argument("--max-reply-pages", type=int, default=100)
    parser.add_argument("--pace", type=float, default=0.4)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=35)
    args = parser.parse_args()
    if not 0 <= args.root_pages <= 50 or not 1 <= args.max_roots <= 5000:
        parser.error("root_pages 0-50 and max_roots 1-5000 required")
    if not 0 <= args.max_reply_pages <= 500 or args.pace < 0:
        parser.error("max_reply_pages 0-500 and non-negative pace required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
