"""Merge Facebook public root comments with anonymous mobile reply windows.

Inputs are existing receipts: an Adlicio root-comment response and one or more
Facebook mobile reply receipt JSONs. The adapter merges by public comment id,
keeps parent hints from the permalink query, and records each input hash. No
login, cookie, token, browser profile or challenge bypass is used.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SCHEMA = "research-facebook-reply-union-v1"
COMMENT_ID = re.compile(r"comment_id=(\d+)")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: str) -> tuple[dict[str, Any], dict[str, Any]]:
    file = Path(path).resolve()
    return json.loads(file.read_text(encoding="utf-8")), {"path": str(file), "sha256": sha(file)}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "facebook-reply-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    adlicio, adlicio_receipt = load(args.adlicio)
    roots: dict[str, dict[str, Any]] = {}
    for row in (adlicio.get("result") or {}).get("comments") or []:
        match = COMMENT_ID.search(str(row.get("permalink") or ""))
        if not match:
            continue
        cid = match.group(1)
        roots[cid] = {"id": cid, "body": row.get("body"),
                      "score": row.get("score"), "permalink": row.get("permalink")}

    replies: dict[str, dict[str, Any]] = {}
    other: dict[str, dict[str, Any]] = {}
    target_roots: dict[str, dict[str, Any]] = {}
    mobile_receipts = []
    for path in args.mobile:
        data, receipt = load(path)
        mobile_receipts.append(receipt)
        for row in data.get("target_roots") or []:
            cid = str(row.get("id") or row.get("resolved_root_id") or "")
            if cid:
                target_roots[cid] = {"id": cid, "author": row.get("author"),
                                     "body": row.get("body"),
                                     "time_hint": row.get("time_hint")}
                roots.setdefault(cid, target_roots[cid])
        for row in data.get("replies") or []:
            cid = str(row.get("id") or "")
            if cid:
                replies[cid] = {"id": cid, "parent_hint": row.get("parent_hint"),
                                "author": row.get("author"), "body": row.get("body"),
                                "time_hint": row.get("time_hint")}
        for row in data.get("other_visible_comments") or []:
            cid = str(row.get("id") or "")
            if cid and cid not in roots and cid not in replies:
                other[cid] = {"id": cid, "author": row.get("author"),
                              "body": row.get("body"), "time_hint": row.get("time_hint")}

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "post_url": (adlicio.get("result") or {}).get("url"),
        "roots": [roots[key] for key in sorted(roots)],
        "replies": [replies[key] for key in sorted(replies)],
        "other_visible_comments": [other[key] for key in sorted(other)],
        "counts": {"roots": len(roots), "replies": len(replies),
                   "other_visible": len(other),
                   "mobile_target_roots": len(target_roots)},
        "receipts": {"adlicio": adlicio_receipt, "mobile": mobile_receipts},
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "Root rows and reply windows are bounded anonymous samples, not a complete Facebook thread.",
            "parent_hint comes from the public permalink query and is not a verified server parent id.",
            "No login, cookie, token, browser profile or CAPTCHA bypass is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "counts": result["counts"], "complete": False},
                     ensure_ascii=True))
    return 0 if result["counts"]["replies"] else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adlicio", required=True)
    parser.add_argument("--mobile", action="append", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
