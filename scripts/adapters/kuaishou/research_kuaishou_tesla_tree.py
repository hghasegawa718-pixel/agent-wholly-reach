"""Read public Kuaishou root comments and their child replies anonymously.

Kuaishou's public GraphQL endpoint exposes ``teslaCommentList`` and
``teslaSubCommentList``. Unlike the older ``visionCommentList`` operations,
these answer without a captcha in an anonymous desktop-UA session. The adapter
pages roots by pcursor, then requests each root's child feed when the root's
subCommentCount hint is positive. Raw responses and SHA-256 digests are kept.

No login, cookie value, token, browser profile, captcha solving or identity
rotation is used. Counts reported by the service are hints only; the result is
always complete=false because hidden/deleted rows and platform-side windows
cannot be ruled out.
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
import re
from pathlib import Path
from typing import Any
import requests


SCHEMA = "research-kuaishou-tesla-tree-v1"
API = "https://www.kuaishou.com/graphql"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Origin": "https://www.kuaishou.com",
           "Referer": "https://www.kuaishou.com/", "Accept": "application/json"}
ROOT_QUERY = """query teslaCommentList($photoId:String,$pcursor:String){
  teslaCommentList(photoId:$photoId,pcursor:$pcursor){
    pcursor commentCount rootComments{commentId authorId authorName content timestamp likedCount realLikedCount subCommentCount}
  }
}"""
SUB_QUERY = """mutation teslaSubCommentList($photoId:String,$rootCommentId:String,$pcursor:String){
  teslaSubCommentList(photoId:$photoId,rootCommentId:$rootCommentId,pcursor:$pcursor){
    pcursor subComments{commentId authorId authorName content timestamp likedCount realLikedCount replyToUserName}
  }
}"""
PHOTO_ID = re.compile(r"(?:short-video/|photo/)([A-Za-z0-9]+)")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def photo_id(value: str) -> str:
    match = PHOTO_ID.search((value or "").strip())
    return match.group(1) if match else (value or "").strip()


def fetch(session: Any, operation: str, variables: dict[str, str], query: str,
          timeout: int) -> tuple[int, dict[str, Any], bytes]:
    response = session.post(API, json={"operationName": operation, "variables": variables,
                                       "query": query}, headers=HEADERS, timeout=timeout)
    raw = response.content[:2_000_001]
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {}
    return response.status_code, payload if isinstance(payload, dict) else {}, raw


def save_receipt(out: Path, name: str, raw: bytes, **fields: Any) -> dict[str, Any]:
    (out / name).write_bytes(raw)
    receipt = {"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    receipt.update(fields)
    return receipt


def run(args: argparse.Namespace) -> int:
    target = photo_id(args.photo_id)
    if not target or not re.fullmatch(r"[A-Za-z0-9]+", target):
        raise ValueError("public_photo_id_required")
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-tesla-tree-result.json"
    if marker.exists():
        raise ValueError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    receipts: list[dict[str, Any]] = []
    roots: dict[str, dict[str, Any]] = {}
    children: dict[str, dict[str, Any]] = {}
    hint = None
    cursor = ""
    root_exhausted = False
    for page in range(1, args.max_pages + 1):
        status, payload, raw = fetch(session, "teslaCommentList",
                                     {"photoId": target, "pcursor": cursor},
                                     ROOT_QUERY, args.timeout)
        receipts.append(save_receipt(out, f"roots-p{page}.json", raw, kind="roots",
                                     page=page, http_status=status,
                                     errors=bool(payload.get("errors"))))
        errors = payload.get("errors") or []
        if errors:
            break
        feed = (payload.get("data") or {}).get("teslaCommentList") or {}
        if feed.get("commentCount") is not None:
            hint = feed.get("commentCount")
        rows = feed.get("rootComments") or []
        fresh = 0
        for row in rows:
            rid = str(row.get("commentId") or "")
            if not rid or rid in roots:
                continue
            fresh += 1
            roots[rid] = {"commentId": rid,
                          "authorName": row.get("authorName") or "",
                          "content": (row.get("content") or "")[:400],
                          "timestamp": row.get("timestamp"),
                          "likedCount": row.get("likedCount"),
                          "sub_hint": int(row.get("subCommentCount") or 0)}
        next_cursor = feed.get("pcursor") or ""
        if not rows or fresh == 0 or next_cursor in ("", "no_more") or next_cursor == cursor:
            root_exhausted = next_cursor == "no_more"
            break
        cursor = next_cursor

    sub_exhausted = True
    for rid, info in roots.items():
        if info["sub_hint"] <= 0:
            continue
        sub_cursor = ""
        for page in range(1, args.sub_pages + 1):
            status, payload, raw = fetch(session, "teslaSubCommentList",
                                         {"photoId": target, "rootCommentId": rid,
                                          "pcursor": sub_cursor},
                                         SUB_QUERY, args.timeout)
            receipts.append(save_receipt(out, f"sub-{rid}-p{page}.json", raw,
                                         kind="children", root=rid, page=page,
                                         http_status=status,
                                         errors=bool(payload.get("errors"))))
            if payload.get("errors"):
                sub_exhausted = False
                break
            feed = (payload.get("data") or {}).get("teslaSubCommentList") or {}
            rows = feed.get("subComments") or []
            fresh = 0
            for row in rows:
                cid = str(row.get("commentId") or "")
                if not cid or cid in children:
                    continue
                fresh += 1
                children[cid] = {"commentId": cid, "root": rid,
                                 "authorName": row.get("authorName") or "",
                                 "content": (row.get("content") or "")[:400],
                                 "timestamp": row.get("timestamp"),
                                 "likedCount": row.get("likedCount"),
                                 "replyToUserName": row.get("replyToUserName") or ""}
            next_cursor = feed.get("pcursor") or ""
            if not rows or fresh == 0 or next_cursor in ("", "no_more") or next_cursor == sub_cursor:
                if next_cursor != "no_more":
                    sub_exhausted = False
                break
            sub_cursor = next_cursor
        else:
            sub_exhausted = False

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "photo_id": target,
        "status": "ok" if roots else "failed",
        "source_basis": "Kuaishou public GraphQL teslaCommentList / teslaSubCommentList",
        "roots_returned": len(roots), "children_returned": len(children),
        "nodes": len(roots) + len(children),
        "root_total_hint": hint,
        "child_hint_sum": sum(v["sub_hint"] for v in roots.values()),
        "root_pagination_exhausted": root_exhausted,
        "child_pagination_exhausted": sub_exhausted,
        "roots": list(roots.values()), "children": list(children.values()),
        "receipts": receipts,
        "complete": False, "authentication": "none", "cookies_read": False,
        "browser_profile_used": False, "captcha_solved": False,
        "limitations": [
            "Service counts are hints and do not prove complete coverage.",
            "Hidden, deleted or login-gated comments are outside the anonymous window.",
            "The public GraphQL schema may change without notice.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "photo_id", "roots_returned",
                                            "children_returned", "nodes", "root_total_hint",
                                            "child_hint_sum", "complete")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photo-id", required=True,
                        help="public Kuaishou short-video/photo id or URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--sub-pages", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=20)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
