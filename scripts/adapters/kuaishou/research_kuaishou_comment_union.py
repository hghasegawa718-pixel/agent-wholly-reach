"""Union anonymous Kuaishou comment receipts from tesla GraphQL and amagi H5.

The two public adapters use different anonymous routes for the same photo.
This adapter normalizes both into one node set by comment id, preserves real
root/child edges, reports per-route and union counts, and copies every raw
receipt with SHA-256. It reads no login, cookie, token, browser profile and
solves no CAPTCHA. Platform hints are not coverage proofs; complete=false.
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
import shutil
from pathlib import Path
from typing import Any

SCHEMA = "research-kuaishou-comment-union-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_bytes().decode("utf-8"))


def text(value: Any) -> str:
    return value if isinstance(value, str) else (str(value) if value is not None else "")


def add(nodes: dict[str, dict[str, Any]], key: Any, parent: Any, row: dict[str, Any],
        route: str) -> None:
    ident = str(key or "")
    if not ident:
        return
    current = nodes.setdefault(ident, {"id": ident, "parent_id": str(parent) if parent else None,
                                       "sources": []})
    if current.get("parent_id") is None and parent:
        current["parent_id"] = str(parent)
    for target, names in (("text", ("content",)), ("author", ("authorName", "author_name")),
                          ("timestamp", ("timestamp", "time"))):
        if current.get(target) in (None, "", 0):
            for name in names:
                if row.get(name) not in (None, "", 0):
                    current[target] = row.get(name)
                    break
    if route not in current["sources"]:
        current["sources"].append(route)


def normalize_tesla(data: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], int | None]:
    nodes: dict[str, dict[str, Any]] = {}
    for row in data.get("roots") or []:
        if isinstance(row, dict):
            add(nodes, row.get("commentId"), None, row, "tesla")
    children = data.get("children") or []
    if isinstance(children, dict):
        pairs = [(root_id, row) for root_id, group in children.items() for row in (group or [])]
    else:
        pairs = [(row.get("root") or row.get("parent"), row) for row in children]
    for root_id, row in pairs:
        if isinstance(row, dict):
            add(nodes, row.get("commentId"), root_id, row, "tesla")
    hint = data.get("root_total_hint")
    return nodes, hint if isinstance(hint, int) else None


def normalize_amagi(result_path: Path, data: dict[str, Any]
                    ) -> tuple[dict[str, dict[str, Any]], int | None, list[dict[str, Any]]]:
    nodes: dict[str, dict[str, Any]] = {}
    comment_file = None
    for receipt in data.get("receipts") or []:
        if str(receipt.get("file") or "").endswith("comments.json"):
            comment_file = result_path.parent / str(receipt["file"])
    if comment_file is None or not comment_file.is_file():
        return nodes, None, []
    raw = load(comment_file)
    payload = ((raw.get("response") or {}).get("data") or {})
    for row in payload.get("rootComments") or []:
        if isinstance(row, dict):
            add(nodes, row.get("comment_id"), None, row, "amagi")
    for root_id, group in (payload.get("subCommentsMap") or {}).items():
        for row in (group or {}).get("subComments") or []:
            if isinstance(row, dict):
                add(nodes, row.get("comment_id"), root_id, row, "amagi")
    hint = payload.get("commentCount")
    receipts: list[dict[str, Any]] = []
    for receipt in data.get("receipts") or []:
        name = str(receipt.get("file") or "")
        path = result_path.parent / name
        if not path.is_file() or path.resolve().parent != result_path.parent.resolve() / "receipts":
            continue
        digest = sha256(path)
        if receipt.get("sha256") and receipt["sha256"] != digest:
            raise ValueError("receipt_sha256_mismatch:" + name)
        receipts.append({"file": name, "sha256": digest, "bytes": path.stat().st_size})
    return nodes, hint if isinstance(hint, int) else None, receipts


def run(args: argparse.Namespace) -> int:
    tesla_path = Path(args.tesla).resolve()
    amagi_path = Path(args.amagi).resolve()
    if not tesla_path.is_file() or not amagi_path.is_file():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "input_missing"}, ensure_ascii=True))
        return 2
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "kuaishou-comment-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        tesla_data, tesla_receipts = load(tesla_path), None
        amagi_data = load(amagi_path)
        tesla_nodes, tesla_hint = normalize_tesla(tesla_data)
        amagi_nodes, amagi_hint, amagi_receipts = normalize_amagi(amagi_path, amagi_data)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)[:200]}, ensure_ascii=True))
        return 2
    nodes: dict[str, dict[str, Any]] = {}
    for route_nodes in (tesla_nodes, amagi_nodes):
        for key, row in route_nodes.items():
            add(nodes, key, row.get("parent_id"), row,
                "tesla" if route_nodes is tesla_nodes else "amagi")
    copies: list[dict[str, Any]] = []
    for name, source in (("tesla-result.json", tesla_path), ("amagi-result.json", amagi_path)):
        target = out / name
        shutil.copyfile(source, target)
        if target.read_bytes() != source.read_bytes():
            raise ValueError("input_copy_mismatch:" + name)
        copies.append({"file": name, "sha256": sha256(source), "bytes": source.stat().st_size})
    for name, source in (("tesla", tesla_path), ("amagi", amagi_path)):
        for receipt in ((tesla_data.get("receipts") or []) if name == "tesla" else
                        (amagi_data.get("receipts") or [])):
            file_name = str(receipt.get("file") or "")
            if not file_name or Path(file_name).name != file_name or not file_name.endswith(".json"):
                continue
            raw_path = source.parent / file_name
            if not raw_path.is_file():
                continue
            target = out / (name + "-" + file_name)
            shutil.copyfile(raw_path, target)
            if target.read_bytes() != raw_path.read_bytes():
                raise ValueError("receipt_copy_mismatch:" + file_name)
            copies.append({"file": target.name, "sha256": sha256(raw_path),
                           "bytes": raw_path.stat().st_size})
    new = sorted(set(amagi_nodes) - set(tesla_nodes))
    result = {
        "schema": SCHEMA, "created_at": utc_now(), "status": "ok" if nodes else "failed",
        "photo_id": amagi_data.get("photo_id") or tesla_data.get("photo_id"),
        "route_counts": {"tesla": len(tesla_nodes), "amagi": len(amagi_nodes)},
        "hint": {"tesla_root_total": tesla_hint, "amagi_root_total": amagi_hint},
        "union_nodes": len(nodes),
        "union_roots": sum(1 for row in nodes.values() if not row.get("parent_id")),
        "union_children": sum(1 for row in nodes.values() if row.get("parent_id")),
        "new_vs_tesla": len(new), "new_node_ids": new,
        "inputs": copies,
        "comments": [nodes[key] for key in sorted(nodes)],
        "authentication": "none", "cookies_read": False, "captcha_solved": False,
        "complete": False,
        "limitations": [
            "Only comments present in the two supplied anonymous receipts are merged.",
            "Platform hints are not proof of full root or reply trees.",
            "No login, cookie, token, browser profile, CAPTCHA solving or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "photo_id", "route_counts",
                                             "hint", "union_nodes", "union_roots",
                                             "union_children", "new_vs_tesla", "complete")},
                     ensure_ascii=True))
    return 0 if nodes else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tesla", required=True, help="result JSON from research_kuaishou_tesla_tree.py")
    p.add_argument("--amagi", required=True, help="result JSON from research_kuaishou_amagi_comments.py")
    p.add_argument("--output-dir", required=True)
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
