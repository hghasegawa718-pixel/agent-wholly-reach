"""Merge anonymous public Instagram comment receipts by comment id."""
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

SCHEMA = "research-instagram-comment-union-v1"

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def read_receipt(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), digest(raw)

def normalize(row: dict[str, Any], source: str, kind_hint: str) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    identifier = str(row.get("id") or row.get("pk") or "").strip()
    if not identifier:
        return None
    parent = row.get("parent_id")
    parent_id = str(parent).strip() if parent else None
    author = row.get("author")
    if isinstance(author, dict):
        author = author.get("username") or author.get("screen_name") or author.get("value")
    return {
        "id": identifier,
        "parent_id": parent_id,
        "kind": "reply" if parent_id or kind_hint == "reply" else "root",
        "text": row.get("text") or row.get("body") or "",
        "author": author,
        "created_at": row.get("created_at"),
        "reply_count_hint": row.get("reply_count_hint", row.get("child_count")),
        "like_count": row.get("like_count"),
        "sources": [source],
    }

def build_union(anon: dict[str, Any], igwatcher: dict[str, Any],
                anon_digest: str, ig_digest: str,
                jina: dict[str, Any] | None = None,
                jina_digest: str | None = None) -> dict[str, Any]:
    receipts = [anon, igwatcher] + ([jina] if jina else [])
    shortcodes = {
        str(row.get("shortcode")) for row in receipts
        if row and row.get("shortcode")
    }
    if len(shortcodes) > 1:
        raise ValueError("shortcode_mismatch")
    by_id: dict[str, dict[str, Any]] = {}
    for row in anon.get("comments") or []:
        node = normalize(row, "instagram_anon_graphql", "root")
        if node:
            by_id.setdefault(node["id"], node)
    for label, rows in (("top", igwatcher.get("comments") or []),
                        ("reply", igwatcher.get("replies") or [])):
        for row in rows:
            node = normalize(row, "igwatcher_public_widget", label)
            if not node:
                continue
            existing = by_id.get(node["id"])
            if existing is None:
                by_id[node["id"]] = node
            elif "igwatcher_public_widget" not in existing["sources"]:
                existing["sources"].append("igwatcher_public_widget")
    if jina:
        for row in jina.get("comments") or []:
            node = normalize(row, "instagram_jina_reader", "root")
            if not node:
                continue
            existing = by_id.get(node["id"])
            if existing is None:
                by_id[node["id"]] = node
            elif "instagram_jina_reader" not in existing["sources"]:
                existing["sources"].append("instagram_jina_reader")
    nodes = [by_id[key] for key in sorted(by_id)]
    anon_ids = {str(row.get("pk") or row.get("id")) for row in anon.get("comments") or [] if row.get("pk") or row.get("id")}
    ig_ids = {str(row.get("id")) for row in (igwatcher.get("comments") or []) + (igwatcher.get("replies") or []) if row.get("id")}
    jina_ids = {str(row.get("id")) for row in ((jina or {}).get("comments") or []) if row.get("id")}
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if nodes else "failed",
        "shortcode": next(iter(shortcodes)) if shortcodes else None,
        "sources": [
            {"name": "instagram_anon_graphql", "receipt_sha256": anon_digest,
             "comments": len(anon.get("comments") or []), "stop_reason": anon.get("stop_reason")},
            {"name": "igwatcher_public_widget", "receipt_sha256": ig_digest,
             "comments": len(igwatcher.get("comments") or []),
             "replies": len(igwatcher.get("replies") or []),
             "stop_reason": igwatcher.get("stop_reason")},
        ] + ([{"name": "instagram_jina_reader", "receipt_sha256": jina_digest,
               "comments": len((jina or {}).get("comments") or []),
               "stop_reason": (jina or {}).get("stop_reason")}] if jina else []),
        "anon_unique": len(anon_ids),
        "igwatcher_unique": len(ig_ids),
        "overlap": len(anon_ids & ig_ids),
        "unique_nodes": len(nodes),
        "roots": sum(1 for node in nodes if node["kind"] == "root"),
        "replies": sum(1 for node in nodes if node["kind"] == "reply"),
        "igwatcher_only": len(ig_ids - anon_ids),
        "jina_unique": len(jina_ids),
        "jina_only": len(jina_ids - anon_ids - ig_ids),
        "comment_count_hint": igwatcher.get("comment_count_hint"),
        "nodes": nodes,
        "complete": False,
        "no_login": True,
        "credential_values_persisted": False,
        "limitations": [
            "This is a deterministic union of bounded anonymous public receipts; a third reader receipt is optional.",
            "Platform counts are hints and are not evidence that the same number of comments was read.",
            "Nested reply continuity is not proven; each node keeps its source list.",
        ],
    }

def run(args: argparse.Namespace) -> int:
    anon, anon_digest = read_receipt(Path(args.anon_receipt).resolve())
    igwatcher, ig_digest = read_receipt(Path(args.igwatcher_receipt).resolve())
    jina, jina_digest = (None, None)
    if getattr(args, "jina_receipt", None):
        jina, jina_digest = read_receipt(Path(args.jina_receipt).resolve())
    result = build_union(anon, igwatcher, anon_digest, ig_digest, jina, jina_digest)
    output = Path(args.output_dir).resolve()
    marker = output / "instagram-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("schema", "status", "shortcode", "anon_unique", "igwatcher_unique", "jina_unique", "overlap", "unique_nodes", "jina_only", "complete")}))
    return 0 if result["status"] == "ok" else 2

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anon-receipt", required=True)
    parser.add_argument("--igwatcher-receipt", required=True)
    parser.add_argument("--jina-receipt", help="Optional bounded public Jina reader receipt")
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))

if __name__ == "__main__":
    raise SystemExit(main())
