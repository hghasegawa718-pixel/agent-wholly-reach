"""Union multiple anonymous TikTok signed-comment sweep receipts by comment id.

Inputs are existing result.json files from research_tiktok_signed_comments.py.
The adapter de-duplicates roots and replies, preserves parent links, records
each input hash and hint, and never claims a full tree. No login, cookie,
token, browser profile, captcha bypass or identity rotation is used.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SCHEMA = "research-tiktok-comment-union-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "tiktok-comment-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    roots: dict[str, dict[str, Any]] = {}
    replies: dict[str, dict[str, Any]] = {}
    inputs: list[dict[str, Any]] = []
    video_ids: set[str] = set()
    hints: list[Any] = []
    for value in args.input:
        path = Path(value).resolve()
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("video_id"):
            video_ids.add(str(data["video_id"]))
        if data.get("root_hint") is not None:
            hints.append(data["root_hint"])
        roots_before, replies_before = len(roots), len(replies)
        for row in data.get("comments") or []:
            cid = str(row.get("id") or "")
            if cid:
                roots.setdefault(cid, row)
        for row in data.get("replies") or []:
            cid = str(row.get("id") or "")
            if cid:
                replies.setdefault(cid, row)
        inputs.append({
            "path": str(path), "sha256": sha(path),
            "comments_read": data.get("comments_read"),
            "replies_read": data.get("replies_read"),
            "root_hint": data.get("root_hint"),
            "new_roots": len(roots) - roots_before,
            "new_replies": len(replies) - replies_before,
            "scan": data.get("comment_scan"),
        })

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "video_ids": sorted(video_ids),
        "hint_values": hints,
        "union_roots": len(roots), "union_replies": len(replies),
        "union_nodes": len(roots) + len(replies),
        "roots": [roots[key] for key in sorted(roots)],
        "replies": [replies[key] for key in sorted(replies)],
        "inputs": inputs,
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "Each input is a bounded anonymous cursor window; hints vary by service response and are not coverage.",
            "Hidden, deleted and login-gated comments are not claimed.",
            "No login, cookie, token, browser profile, captcha bypass or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "video_ids", "hint_values",
                                             "union_roots", "union_replies", "union_nodes",
                                             "complete")}, ensure_ascii=True))
    return 0 if result["union_nodes"] else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
