"""Deterministically union anonymous Nitter search RSS receipts.

Reads already-saved research_nitter_search_rss_v1 results, de-duplicates by
status id, preserves provenance and writes a SHA-256-bound union receipt.
This is offline composition of existing evidence: it performs no network
request, reads no cookie/token/profile and never turns a bounded sample into
a complete-tree claim.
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

SCHEMA = "research-nitter-rss-union-v1"
SOURCE_SCHEMA = "research-nitter-search-rss-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_receipt(path: Path) -> tuple[dict[str, Any], str, str]:
    raw = path.read_bytes()
    result = json.loads(raw.decode("utf-8"))
    if result.get("schema") != SOURCE_SCHEMA:
        raise ValueError(f"unexpected_schema:{path}")
    if not isinstance(result.get("statuses"), list):
        raise ValueError(f"missing_statuses:{path}")
    return result, sha(raw), str(path.resolve())


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "nitter-rss-union.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    receipts = [Path(p) for p in args.receipts]
    if len(receipts) < 2 or len(set(str(p.resolve()) for p in receipts)) != len(receipts):
        raise ValueError("need_two_or_more_distinct_receipts")
    out.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    nodes: dict[str, dict[str, Any]] = {}
    for index, path in enumerate(receipts):
        result, digest, resolved = load_receipt(path)
        ids = [str(row["id"]) for row in result["statuses"] if row.get("id")]
        before = set(nodes)
        for row in result["statuses"]:
            key = str(row.get("id") or "")
            if not key:
                continue
            if key in nodes:
                nodes[key]["receipt_indexes"].append(index)
                continue
            nodes[key] = {
                "id": key, "author": row.get("author"), "text": (row.get("text") or "")[:1200],
                "created_at": row.get("created_at"), "x_url": row.get("x_url"),
                "query": row.get("query"), "receipt_indexes": [index],
            }
        rows.append({
            "index": index, "path": resolved, "sha256": digest,
            "retrieved_at": result.get("retrieved_at"), "instance": result.get("instance"),
            "status_count": len(ids), "new_status_count": len(set(ids) - before),
            "status_ids": sorted(set(ids), reverse=True),
        })
    ordered = [nodes[key] for key in sorted(nodes, reverse=True)]
    union = {
        "schema": SCHEMA, "created_at": utc_now(), "label": args.label or "nitter_search_rss_union",
        "receipts": rows, "union_status_count": len(ordered),
        "statuses": ordered, "complete": False,
        "network_used": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "identity_rotated": False,
        "limitations": [
            "Offline composition of prior bounded RSS receipts; no new network observation is implied.",
            "A third-party mirror window is not a complete X search index.",
            "Quoted ids inside descriptions are not counted; only parsed guid/link statuses are used.",
        ],
    }
    marker.write_text(json.dumps(union, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "receipts": len(rows),
                      "union_status_count": len(ordered),
                      "incremental": [row["new_status_count"] for row in rows],
                      "complete": False}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", nargs="+", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--label")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())