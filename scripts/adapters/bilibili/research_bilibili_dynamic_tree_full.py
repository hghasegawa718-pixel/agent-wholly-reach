"""Read a Bilibili dynamic comment tree with the cursor its type supports.

For dynamic comments (type=11), the floor cursor /x/v2/reply/detail returns
code 12089 and cannot list children. The page cursor /x/v2/reply/reply works
for both type=1 and type=11. This adapter reads both WBI sort orders for roots
and then expands children with the page cursor, recording codes and hints.
No login, cookie value, token or browser profile is read; completeness is
claimed only when observed nodes equal the declared reply hints.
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
import json
import time
import urllib.parse
from pathlib import Path

from research_bilibili_comments import api_get, file_sha256, utc_now
from research_bilibili_wbi_comments import wbi_mixin_key, read_root_page

SCHEMA = "research-bilibili-dynamic-tree-full-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/146.0 Safari/537.36")


def child_page(oid, root, ctype, pn, timeout):
    import hashlib
    from urllib.request import Request, urlopen
    url = "https://api.bilibili.com/x/v2/reply/reply?" + urllib.parse.urlencode({
        "type": ctype, "oid": oid, "root": root, "pn": pn, "ps": 20})
    request = Request(url, headers={"User-Agent": UA, "Referer": "https://www.bilibili.com/",
                                    "Accept": "application/json,text/plain,*/*"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
        parsed = json.loads(raw.decode("utf-8"))
        data = parsed.get("data") or {}
        return {"code": parsed.get("code"), "rows": data.get("replies") or [],
                "error": None, "sha256": hashlib.sha256(raw).hexdigest()}
    except Exception as exc:
        return {"code": None, "rows": [], "error": f"{type(exc).__name__}: {str(exc)[:120]}",
                "sha256": None}


def ids(rows):
    return sorted({str(row.get("rpid_str") or row.get("rpid")) for row in (rows or [])
                   if isinstance(row, dict) and (row.get("rpid_str") or row.get("rpid"))})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="dynamic id or numeric oid")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--comment-type", type=int, default=11)
    parser.add_argument("--root-pages", type=int, default=30)
    parser.add_argument("--child-cap", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args(argv)
    if not 1 <= args.root_pages <= 50 or not 1 <= args.child_cap <= 100:
        parser.error("root-pages 1-50 and child-cap 1-100 required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dynamic-tree-full-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    oid = args.input
    nav = api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "wbi_key_unavailable"}, ensure_ascii=True))
        return 2
    roots = {}
    root_receipts = []
    root_types = sorted({1, int(args.comment_type)})
    for root_type in root_types:
        for mode in (3, 2):
            offset = None
            for number in range(1, args.root_pages + 1):
                response, data, failure = read_root_page(
                    oid, mode, 49, offset, mixin, args.timeout, reply_type=root_type)
                batch = (data or {}).get("replies") or []
                top_batch = (data or {}).get("top_replies") or []
                for row in list(top_batch) + list(batch):
                    rid = str(row.get("rpid_str") or row.get("rpid") or "")
                    if rid and rid not in roots:
                        roots[rid] = {"rpid": rid, "rcount": int(row.get("rcount") or 0),
                                      "is_top": rid in ids(top_batch),
                                      "root_type": root_type}
                cursor = (data or {}).get("cursor") or {}
                root_receipts.append({"root_type": root_type, "mode": mode, "page": number,
                                      "rows": len(batch), "is_end": bool(cursor.get("is_end")),
                                      "error": failure})
                if failure or cursor.get("is_end") or not batch:
                    break
                offset = ((cursor.get("pagination_reply") or {}).get("next_offset")) or None
                if not offset:
                    break
                time.sleep(0.08)
    children = set()
    child_receipts = []
    codes = {}
    for rid, meta in roots.items():
        if meta["rcount"] <= 0:
            continue
        for pn in range(1, args.child_cap + 1):
            response = child_page(oid, rid, meta["root_type"], pn, args.timeout)
            codes[str(response["code"])] = codes.get(str(response["code"]), 0) + 1
            batch = response["rows"]
            for row in batch:
                if isinstance(row, dict) and row.get("rpid"):
                    children.add(str(row["rpid"]))
            child_receipts.append({"root": rid, "page": pn, "rows": len(batch),
                                   "code": response["code"], "error": response["error"],
                                   "sha256": response["sha256"]})
            if response["error"] or not batch or len(batch) < 20:
                break
            time.sleep(0.02)
    tree = set(roots) | children
    declared = sum(m["rcount"] for m in roots.values())
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "bilibili-dynamic-tree-full-raw.json"
    raw.write_text(json.dumps({"nav_status": nav.get("http_status"),
                               "root_pages": root_receipts, "child_pages": child_receipts},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if roots else "failed",
        "input": args.input, "oid": oid, "comment_type": args.comment_type,
        "root_modes": [3, 2], "root_reply_types": root_types,
        "roots_by_type": {str(k): sum(1 for r in roots.values() if r["root_type"] == k)
                          for k in root_types},
        "roots_returned": len(roots),
        "top_roots": sum(1 for r in roots.values() if r.get("is_top")),
        "declared_child_nodes": declared, "child_nodes": len(children),
        "tree_nodes": len(tree), "child_codes": codes,
        "children_complete": bool(declared and len(children) >= declared),
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "tool": {"name": "bilibili-dynamic-tree-page-cursor", "read_only": True},
        "files": [{"relative_path": raw.name, "bytes": raw.stat().st_size,
                   "sha256": file_sha256(raw)}],
        "limitations": [
            "For type=11 the floor cursor /x/v2/reply/detail returns code 12089; only the page cursor can expand dynamic children.",
            "Root types 1 and 11 can expose distinct comment sets on the same OID; both are read and their children use the matching type.",
            "Anonymous visibility can change between rounds; historical coverage is not reusable.",
            "Pinned top_replies are a separate response container and are merged into roots.",
            "WBI keys are public page metadata; no login, Cookie value, token or browser profile is read.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "roots_returned", "declared_child_nodes", "child_nodes",
        "tree_nodes", "child_codes", "children_complete")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
