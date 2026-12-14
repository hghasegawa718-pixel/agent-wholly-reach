"""Certify that a public Douban topic's anonymous comment corpus is closed.

The adapter already saves every root page, every explicit reply page and the
topic detail. This certifier checks the API-declared totals against the actual
distinct comment ids and the topic's own comments_count, and checks that every
declared topic image was fetched with real bytes. It does not read cookies,
tokens or profiles and does not solve challenges.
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

import argparse, hashlib, json
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "research-douban-topic-closure-v1"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def certify(result_dir: Path, media_receipt: Path | None) -> dict:
    result = load(result_dir / "douban-rexxar-tree-result.json")
    detail = load(result_dir / "topic-detail.json")
    problems: list[str] = []

    root_receipts = result["root_pages"]
    root_pages = [load(result_dir / row["file"]) for row in root_receipts]
    root_totals = {row.get("total") for row in root_pages}
    if len(root_totals) != 1:
        problems.append("root totals disagree")
    for receipt in root_receipts:
        if receipt.get("http_status") != 200:
            problems.append("root page http != 200: " + receipt["file"])
        if sha((result_dir / receipt["file"]).read_bytes()) != receipt.get("raw_sha256"):
            problems.append("root page sha mismatch: " + receipt["file"])
    hinted_roots = result.get("api_root_total")
    root_ids: set[str] = set()
    for page in root_pages:
        for row in page.get("comments") or []:
            if row.get("id") is not None:
                root_ids.add(str(row["id"]))
    if hinted_roots is not None and len(root_ids) != hinted_roots:
        problems.append("root id count != api total")

    reply_files = sorted(result_dir.glob("replies-*.json"))
    by_parent: dict[str, list[dict]] = {}
    for path in reply_files:
        payload = load(path)
        receipt = next((r for r in result["reply_pages"]
                        if result_dir / r["file"] == path), None)
        if receipt is None:
            problems.append("reply page missing from result receipt: " + path.name)
            continue
        parent = str(receipt.get("parent_comment_id"))
        if receipt.get("http_status") != 200:
            problems.append("reply page http != 200: " + path.name)
        if sha(path.read_bytes()) != receipt.get("raw_sha256"):
            problems.append("reply page sha mismatch: " + path.name)
        by_parent.setdefault(parent, []).append(payload)
    reply_ids: set[str] = set()
    expected_replies = 0
    for parent, pages in by_parent.items():
        total = pages[0].get("total")
        starts = [row.get("start") for row in pages]
        if total is None:
            problems.append("reply total absent for " + parent)
            continue
        expected_replies += int(total)
        seen = {str(row["id"]) for payload in pages
                for row in (payload.get("replies") or []) if row.get("id") is not None}
        if len(seen) != int(total):
            problems.append("reply ids != declared total for " + parent)
        if starts != list(range(0, int(total), 100))[:len(starts)]:
            problems.append("reply pages not contiguous for " + parent)
        reply_ids |= seen

    unique_nodes = result.get("unique_comment_nodes")
    comments_count = detail.get("comments_count")
    total_expected = (hinted_roots or 0) + expected_replies
    if unique_nodes != total_expected:
        problems.append("unique nodes != roots + replies")
    if comments_count is not None and comments_count != unique_nodes:
        problems.append("topic comments_count != unique nodes")
    if root_ids & reply_ids:
        problems.append("root and reply ids overlap")

    media = {"declared_images": len(detail.get("photos") or []),
             "fetched_images": 0, "bytes": 0, "all_http_200": False}
    if media_receipt and media_receipt.is_file():
        payload = load(media_receipt)
        rows = [row for row in payload.get("rows", [])
                if str(row.get("topic_id")) == str(result.get("topic_id"))]
        media["fetched_images"] = len(rows)
        media["bytes"] = sum(row.get("bytes", 0) for row in rows)
        media["all_http_200"] = bool(rows) and all(
            row.get("status") == 200 and row.get("bytes", 0) > 1000
            and row.get("sha256") not in (None, sha(b""))
            for row in rows)
        media["unique_sha256"] = len({row.get("sha256") for row in rows})
        if media["declared_images"] and media["fetched_images"] != media["declared_images"]:
            problems.append("declared images != fetched images")
        if not media["all_http_200"]:
            problems.append("some topic images lack real bytes")

    complete = not problems
    report = {
        "schema": SCHEMA, "certified_at": datetime.now(timezone.utc).isoformat(),
        "result_file": "douban-rexxar-tree-result.json",
        "result_sha256": sha((result_dir / "douban-rexxar-tree-result.json").read_bytes()),
        "topic_id": result.get("topic_id"), "root_total_hinted": hinted_roots,
        "root_unique": len(root_ids), "reply_total_hinted": expected_replies,
        "reply_unique": len(reply_ids), "reply_parents": len(by_parent),
        "unique_comment_nodes": unique_nodes, "topic_comments_count": comments_count,
        "media": media, "problems": problems, "complete": complete,
        "scope": "Anonymous public topic only; private groups, hidden/deleted items and platform-wide trees are excluded.",
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
    }
    (result_dir / "closure.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--result-dir", required=True)
    p.add_argument("--media-receipt")
    args = p.parse_args(argv)
    report = certify(Path(args.result_dir).resolve(),
                     Path(args.media_receipt).resolve() if args.media_receipt else None)
    print(json.dumps({k: report[k] for k in
                      ("schema", "topic_id", "root_unique", "reply_unique",
                       "unique_comment_nodes", "complete", "problems")},
                     ensure_ascii=False))
    return 0 if report["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
