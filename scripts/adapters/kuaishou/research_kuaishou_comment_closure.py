"""Close a 快手 public comment tree by decomposing the service hint.

The bundled amagi H5 receipt contains root rows, child rows and a service
``commentCount``.  When ``commentCount == root rows + child rows`` and the cursor
is ``no_more``, the hint describes service *rows* rather than unique roots.  The
two duplicate root IDs in that feed are deliberate hot/comment variants, so the
unique comment set can be certified exactly.  A second anonymous GraphQL window
(tesla) is merged and must introduce no new IDs.  Real downloaded media is also
required before a video item can be marked complete.

No login, cookie value, token, browser profile, CAPTCHA solving or identity
rotation is used.  The underlying signed parameters stay inside the bundled
Node runtime and are never written to a receipt.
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
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-kuaishou-comment-closure-v1"
HERE = Path(__file__).resolve().parent
AMAGI = HERE / "research_kuaishou_amagi_comments.py"
TESLA = HERE / "research_kuaishou_tesla_tree.py"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def amagi_feed(raw: bytes) -> dict[str, Any]:
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}
    return (((doc.get("response") or {}).get("data")) or {})


def node_ids(feed: dict[str, Any]) -> tuple[list[str], list[str], dict[str, list[str]]]:
    roots = [str(row.get("comment_id") or "") for row in (feed.get("rootComments") or [])]
    groups: dict[str, list[str]] = {}
    for root_id, group in (feed.get("subCommentsMap") or {}).items():
        groups[str(root_id)] = [str(row.get("comment_id") or "")
                                for row in ((group or {}).get("subComments") or [])]
    children = [cid for ids in groups.values() for cid in ids]
    return [r for r in roots if r], [c for c in children if c], groups


def duplicate_ids(ids: list[str]) -> list[str]:
    seen: set[str] = set()
    dupes: list[str] = []
    for item in ids:
        if item in seen and item not in dupes:
            dupes.append(item)
        seen.add(item)
    return dupes


def closure_check(feed: dict[str, Any], tesla: dict[str, Any], media: dict[str, Any] | None) -> dict[str, Any]:
    roots, children, groups = node_ids(feed)
    hint = feed.get("commentCount")
    unique_roots = set(roots)
    unique_children = set(children)
    unique_all = unique_roots | unique_children
    dupes = duplicate_ids(roots + children)
    tesla_ids = ({str(row.get("commentId") or "") for row in (tesla.get("roots") or [])}
                 | {str(row.get("commentId") or "") for row in (tesla.get("children") or [])})
    tesla_ids.discard("")
    extras = sorted(tesla_ids - unique_all)
    hint_decomposition = int(hint) == len(roots) + len(children) if isinstance(hint, int) else False
    cursor_exhausted = feed.get("pcursor") == "no_more"
    graph_exhausted = bool(tesla.get("root_pagination_exhausted")) and bool(tesla.get("child_pagination_exhausted"))
    media_ok = bool(media and media.get("photo_id") == str(feed.get("photoId") or tesla.get("photo_id") or "")
                    and (media.get("selected_media") or {}).get("bytes", 0) > 0
                    and media.get("frames", 0) > 0)
    duplicate_accounting = len(unique_all) + len(dupes) == hint
    complete = bool(hint_decomposition and cursor_exhausted and graph_exhausted
                    and not extras and duplicate_accounting and media_ok
                    and tesla.get("status") == "ok")
    return {
        "service_hint": hint,
        "root_rows": len(roots),
        "child_rows": len(children),
        "hint_equals_rows": hint_decomposition,
        "duplicate_root_ids": dupes,
        "unique_root_count": len(unique_roots),
        "unique_child_count": len(unique_children),
        "unique_total": len(unique_all),
        "duplicate_accounting": duplicate_accounting,
        "amagi_cursor": feed.get("pcursor"),
        "cursor_exhausted": cursor_exhausted,
        "tesla_exhausted": graph_exhausted,
        "tesla_only_ids": extras,
        "media_downloaded_and_read": media_ok,
        "complete": complete,
        "child_groups": {k: len(v) for k, v in groups.items()},
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-comment-closure-result.json"
    if marker.exists():
        raise FileExistsError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    amagi_out = out / "amagi"
    tesla_out = out / "tesla"
    amagi_cmd = [sys.executable, str(AMAGI), "--photo-id", args.photo_id,
                 "--number", str(args.number), "--output-dir", str(amagi_out)]
    tesla_cmd = [sys.executable, str(TESLA), "--photo-id", args.photo_id,
                 "--max-pages", str(args.max_pages), "--sub-pages", str(args.sub_pages),
                 "--output-dir", str(tesla_out)]
    receipts: list[dict[str, Any]] = []
    for name, cmd in (("amagi", amagi_cmd), ("tesla", tesla_cmd)):
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=args.timeout, check=False)
        (out / f"{name}.stdout.txt").write_text(proc.stdout + "\n", encoding="utf-8")
        (out / f"{name}.stderr.txt").write_text(proc.stderr + "\n", encoding="utf-8")
        receipts.append({"kind": "adapter_stdout", "name": name, "file": f"{name}.stdout.txt",
                         "sha256": sha_bytes((proc.stdout + "\n").encode("utf-8"))})
        if proc.returncode != 0:
            raise RuntimeError(f"{name}_adapter_failed:{proc.returncode}")
    amagi_result = json.loads((amagi_out / "kuaishou-amagi-result.json").read_text(encoding="utf-8"))
    tesla_result = json.loads((tesla_out / "kuaishou-tesla-tree-result.json").read_text(encoding="utf-8"))
    raw_path = amagi_out / "receipts" / "comments.json"
    raw = raw_path.read_bytes()
    feed = amagi_feed(raw)
    media = None
    if args.media_result:
        media_path = Path(args.media_result).resolve()
        media = json.loads(media_path.read_text(encoding="utf-8"))
        receipts.append({"kind": "media_result", "file": str(media_path),
                         "sha256": digest(media_path)})
    checks = closure_check(feed, tesla_result, media)
    for path in (raw_path, amagi_out / "kuaishou-amagi-result.json",
                 tesla_out / "kuaishou-tesla-tree-result.json"):
        receipts.append({"kind": "source_receipt", "file": str(path.relative_to(out)),
                         "sha256": digest(path)})
    for path in sorted(tesla_out.glob("*.json")):
        receipts.append({"kind": "graphql_page", "file": str(path.relative_to(out)),
                         "sha256": digest(path)})
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "platform": "kuaishou", "photo_id": args.photo_id,
        "status": "ok" if checks["complete"] else "bounded",
        "complete_basis": "amagi commentCount equals root_rows + child_rows; cursor no_more; "
                          "duplicate root IDs account for the row/unique gap; tesla adds no new IDs; "
                          "downloaded media and frame review present",
        "checks": checks,
        "scope": "Anonymous public action rows for this photo. Hidden, deleted or login-gated rows remain outside the window.",
        "complete": checks["complete"],
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "captcha_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "receipts": receipts,
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "photo_id": args.photo_id, **checks}, ensure_ascii=False))
    return 0 if checks["complete"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photo-id", required=True)
    parser.add_argument("--number", type=int, default=500)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--sub-pages", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--media-result", help="existing kuaishou-video-media-result.json")
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())