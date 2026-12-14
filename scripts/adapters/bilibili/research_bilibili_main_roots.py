"""Read public Bilibili video comments through the non-WBI main endpoint.

The current bilibili-API-collect doc marks /x/v2/reply/main deprecated in
favour of the WBI variant, but the public non-WBI endpoint still answers for
some videos and exposes a different root set. This adapter unions several sort
modes and reads each root's child page, keeping raw responses and SHA-256.
No login, cookie value, token or browser profile is read. All results remain
complete=false: hidden/deleted comments and deeper chains are not proven.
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
import time
from pathlib import Path
from urllib.parse import urlencode
import requests


SCHEMA = "research-bilibili-main-roots-v1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
SESSION = requests.Session()
ROOT_API = "https://api.bilibili.com/x/v2/reply/main"
CHILD_API = "https://api.bilibili.com/x/v2/reply/reply"


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch_json(url, timeout, retries, referer):
    last = ""
    status = None
    raw = b""
    for attempt in range(max(1, retries + 1)):
        try:
            response = SESSION.get(url, timeout=timeout, headers={
                "User-Agent": UA, "Referer": referer,
                "Accept": "application/json,text/plain,*/*"})
            status = response.status_code
            raw = response.content[:5_000_001]
        except Exception as exc:
            last = type(exc).__name__
            raw = b""
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, AttributeError):
            payload = {}
        if isinstance(payload, dict) and str(payload.get("code")) == "0":
            return {"status": status}, payload, raw
        last = str(payload.get("code")) if payload else last
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))
    return {"status": status}, {"code": last}, raw


def save_raw(out, name, raw):
    path = out / name
    path.write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def run(args):
    aid = str(getattr(args, "oid", None) or args.aid or "").strip()
    target_type = int(getattr(args, "type", 1))
    if not aid.isdigit():
        raise ValueError("numeric_aid_required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-main-roots-result.json"
    if marker.exists():
        raise ValueError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    referer = f"https://www.bilibili.com/video/av{aid}/"

    roots = {}
    mode_stats = {}
    receipts = []
    modes = [int(x) for x in args.modes.split(",") if x.strip()]
    for mode in modes:
        next_cursor = 0
        local = set()
        for page in range(1, args.max_pages + 1):
            url = ROOT_API + "?" + urlencode({"type": target_type, "oid": aid, "mode": mode,
                                              "next": next_cursor, "ps": 20})
            response, payload, raw = fetch_json(url, args.timeout, args.retries, referer)
            receipt = save_raw(out, f"roots-mode{mode}-p{page}.json", raw)
            receipt.update({"kind": "roots", "mode": mode, "page": page, "url": url,
                            "http_status": response.get("status"), "code": payload.get("code")})
            receipts.append(receipt)
            data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            rows = root_container_rows(data)
            fresh = 0
            for row in rows:
                rid = str(row.get("rpid") or "")
                if rid and rid not in local:
                    local.add(rid)
                    fresh += 1
                    if rid not in roots:
                        roots[rid] = {"rpid": rid, "rcount": int(row.get("rcount") or 0),
                                      "message": (row.get("content") or {}).get("message", "")[:200],
                                      "mode_first_seen": mode}
            cursor = data.get("cursor") if isinstance(data.get("cursor"), dict) else {}
            next_value = cursor.get("next")
            stop = not rows or bool(cursor.get("is_end")) or not next_value or int(next_value) == next_cursor
            if stop:
                break
            next_cursor = int(next_value)
        mode_stats[str(mode)] = {"pages": len([r for r in receipts if r["kind"] == "roots" and r["mode"] == mode]),
                                 "unique_roots": len(local)}

    children = {}
    child_codes = {}
    for rid, info in roots.items():
        if info["rcount"] <= 0:
            continue
        for page in range(1, args.child_pages + 1):
            url = CHILD_API + "?" + urlencode({"type": target_type, "oid": aid, "root": rid,
                                               "ps": 20, "pn": page})
            response, payload, raw = fetch_json(url, args.timeout, 0, referer)
            receipt = save_raw(out, f"child-{rid}-p{page}.json", raw)
            code = str(payload.get("code"))
            child_codes[code] = child_codes.get(code, 0) + 1
            receipt.update({"kind": "children", "root": rid, "page": page, "url": url,
                            "http_status": response.get("status"), "code": payload.get("code")})
            receipts.append(receipt)
            data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            rows = data.get("replies") or []
            fresh = 0
            for row in rows:
                cid = str(row.get("rpid") or "")
                if cid and cid not in children:
                    children[cid] = {"rpid": cid, "root": rid,
                                     "message": (row.get("content") or {}).get("message", "")[:200]}
                    fresh += 1
            if not rows or fresh == 0 or len(rows) < 20:
                break

    hint = None
    for receipt in receipts:
        if receipt["kind"] == "roots":
            path = out / receipt["file"]
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                data = payload.get("data") or {}
                hint = (data.get("cursor") or {}).get("all_count") or hint
            except (ValueError, OSError):
                pass
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "aid": aid, "target_type": target_type,
        "source_basis": "https://github.com/Jk969/bilibili-API-collect/blob/HEAD/docs/comment/list.md",
        "status": "ok" if roots else "failed",
        "modes": modes, "mode_stats": mode_stats,
        "roots_returned": len(roots), "children_returned": len(children),
        "nodes": len(roots) + len(children), "comment_total_hint": hint,
        "child_codes": child_codes, "receipts": receipts,
        "complete": False, "authentication": "none", "cookies_read": False,
        "limitations": [
            "Non-WBI main endpoint is documented as deprecated and may stop answering.",
            "Hidden/deleted comments and deeper reply-to-reply chains are not proven.",
            "Service total counts are hints and do not prove a complete tree.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("schema", "status", "aid", "target_type", "roots_returned",
                                                   "children_returned", "nodes", "comment_total_hint")},
                     ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def root_container_rows(data):
    """Merge public root containers; pinned roots are not in replies pagination."""
    rows = []
    for key in ("replies", "top_replies", "top", "hots"):
        value = (data or {}).get(key) or []
        rows.extend(value if isinstance(value, list) else [value])
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aid", help="numeric B站 video aid (oid)")
    parser.add_argument("--oid", help="explicit comment oid, overrides --aid")
    parser.add_argument("--type", type=int, default=1, choices=(1, 11, 12),
                        help="comment target type: 1 video/dynamic AV, 11图文动态, 12专栏")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--modes", default="0,2,3")
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--child-pages", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--retries", type=int, default=1)
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
