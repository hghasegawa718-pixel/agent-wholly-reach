"""Deterministically union comment nodes from several bounded Reddit GQL receipts."""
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

SCHEMA = "research-reddit-receipt-union-v1"

def canonical(value: Any) -> str:
    """Strip Reddit type prefixes so GQL and archive receipts deduplicate correctly."""
    text = str(value or "").strip()
    return text[3:] if text.startswith("t1_") else text

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def load(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), digest(raw)

def build_union(receipts: list[tuple[dict[str, Any], str, str]]) -> dict[str, Any]:
    post_ids = {str(row.get("post_id")) for row, _, _ in receipts if row.get("post_id")}
    if len(post_ids) > 1:
        raise ValueError("post_id_mismatch")
    by_id: dict[str, dict[str, Any]] = {}
    sources = []
    for receipt, raw_digest, path in receipts:
        ids = set()
        for node in receipt.get("comments") or []:
            identifier = canonical(node.get("id"))
            if not identifier:
                continue
            ids.add(identifier)
            current = by_id.get(identifier)
            if current is None:
                clone = dict(node)
                clone["id"] = identifier
                if node.get("parent_id"):
                    clone["parent_id"] = canonical(node.get("parent_id"))
                clone["sources"] = [path]
                by_id[identifier] = clone
            elif path not in current["sources"]:
                current["sources"].append(path)
        sources.append({
            "path": path,
            "receipt_sha256": raw_digest,
            "sort": receipt.get("sort") or receipt.get("sorts"),
            "comments": len(ids),
            "comment_count_hint": receipt.get("comment_count_hint"),
        })
    nodes = [by_id[key] for key in sorted(by_id)]
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if nodes else "failed",
        "post_id": next(iter(post_ids)) if post_ids else None,
        "sources": sources,
        "unique_comments": len(nodes),
        "roots": sum(1 for node in nodes if not node.get("parent_id")),
        "replies": sum(1 for node in nodes if node.get("parent_id")),
        "comment_count_hint": max(
            (int(row.get("comment_count_hint") or 0) for row, _, _ in receipts), default=0
        ) or None,
        "comments": nodes,
        "complete": False,
        "credential_values_persisted": False,
        "limitations": [
            "This union is deterministic over the supplied bounded anonymous receipts only.",
            "A public comment count hint is not proof of equal coverage.",
            "Multiple public sorts and archive snapshots are separate anonymous windows; this union does not prove a complete reply tree.",
            "GQL t1_ prefixes are canonicalized to bare ids so the same comment is not counted twice.",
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
    marker = output / "reddit-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("schema", "status", "post_id", "unique_comments", "roots", "replies", "comment_count_hint", "complete")}))
    return 0 if result["status"] == "ok" else 2

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", nargs="+", required=True)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))

if __name__ == "__main__":
    raise SystemExit(main())
