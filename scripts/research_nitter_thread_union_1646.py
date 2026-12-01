from pathlib import Path
import argparse
import datetime
import hashlib
import json
import sys

SCHEMA = "research-nitter-timeline-union-v1"
BASE_SCHEMAS = {"research-nitter-rss-union-v1", "research-nitter-timeline-union-v1"}
TIMELINE_SCHEMA = "research-nitter-public-v1"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_json(path: Path):
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8")), digest(raw)


def run(args):
    out = Path(args.output_dir).resolve()
    marker = out / "nitter-timeline-union.json"
    if marker.exists():
        print(json.dumps({"ok": False, "error": "output_directory_already_consumed"}, ensure_ascii=False))
        return 2
    base_path = Path(args.search_union).resolve()
    base, base_sha = load_json(base_path)
    if base.get("schema") not in BASE_SCHEMAS or not isinstance(base.get("statuses"), list):
        raise ValueError("unexpected_search_union_schema")
    timeline_paths = [Path(p).resolve() for p in args.timeline_receipts]
    if not timeline_paths:
        raise ValueError("timeline_receipts_required")
    out.mkdir(parents=True, exist_ok=True)
    nodes = {}
    for row in base["statuses"]:
        key = str(row.get("id") or "")
        if not key or key in nodes:
            continue
        nodes[key] = {
            "id": key,
            "author": row.get("author"),
            "text": (row.get("text") or "")[:1200],
            "created_at": row.get("created_at"),
            "x_url": row.get("x_url"),
            "query": row.get("query"),
            "handle": None,
            "receipt_indexes": [],
            "source": "search_rss_union",
        }
    base_count = len(nodes)
    rows = []
    for index, path in enumerate(timeline_paths):
        doc, sha = load_json(path)
        if doc.get("schema") != TIMELINE_SCHEMA or doc.get("mode") not in {"timeline", "status"}:
            raise ValueError(f"unexpected_timeline_schema:{path}")
        items = doc.get("items")
        if not isinstance(items, list):
            raise ValueError(f"missing_items:{path}")
        before = set(nodes)
        for item in items:
            key = str(item.get("id") or "")
            if not key:
                continue
            if key in nodes:
                continue
            nodes[key] = {
                "id": key,
                "author": item.get("author"),
                "text": (item.get("text") or "")[:1200],
                "created_at": item.get("created_at"),
                "x_url": item.get("x_url"),
                "query": None,
                "handle": (doc.get("selector") or {}).get("handle"),
                "receipt_indexes": [],
                "source": "nitter_timeline_rss" if doc.get("mode") == "timeline" else "nitter_status_page",
            }
        new_ids = set(nodes) - before
        for key in new_ids:
            nodes[key]["receipt_indexes"].append(index)
        rows.append({
            "index": index,
            "path": str(path),
            "sha256": sha,
            "instance": doc.get("instance"),
            "handle": (doc.get("selector") or {}).get("handle"),
            "mode": doc.get("mode"),
            "post_id": (doc.get("selector") or {}).get("post_id"),
            "stop_reason": doc.get("stop_reason"),
            "proxy": doc.get("proxy_used"),
            "items_found": len(items),
            "new_status_count": len(new_ids),
        })
    union = {
        "schema": SCHEMA,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "label": args.label or "nitter_search_plus_timeline_union",
        "search_union": {"path": str(base_path), "sha256": base_sha, "status_count": base_count},
        "timeline_receipts": rows,
        "base_status_count": base_count,
        "new_status_count": len(nodes) - base_count,
        "union_status_count": len(nodes),
        "statuses": [nodes[key] for key in sorted(nodes, reverse=True)],
        "complete": False,
        "network_used": False,
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "identity_rotated": False,
        "limitations": [
            "Offline composition of previously saved bounded receipts; no new network observation.",
            "A public mirror's timeline window is not a complete account timeline or X index.",
            "Failure receipts with zero items are retained as boundaries, not as empty timelines.",
        ],
    }
    marker.write_text(json.dumps(union, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA,
        "base_status_count": base_count,
        "new_status_count": union["new_status_count"],
        "union_status_count": union["union_status_count"],
        "timeline_receipts": len(rows),
        "complete": False,
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Union saved Nitter search and timeline receipts offline.")
    parser.add_argument("--search-union", required=True)
    parser.add_argument("--timeline-receipts", nargs="+", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--label")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
