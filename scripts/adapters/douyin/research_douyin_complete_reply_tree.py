"""Rebuild complete Douyin reply trees from the public v2 web reply endpoint.

The v2 endpoint returns the whole nested subtree for a root comment in one
anonymous response: each row carries reply_to_reply_id pointing at its parent
inside the same subtree, and comment_reply_total states the root's total
replies. Earlier adapters treated a child cid as a new root and concluded only
one level was readable; that was a misreading of the response shape.

This adapter reads a bounded set of root comments, fetches each root's subtree
through the already packaged keyless signer, reconstructs parent/child edges,
and checks per-root coverage against comment_reply_total. No login, user
cookie, token or browser profile; no captcha bypass, identity rotation or
automatic retry. Synthetic visitor fields are redacted from saved results.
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
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_douyin_abogus as ab  # noqa: E402
from research_douyin_child_replies_sfkj import (  # noqa: E402
    SIGNER, ENDPOINT, build_signed_url, redact_url,
)

SCHEMA = "research-douyin-complete-reply-tree-v1"
ROOT_RE = re.compile(r"^\d{8,25}$")


def sha(raw: bytes | str) -> str:
    value = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(value).hexdigest()


def read_roots(output: Path, video_id: str, roots: list[str],
               timeout: int) -> dict[str, Any]:
    """Read one bounded anonymous root-comment window with the packaged adapter."""
    import subprocess
    root_dir = output / "root-window"
    root_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(HERE / "research_douyin_comments.py"),
        "--url", video_id, "--output-dir", str(root_dir),
        "--count", "50", "--timeout", str(timeout),
    ]
    completed = subprocess.run(command, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout + 240)
    result_path = root_dir / "douyin-comments-result.json"
    if not result_path.is_file():
        raise RuntimeError("root_window_missing:" + (completed.stderr or "")[:300])
    return json.loads(result_path.read_text(encoding="utf-8"))


def fetch_subtree(video_id: str, root_id: str, out: Path,
                  timeout: int) -> dict[str, Any]:
    sub = out / ("root-" + root_id)
    sub.mkdir(parents=True, exist_ok=True)
    signed = build_signed_url(video_id, root_id, 0, 50, timeout, sub)
    got = ab.fetch_signed({"subtree": signed["url"]}, video_id,
                          timeout=timeout + 180)
    (sub / "browser-fetch.json").write_text(
        json.dumps(got, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    raw = got.get("subtree") or {}
    return {
        "root_id": root_id,
        "signer_sha256": signed["sha256"],
        "signed_url_redacted": redact_url(signed["url"]),
        "http_status": raw.get("status"),
        "service_status_code": raw.get("status_code"),
        "hint": raw.get("total"),
        "has_more": raw.get("has_more"),
        "rows": [row for row in (raw.get("comments") or [])
                 if isinstance(row, dict) and row.get("cid")],
        "receipt": {"file": "browser-fetch.json",
                    "sha256": sha((sub / "browser-fetch.json").read_bytes())},
    }


def build_tree(root_id: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        cid = str(row.get("cid"))
        parent = str(row.get("reply_to_reply_id") or "0")
        if parent == "0" or parent == root_id:
            parent = root_id
        by_id[cid] = {
            "cid": cid,
            "parent": parent,
            "text": row.get("text"),
            "nickname": (row.get("user") or {}).get("nickname")
            if isinstance(row.get("user"), dict) else None,
            "create_time": row.get("create_time"),
            "digg_count": row.get("digg_count"),
            "child_hint": row.get("comment_reply_total"),
        }

    def depth(cid: str) -> int:
        seen: set[str] = set()
        level = 0
        current = cid
        while current in by_id and current != root_id and current not in seen:
            seen.add(current)
            current = str(by_id[current]["parent"])
            level += 1
        return level

    nodes = list(by_id.values())
    for node in nodes:
        node["depth"] = depth(node["cid"])
    linked = sum(1 for node in nodes
                 if node["parent"] in by_id or node["parent"] == root_id)
    return {
        "root_id": root_id,
        "nodes": nodes,
        "node_count": len(nodes),
        "max_depth": max((node["depth"] for node in nodes), default=0),
        "linked_nodes": linked,
        "orphan_nodes": len(nodes) - linked,
    }


def run(args: argparse.Namespace) -> int:
    if not ROOT_RE.fullmatch(args.video_id):
        raise SystemExit("numeric_video_id_required")
    out = Path(args.output_dir).resolve()
    marker = out / "douyin-complete-reply-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    window = read_roots(out, args.video_id, [], args.timeout)
    candidates = []
    for row in window.get("comments") or []:
        cid = str(row.get("cid") or "")
        total = int(row.get("reply_count") or 0)
        if ROOT_RE.fullmatch(cid) and total > 0:
            candidates.append((cid, total))
    candidates.sort(key=lambda pair: -pair[1])
    selected = [cid for cid, _ in candidates[:args.max_roots]]
    if not selected:
        raise RuntimeError("no_root_with_replies_in_window")

    subtrees = []
    for root_id in selected:
        fetched = fetch_subtree(args.video_id, root_id, out, args.timeout)
        tree = build_tree(root_id, fetched.pop("rows"))
        hint = int(fetched.get("hint") or 0)
        fetched["tree"] = tree
        fetched["covered"] = tree["node_count"] >= hint if hint else None
        subtrees.append(fetched)

    totals = [int(s["hint"] or 0) for s in subtrees]
    nodes = [s["tree"]["node_count"] for s in subtrees]
    result = {
        "schema": SCHEMA,
        "status": "ok",
        "collected_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": args.video_id,
        "endpoint": ENDPOINT,
        "signer": SIGNER,
        "root_window": {
            "total_hint": window.get("total_hint"),
            "returned": len(window.get("comments") or []),
            "roots_with_replies": len(candidates),
            "selected": selected,
            "receipt": {"file": "root-window/douyin-comments-result.json",
                        "sha256": sha((out / "root-window/douyin-comments-result.json").read_bytes())},
        },
        "subtrees": subtrees,
        "summary": {
            "roots_fetched": len(subtrees),
            "hinted_replies": sum(totals),
            "nodes_rebuilt": sum(nodes),
            "roots_fully_covered": sum(1 for s in subtrees if s["covered"]),
            "max_depth": max((s["tree"]["max_depth"] for s in subtrees), default=0),
            "orphan_nodes": sum(s["tree"]["orphan_nodes"] for s in subtrees),
        },
        "complete": all(s["covered"] for s in subtrees if s["covered"] is not None)
        and bool(subtrees),
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_used": False,
        "challenge_bypass": False,
        "identity_rotation": False,
        "automatic_retries": 0,
        "limitations": [
            "Only root comments in one bounded anonymous window are selected.",
            "Per-root coverage is checked against the endpoint hint, not a platform-wide total.",
            "Third-party keyless signer is external infrastructure, not an official Douyin API.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": "ok", "file": marker.name,
        "sha256": sha(marker.read_bytes()),
        "summary": result["summary"], "complete": result["complete"],
    }, ensure_ascii=True))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-roots", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=45)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())