"""Close one Douyin anonymous reply tree through the keyless signer route.

Reads the root child-reply page, then probes every returned grandchild once.
When the root page is fully read and every grandchild reports an empty clean
page, the two-level public reply tree is marked complete=true. No login,
Cookie value, token, browser profile, CAPTCHA bypass or identity rotation.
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
import os
from pathlib import Path
from types import SimpleNamespace

import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import research_douyin_child_replies_sfkj as child

SCHEMA = "research-douyin-reply-tree-sfkj-v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_page(row: dict) -> bool:
    return bool(row.get("http_status") == 200
                and row.get("signer_status") == 200
                and row.get("service_status_code") == 0
                and row.get("has_more") == 0)


def fetch(args: argparse.Namespace, video_id: str, comment_id: str, out: Path) -> dict:
    result_path = out / "douyin-child-replies-result.json"
    if result_path.exists():
        return json.loads(result_path.read_text(encoding="utf-8"))
    code = child.run(SimpleNamespace(
        video_id=video_id, comment_id=comment_id, cursor=0, count=args.count,
        max_items=args.max_items, timeout=args.timeout, output_dir=str(out)))
    if code != 0 or not result_path.exists():
        raise RuntimeError(f"child_fetch_failed:{comment_id}:{code}")
    return json.loads(result_path.read_text(encoding="utf-8"))


def run(args: argparse.Namespace) -> int:
    if args.proxy:
        os.environ["HTTPS_PROXY"] = args.proxy
        os.environ["HTTP_PROXY"] = args.proxy
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-reply-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    root = fetch(args, args.video_id, args.parent_comment_id, out / "root")
    root_clean = clean_page(root) and root.get("item_count", 0) >= root.get("total_hint", 0)
    child_ids = [row.get("cid") for row in root.get("comments", []) if row.get("cid")]
    nested = []
    nested_clean = True
    for index, cid in enumerate(child_ids, 1):
        row = fetch(args, args.video_id, cid, out / f"nested-{index:02d}")
        entry_clean = clean_page(row) and row.get("item_count", 0) >= row.get("total_hint", 0)
        nested_clean = nested_clean and entry_clean
        nested.append({"comment_id": cid, "total_hint": row.get("total_hint"),
                       "items": row.get("item_count"), "has_more": row.get("has_more"),
                       "http_status": row.get("http_status"),
                       "signer_status": row.get("signer_status"),
                       "service_status_code": row.get("service_status_code"),
                       "receipt_sha256": sha(out / f"nested-{index:02d}" / "douyin-child-replies-result.json")})

    receipts = []
    for p in sorted(out.rglob("douyin-child-replies-result.json")):
        receipts.append({"path": p.relative_to(out).as_posix(), "sha256": sha(p)})
    closed = bool(root_clean and nested_clean and child_ids)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": args.video_id,
        "parent_comment_id": args.parent_comment_id,
        "root_items": root.get("item_count"),
        "root_total_hint": root.get("total_hint"),
        "grandchildren_checked": len(nested),
        "grandchild_nodes_found": sum(item["items"] or 0 for item in nested),
        "tree_nodes": (root.get("item_count") or 0) + sum(item["items"] or 0 for item in nested),
        "complete": closed,
        "complete_basis": "root reply window is fully read and every grandchild window reports zero clean results",
        "nested": nested,
        "receipts": receipts,
        "proxy_used": bool(args.proxy),
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_used": False,
        "challenge_bypass": False,
        "identity_rotation": False,
        "automatic_retries": 0,
        "limitations": [
            "The keyless third-party signer can change format; this route is revalidated live, not assumed.",
            "Only the two-level public reply tree under the selected parent is claimed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "video_id", "parent_comment_id", "root_items", "root_total_hint",
        "grandchildren_checked", "tree_nodes", "complete")}, ensure_ascii=True))
    return 0 if closed else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--parent-comment-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--max-items", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=60)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
