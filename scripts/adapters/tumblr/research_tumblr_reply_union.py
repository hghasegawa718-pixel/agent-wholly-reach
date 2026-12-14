"""Union anonymous Tumblr notes and first-party reply-thread receipts.

The notes API provides a broad flat public reply sample; the in-page reply
thread API provides real parent_id edges but a smaller sample. This adapter
joins them conservatively by author + exact text + whole-second timestamp,
enriches overlapping replies with thread ids and parent edges, and keeps both
original receipts byte-bound with SHA-256. No cookie, token, login state or
browser profile is read, and no sample is marked complete.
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


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def note_key(author: Any, text: Any, timestamp: Any) -> tuple[str, str, int] | None:
    if not isinstance(author, str) or not isinstance(text, str):
        return None
    try:
        stamp = int(float(timestamp))
    except (TypeError, ValueError):
        return None
    body = text.strip()
    if not author or not body:
        return None
    return (author.casefold(), body, stamp)


def run(args: argparse.Namespace) -> int:
    notes_path = Path(args.notes_receipt).resolve()
    thread_path = Path(args.thread_receipt).resolve()
    out = Path(args.output_dir).resolve()
    marker = out / "tumblr-reply-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": "research-tumblr-reply-union-v1",
                          "status": "failed", "error": "output_directory_already_consumed"},
                         ensure_ascii=True))
        return 2
    notes_doc = json.loads(notes_path.read_text(encoding="utf-8"))
    thread_doc = json.loads(thread_path.read_text(encoding="utf-8"))
    note_rows = [row for row in notes_doc.get("notes", []) if isinstance(row, dict)
                 and row.get("type") == "reply"]
    thread_rows = [row for row in thread_doc.get("flat", []) if isinstance(row, dict)]
    nodes: dict[tuple[str, str, int], dict[str, Any]] = {}
    sources: list[dict[str, Any]] = []
    for path, label in ((notes_path, "notes"), (thread_path, "thread")):
        raw = path.read_bytes()
        doc = notes_doc if label == "notes" else thread_doc
        sources.append({"role": label, "path": str(path), "bytes": len(raw),
                        "sha256": sha256(raw),
                        "rows": len(note_rows) if label == "notes" else len(thread_rows),
                        "reply_count_hint": doc.get("reply_count_hint")
                        or (doc.get("count_hints") or {}).get("totalReplies")})
    overlap = 0
    for row in note_rows:
        key = note_key(row.get("blog_name"), row.get("reply_text"), row.get("timestamp"))
        if key is None:
            continue
        nodes[key] = {
            "author": row.get("blog_name"),
            "text": row.get("reply_text", "").strip(),
            "timestamp": key[2],
            "id": None, "parent_id": None, "depth": None,
            "reply_url": None, "reply_count": None,
            "sources": ["notes"],
        }
    for row in thread_rows:
        key = note_key(row.get("author"), row.get("text"), row.get("timestamp"))
        if key is None:
            continue
        existing = nodes.get(key)
        if existing is None:
            nodes[key] = {
                "author": row.get("author"), "text": key[1], "timestamp": key[2],
                "id": row.get("id") or row.get("reply_id"),
                "parent_id": row.get("parent_id"),
                "depth": row.get("depth"),
                "reply_url": row.get("reply_url"),
                "reply_count": row.get("reply_count"),
                "sources": ["thread"],
            }
            continue
        overlap += 1
        existing["id"] = row.get("id") or row.get("reply_id")
        existing["parent_id"] = row.get("parent_id")
        existing["depth"] = row.get("depth")
        existing["reply_url"] = row.get("reply_url")
        existing["reply_count"] = row.get("reply_count")
        existing["sources"].append("thread")
    values = list(nodes.values())
    ids = {str(node["id"]) for node in values if node.get("id")}
    resolved_edges = sum(1 for node in values
                         if node.get("parent_id") and str(node["parent_id"]) in ids)
    result = {
        "schema": "research-tumblr-reply-union-v1",
        "retrieved_at": utc_now(), "status": "ok",
        "sources": sources,
        "notes_replies": len(note_rows), "thread_replies": len(thread_rows),
        "overlap": overlap,
        "thread_only": sum(1 for node in values if node["sources"] == ["thread"]),
        "notes_only": sum(1 for node in values if node["sources"] == ["notes"]),
        "union_replies": len(values),
        "parent_edges_total": sum(1 for node in values if node.get("parent_id")),
        "parent_edges_resolved": resolved_edges,
        "reply_count_hint": sources[0]["reply_count_hint"] or sources[1]["reply_count_hint"],
        "replies": values,
        "join": "author.casefold + exact stripped text + whole-second timestamp",
        "complete": False, "cookies_read": False, "automatic_retries": 0,
        "tool": {"name": "tumblr_reply_union", "read_only": True},
        "limitations": [
            "The join is exact; replies edited between captures may fail to match.",
            "Notes provide a broader flat sample; thread API provides parent ids for a smaller sample.",
            "Service counts are hints; this union is not a complete nested conversation tree.",
        ],
    }
    out.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "notes_replies", "thread_replies", "overlap",
        "thread_only", "union_replies", "parent_edges_total",
        "parent_edges_resolved", "complete")}, ensure_ascii=True))
    return 0 if values else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notes-receipt", required=True)
    parser.add_argument("--thread-receipt", required=True)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
