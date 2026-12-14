"""Project a YouTube union receipt into an explicit parent/child tree.

The anonymous YouTube collectors expose real parent_id edges, but some receipts
store nodes in a flat list. This adapter performs a deterministic local
projection: it uses only parent_id values already present in the receipt, keeps
orphans and cycles visible instead of guessing, and never claims completeness.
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

import argparse, datetime, hashlib, json
from pathlib import Path
from typing import Any

SCHEMA = "research-youtube-nested-tree-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_rows(payload: Any) -> tuple[list[dict[str, Any]], str | None]:
    if not isinstance(payload, dict):
        return [], None
    rows = payload.get("comments") or payload.get("nodes") or []
    if not isinstance(rows, list):
        return [], None
    out = [row for row in rows if isinstance(row, dict) and row.get("id")]
    return out, payload.get("video_id") or payload.get("videoId")


def project(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {str(row["id"]): dict(row) for row in rows}
    children: dict[str, list[str]] = {key: [] for key in by_id}
    roots: list[str] = []
    orphans: list[str] = []
    cycles: list[str] = []
    for key, row in by_id.items():
        parent = row.get("parent_id") or row.get("parent")
        parent_key = str(parent) if parent else None
        if parent_key and parent_key.strip().lower() in {"root", "null", "none"}:
            parent_key = None
        if not parent_key:
            roots.append(key)
        elif parent_key not in by_id:
            orphans.append(key)
        elif parent_key == key:
            cycles.append(key)
        else:
            children[parent_key].append(key)
    # Detect multi-node cycles conservatively by walking parent links.
    for key in by_id:
        seen = {key}
        cursor = key
        for _ in range(len(by_id) + 1):
            row = by_id[cursor]
            parent = row.get("parent_id") or row.get("parent")
            if not parent:
                break
            parent_key = str(parent)
            if parent_key.strip().lower() in {"root", "null", "none"}:
                break
            if parent_key not in by_id:
                break
            if parent_key in seen:
                if key not in cycles:
                    cycles.append(key)
                break
            seen.add(parent_key)
            cursor = parent_key
    for key in roots:
        by_id[key]["depth"] = 0
    queue = list(roots)
    while queue:
        current = queue.pop(0)
        depth = int(by_id[current].get("depth") or 0)
        for child in children[current]:
            if "depth" in by_id[child]:
                continue
            by_id[child]["depth"] = depth + 1
            queue.append(child)
    for key in list(orphans) + list(cycles):
        by_id[key].setdefault("depth", None)
    return {
        "nodes": list(by_id.values()), "roots": sorted(roots),
        "orphans": sorted(orphans), "cycles": sorted(cycles),
        "edges": sum(len(value) for value in children.values()),
        "max_depth": max((row.get("depth") or 0) for row in by_id.values()) if by_id else 0,
        "unplaced": sorted(set(orphans) | set(cycles)),
    }


def run(args: argparse.Namespace) -> int:
    source = Path(args.receipt).resolve()
    out = Path(args.output_dir).resolve()
    marker = out / "youtube-nested-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    payload = json.loads(source.read_text(encoding="utf-8"))
    rows, video_id = collect_rows(payload)
    tree = project(rows)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if rows else "failed",
        "source": str(source), "source_sha256": sha256(source),
        "video_id": video_id, "input_nodes": len(rows),
        "root_count": len(tree["roots"]), "edges": tree["edges"],
        "orphan_count": len(tree["orphans"]), "cycle_count": len(tree["cycles"]),
        "max_depth": tree["max_depth"], "nodes": tree["nodes"],
        "complete": False, "authentication": "none", "cookies_read": False,
        "recomputed_local_edges": False,
        "limitations": [
            "Parent links come only from explicit parent_id/parent fields already present in the source receipt.",
            "Orphans and cycles remain visible and are never attached by text similarity or guessing.",
            "The projection is local and does not re-request the platform; it cannot add missing anonymous-window nodes.",
        ],
    }
    out.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "input_nodes", "root_count", "edges",
        "orphan_count", "cycle_count", "max_depth", "complete")}, ensure_ascii=True))
    return 0 if rows else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": type(exc).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
