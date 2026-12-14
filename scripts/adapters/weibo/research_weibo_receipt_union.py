"""Deterministically union bounded anonymous Weibo comment receipts by max_id_type."""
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

SCHEMA = "research-weibo-receipt-union-v1"

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def load(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), digest(raw)

def walk(node: dict[str, Any]):
    yield node
    for key in ("embedded_replies", "child_comments", "ajax_reply_comments"):
        for child in node.get(key) or []:
            if isinstance(child, dict):
                yield from walk(child)

def build_union(receipts: list[tuple[dict[str, Any], str, str]]) -> dict[str, Any]:
    post_ids = {str(row.get("post_id")) for row, _, _ in receipts if row.get("post_id")}
    if len(post_ids) > 1:
        raise ValueError("post_id_mismatch")
    by_id: dict[str, dict[str, Any]] = {}
    sources = []
    for receipt, raw_digest, path in receipts:
        ids: set[str] = set()
        for root in receipt.get("items") or []:
            if not isinstance(root, dict):
                continue
            for node in walk(root):
                identifier = str(node.get("id") or "").strip()
                if not identifier:
                    continue
                ids.add(identifier)
                current = by_id.get(identifier)
                if current is None:
                    clone = dict(node)
                    for key in ("embedded_replies", "child_comments", "ajax_reply_comments"):
                        clone.pop(key, None)
                    clone["sources"] = [path]
                    by_id[identifier] = clone
                elif path not in current["sources"]:
                    current["sources"].append(path)
        sources.append({
            "path": path,
            "receipt_sha256": raw_digest,
            "max_id_type": receipt.get("ajax_max_id_type"),
            "flow": receipt.get("ajax_flow"),
            "comments_returned": receipt.get("comments_returned"),
            "replies_returned": receipt.get("replies_returned"),
            "child_comments_returned": receipt.get("child_comments_returned"),
            "ajax_replies_returned": receipt.get("ajax_replies_returned"),
            "total_hint": receipt.get("total_hint"),
            "nodes_seen": len(ids),
        })
    nodes = [by_id[key] for key in sorted(by_id)]
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if nodes else "failed",
        "post_id": next(iter(post_ids)) if post_ids else None,
        "sources": sources,
        "unique_nodes": len(nodes),
        "roots": sum(1 for n in nodes if str(n.get("root_id") or n.get("id") or "") == str(n.get("id"))),
        "replies": sum(1 for n in nodes if str(n.get("root_id") or "") != str(n.get("id"))),
        "total_hint": max((int(r.get("total_hint") or 0) for r, _, _ in receipts), default=0) or None,
        "comments": nodes,
        "complete": False,
        "credential_values_persisted": False,
        "limitations": [
            "This union is deterministic over the supplied bounded anonymous receipts only.",
            "Different ajax max_id_type values expose overlapping anonymous windows; the union does not prove a complete tree.",
            "A public total hint is not proof of equal coverage; deeper pages may return NEED_LOGIN.",
        ],
    }

def run(args: argparse.Namespace) -> int:
    receipts = []
    for value in args.receipts:
        path = Path(value).resolve()
        row, raw_digest = load(path)
        receipts.append((row, raw_digest, str(path)))
    result = build_union(receipts)
    output = Path(args.output_dir).resolve()
    marker = output / "weibo-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "post_id", "unique_nodes", "roots", "replies", "total_hint", "complete")}))
    return 0 if result["status"] == "ok" else 2

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipts", nargs="+", required=True)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))

if __name__ == "__main__":
    raise SystemExit(main())
