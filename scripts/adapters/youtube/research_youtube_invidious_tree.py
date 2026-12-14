"""Read YouTube comment parent/child structure via public Invidious over Jina Reader.

yt-dlp and Innertube flatten replies out of info.json, losing the parent link.
Public Invidious instances expose GET /api/v1/comments/{id}, where each root
comment carries replies.continuation; requesting that continuation returns the
actual reply page for that parent. The root response also carries its own
continuation for further root pages. Signed continuations are used in memory
and replaced by SHA-256 before disk. No login, cookie, token or browser profile
is read. Every sample stays complete=false.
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
from pathlib import Path
from typing import Any
from urllib.parse import quote

from research_jina_reader import fetch_reader

SCHEMA = "research-youtube-invidious-tree-v1"
DEFAULT_INSTANCE = "inv.nadeko.net"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def extract_json(text: str) -> dict[str, Any]:
    marker = "Markdown Content:\n"
    body = text.split(marker, 1)[1] if marker in text else text
    start = body.find("{")
    if start < 0:
        raise ValueError("no_json_in_reader_body")
    return json.loads(body[start:])


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            if key == "continuation" and isinstance(item, str):
                out[key] = {"sha256": hashlib.sha256(item.encode("utf-8")).hexdigest(),
                            "length": len(item)}
            else:
                out[key] = redact(item)
        return out
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(redact(data), ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def node(row: dict[str, Any], parent_id: str | None) -> dict[str, Any]:
    return {
        "id": str(row.get("commentId") or ""),
        "parent_id": parent_id,
        "author": row.get("author"),
        "text": row.get("content") or row.get("contentHtml") or "",
        "like_count": row.get("likeCount"),
        "published": row.get("publishedText") or row.get("published"),
        "reply_count_hint": (row.get("replies") or {}).get("replyCount")
        if isinstance(row.get("replies"), dict) else None,
    }


def fetch_page(video_id: str, instance: str, continuation: str | None,
               proxy: str | None, timeout: int) -> dict[str, Any]:
    path = f"/api/v1/comments/{video_id}"
    if continuation:
        path += "?continuation=" + quote(continuation, safe="")
    target = "https://" + instance + path
    got = fetch_reader(target, proxy, timeout)
    return {"target": target, "transport": got}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    root_rows: list[dict[str, Any]] = []
    root_pages: list[dict[str, Any]] = []
    seen_continuations: set[str] = set()
    continuation: str | None = None
    root_stop = "budget_reached"
    root_hint = None

    for index in range(args.root_pages + 1):
        page = fetch_page(args.video_id, args.instance, continuation,
                          args.proxy, args.timeout)
        transport = page["transport"]
        entry: dict[str, Any] = {
            "page": index,
            "transport_status": transport["status"],
            "reader": transport.get("reader"),
            "http_status": transport.get("http_status"),
        }
        if index == 0:
            entry["transport_raw_sha256"] = hashlib.sha256(transport["raw"]).hexdigest()
        if continuation:
            entry["continuation_sha256"] = hashlib.sha256(
                continuation.encode("utf-8")).hexdigest()
        if transport["status"] != "ok":
            entry["error"] = transport.get("error")
            root_stop = "rate_limited" if transport.get("http_status") == 429 else "http_error"
            root_pages.append(entry)
            break
        try:
            data = extract_json(transport["text"])
        except ValueError:
            entry["error"] = "invalid_json"
            root_stop = "invalid_json"
            root_pages.append(entry)
            break
        redacted_raw = json.dumps(redact(data), ensure_ascii=False,
                                  indent=2).encode("utf-8")
        (out / f"roots-{index:02d}-reader.txt").write_bytes(redacted_raw)
        write_json(out / f"roots-{index:02d}.json", data)
        if index == 0:
            root_hint = data.get("commentCount")
        rows = data.get("comments") or []
        entry["rows"] = len(rows)
        entry["redacted_raw_sha256"] = hashlib.sha256(redacted_raw).hexdigest()
        root_rows.extend(row for row in rows if isinstance(row, dict))
        root_pages.append(entry)
        next_cont = data.get("continuation")
        if not next_cont or not isinstance(next_cont, str) or not rows:
            root_stop = "empty_batch"
            break
        if next_cont in seen_continuations:
            root_stop = "repeated_continuation"
            break
        seen_continuations.add(next_cont)
        continuation = next_cont
        root_stop = "budget_reached"

    if not root_rows:
        result = {"schema": SCHEMA, "status": "failed", "error": "root_fetch_failed",
                  "root_pages": root_pages, "authentication": "none",
                  "cookies_read": False, "complete": False}
        (out / "youtube-invidious-tree-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True))
        return 2

    unique_roots: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for row in root_rows:
        key = str(row.get("commentId") or "")
        if not key or key in seen_ids:
            continue
        seen_ids.add(key)
        unique_roots.append(row)
        if len(unique_roots) >= args.max_roots:
            break

    nodes: list[dict[str, Any]] = [node(row, None) for row in unique_roots]
    reply_pages: list[dict[str, Any]] = []
    reply_stop = "budget_reached"
    fetched = 0
    for parent in unique_roots:
        if fetched >= args.max_reply_pages:
            break
        replies = parent.get("replies") if isinstance(parent.get("replies"), dict) else None
        cont = replies.get("continuation") if replies else None
        if not cont or not replies.get("replyCount"):
            continue
        pid = str(parent.get("commentId") or "")
        page = fetch_page(args.video_id, args.instance, cont, args.proxy, args.timeout)
        fetched += 1
        rec: dict[str, Any] = {
            "parent_id": pid,
            "continuation_sha256": hashlib.sha256(cont.encode("utf-8")).hexdigest(),
            "continuation_length": len(cont),
            "transport_status": page["transport"]["status"],
            "reader": page["transport"].get("reader"),
            "http_status": page["transport"].get("http_status"),
        }
        if page["transport"]["status"] == "ok":
            try:
                pdata = extract_json(page["transport"]["text"])
            except ValueError:
                pdata = {}
                rec["error"] = "invalid_json"
            write_json(out / f"replies-{fetched:02d}.json", pdata)
            rrows = pdata.get("comments") or []
            rec["reply_rows"] = len(rrows)
            for r in rrows:
                nodes.append(node(r, pid))
        else:
            rec["reply_rows"] = 0
            rec["error"] = page["transport"].get("error")
        reply_pages.append(rec)
        if page["transport"].get("http_status") == 429:
            reply_stop = "rate_limited"
            break

    roots_with_replies = sum(1 for row in unique_roots
                             if isinstance(row.get("replies"), dict)
                             and row["replies"].get("replyCount"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok",
        "video_id": args.video_id, "instance": args.instance,
        "root_page_budget": args.root_pages,
        "root_pages_fetched": len(root_pages),
        "root_stop_reason": root_stop,
        "root_pages": root_pages,
        "comment_count_hint": root_hint,
        "root_rows_read": len(root_rows),
        "unique_roots": len(unique_roots),
        "roots_with_reply_hint": roots_with_replies,
        "reply_pages_fetched": fetched,
        "reply_stop_reason": reply_stop,
        "reply_pages": reply_pages,
        "nodes": nodes,
        "unique_ids": len({n["id"] for n in nodes if n["id"]}),
        "parent_child_edges": sum(1 for n in nodes if n["parent_id"]),
        "authentication": "none", "cookies_read": False, "automatic_retries": 0,
        "complete": False,
        "limitations": [
            "Invidious public instances expose bounded anonymous windows; this is not a complete comment tree.",
            "Parent/child edges are established by fetching a named parent's continuation, not by a parent field in reply rows.",
            "Platform comment counts are hints, not proof of equal coverage.",
            "Continuation strings are used in memory and replaced by SHA-256 before disk; no credential or profile state is read.",
        ],
    }
    (out / "youtube-invidious-tree-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "schema", "status", "root_pages_fetched", "unique_roots",
        "roots_with_reply_hint", "reply_pages_fetched", "unique_ids",
        "parent_child_edges", "complete")}, ensure_ascii=True))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video-id", required=True)
    p.add_argument("--instance", default=DEFAULT_INSTANCE)
    p.add_argument("--root-pages", type=int, default=5)
    p.add_argument("--max-roots", type=int, default=200)
    p.add_argument("--max-reply-pages", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--timeout", type=int, default=30)
    args = p.parse_args(argv)
    if not 0 <= args.root_pages <= 50 or not 1 <= args.max_roots <= 5000:
        p.error("root_pages 0-50 and max_roots 1-5000 required")
    if not 0 <= args.max_reply_pages <= 500:
        p.error("max_reply_pages 0-500 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
