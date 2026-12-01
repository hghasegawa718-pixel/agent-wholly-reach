"""Certify the anonymous public boundary of one Bilibili video comment corpus.

Four public root sorts, both reply child cursors, embedded root-page replies,
the legacy reply endpoint and the reply count endpoint are read anonymously.
The adapter never reads user cookies, tokens or browser profiles and never
solves challenges. The result is a verified boundary, never a claim of full
coverage when the public hint still exceeds the enumerable node set.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as bw  # noqa: E402
import research_bilibili_dual_cursor_tree as dct  # noqa: E402

SCHEMA = "research-bilibili-anonymous-comment-boundary-v1"


def sha(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def root_pages(aid: str, mixin: str, pages: int, size: int, timeout: int, out: Path):
    by_mode: dict[int, set[str]] = {}
    roots: dict[str, int] = {}
    embedded: set[str] = set()
    receipts: list[dict[str, Any]] = []
    flags = {"folder_true": 0, "invisible": 0, "folded": 0, "nonzero_state": 0}
    for mode in (0, 1, 2, 3):
        ids: set[str] = set()
        offset = None
        for page in range(1, pages + 1):
            response, data, failure = bw.read_root_page(aid, mode, size, offset, mixin, timeout)
            raw = response.get("json") or {}
            name = f"root-m{mode}-p{page}.json"
            (out / name).write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            receipts.append({"kind": "root", "mode": mode, "page": page,
                             "sha256": sha(raw), "failure": failure})
            cursor = (data or {}).get("cursor") or {}
            rows = (data or {}).get("replies") or []
            for row in rows + ((data or {}).get("top_replies") or []):
                rid = str(row.get("rpid_str") or row.get("rpid") or "")
                if not rid:
                    continue
                ids.add(rid)
                roots[rid] = int(row.get("rcount") or 0)
                folder = row.get("folder") or {}
                flags["folder_true"] += bool(folder.get("is_folded"))
                flags["folded"] += bool(folder.get("has_folded"))
                flags["invisible"] += bool(row.get("invisible"))
                flags["nonzero_state"] += int(str(row.get("state")) != "0")
                for sub in row.get("replies") or []:
                    sid = str(sub.get("rpid_str") or sub.get("rpid") or "")
                    if sid:
                        embedded.add(sid)
            if failure or cursor.get("is_end") or not rows:
                break
            offset = ((cursor.get("pagination_reply") or {}).get("next_offset")) or None
            if not offset:
                break
            time.sleep(0.05)
        by_mode[mode] = ids
    return roots, embedded, by_mode, flags, receipts


def boundary_check(hint: int, roots: dict[str, int], embedded: set[str],
                   modes: dict[int, set[str]], children: set[str],
                   legacy_new: set[str], flags: dict[str, int]) -> dict[str, Any]:
    union = set(roots) | embedded | children
    identical = len({frozenset(v) for v in modes.values()}) == 1
    return {
        "public_hint": hint,
        "root_count": len(roots),
        "declared_child_hint": sum(roots.values()),
        "child_cursor_nodes": len(children),
        "embedded_reply_nodes": len(embedded),
        "embedded_only_nodes": len(embedded - children),
        "enumerable_nodes": len(union),
        "missing_vs_hint": max(0, hint - len(union)),
        "all_root_sorts_identical": identical,
        "root_counts_by_sort": {str(k): len(v) for k, v in modes.items()},
        "legacy_only_ids": sorted(legacy_new),
        "fold_or_invisible_flags": flags,
        "boundary_confirmed": bool(identical and not legacy_new
                                   and flags["folded"] == 0 and flags["folder_true"] == 0
                                   and flags["invisible"] == 0 and flags["nonzero_state"] == 0
                                   and embed_contained(embedded, children)),
        "complete": False,
    }


def embed_contained(embedded: set[str], children: set[str]) -> bool:
    return not (embedded - children)


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-anonymous-comment-boundary-result.json"
    if marker.exists():
        raise FileExistsError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    view = bc.api_get("https://api.bilibili.com/x/web-interface/view?aid=" + args.aid, args.timeout)
    info = (view.get("json") or {}).get("data") or {}
    hint = int((info.get("stat") or {}).get("reply") or 0)
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = bw.wbi_mixin_key(nav.get("json"))
    if not info or not mixin:
        raise RuntimeError("public_view_or_wbi_key_unavailable")
    roots, embedded, modes, flags, receipts = root_pages(
        args.aid, mixin, args.root_pages, args.page_size, args.timeout, out)
    plain = dct.fresh_plain_session()
    visitor, jar = dct.fresh_visitor_session(args.timeout)
    children: set[str] = set()
    child_receipts: list[dict[str, Any]] = []
    for rid, count in roots.items():
        if count <= 0:
            continue
        floor, fr = dct.read_children(plain, args.aid, rid, "floor", args.child_cap,
                                      args.timeout, args.child_delay)
        page, pr = dct.read_children(visitor, args.aid, rid, "page", args.child_cap,
                                     args.timeout, args.child_delay)
        children |= floor | page
        child_receipts.extend(fr)
        child_receipts.extend(pr)
    legacy_ids: set[str] = set()
    for sort in (0, 1, 2):
        for pn in range(1, args.legacy_pages + 1):
            url = ("https://api.bilibili.com/x/v2/reply?" + urllib.parse.urlencode(
                {"type": 1, "oid": args.aid, "pn": pn, "ps": 20, "sort": sort}))
            response = bc.api_get(url, args.timeout)
            raw = response.get("json") or {}
            name = f"legacy-s{sort}-p{pn}.json"
            (out / name).write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            receipts.append({"kind": "legacy", "sort": sort, "page": pn,
                             "sha256": sha(raw), "failure": response.get("error")})
            rows = ((raw.get("data") or {}).get("replies") or []) + ((raw.get("data") or {}).get("hots") or [])
            fresh = 0
            for row in rows:
                rid = str(row.get("rpid_str") or row.get("rpid") or "")
                if rid and rid not in legacy_ids:
                    legacy_ids.add(rid)
                    fresh += 1
            if not rows or fresh == 0:
                break
    legacy_new = legacy_ids - (set(roots) | embedded | children)
    checks = boundary_check(hint, roots, embedded, modes, children, legacy_new, flags)
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "aid": args.aid, "status": "ok" if checks["boundary_confirmed"] else "partial",
        "checks": checks,
        "scope": "Anonymous public windows only. Deleted, hidden and login-gated rows cannot be enumerated.",
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "visitor_cookie_names_only": sorted(c.name for c in jar),
        "receipts": receipts,
        "child_receipt_count": len(child_receipts),
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "aid": args.aid, **checks}, ensure_ascii=False))
    return 0 if checks["boundary_confirmed"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aid", required=True)
    parser.add_argument("--root-pages", type=int, default=20)
    parser.add_argument("--page-size", type=int, default=49)
    parser.add_argument("--child-cap", type=int, default=200)
    parser.add_argument("--child-delay", type=float, default=0.01)
    parser.add_argument("--legacy-pages", type=int, default=25)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())