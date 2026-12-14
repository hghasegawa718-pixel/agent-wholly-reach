"""Resolve a B站 dynamic/opus id to its real comment oid and read public comments.

The opus HTML may show a verification page, but the public web-dynamic detail
endpoint returns the underlying comment_id_str and comment_type without login.
Feeding that oid to the public reply endpoint opens the normal anonymous cursor
window. This adapter keeps raw pages with SHA-256, follows the public cursor and
never reads cookies, tokens or browser profile. Results stay complete=false.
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


import argparse, datetime, hashlib, json, re
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SCHEMA = "research-bilibili-dynamic-oid-comments-v1"
DETAIL = "https://api.bilibili.com/x/polymer/web-dynamic/v1/detail"
REPLY = "https://api.bilibili.com/x/v2/reply/main"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def did(value: str) -> str:
    match = re.search(r"(?:opus/|dynamic/)(\d+)", value)
    return match.group(1) if match else (value.strip() if value.strip().isdigit() else "")


def get(url: str, timeout: int) -> tuple[dict[str, Any], bytes]:
    raw = urlopen(Request(url, headers=HEADERS), timeout=timeout).read()
    return json.loads(raw.decode("utf-8", "replace")), raw


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    marker = out / "bilibili-dynamic-oid-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    ident = did(args.dynamic_id)
    if not ident:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "invalid_dynamic_id"}))
        return 2
    detail_url = DETAIL + "?" + urlencode({"timezone_offset": -480, "id": ident})
    detail, raw_detail = get(detail_url, args.timeout)
    (out / "detail.json").write_bytes(raw_detail)
    item = ((detail.get("data") or {}).get("item") or {})
    basic = item.get("modules", {}).get("module_dynamic", {}) if item else {}
    oid = str(item.get("comment_id_str") or (item.get("basic") or {}).get("comment_id_str") or "")
    ctype = (item.get("comment_type") or (item.get("basic") or {}).get("comment_type") or 1)
    if not oid:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "comment_oid_not_resolved",
                          "detail_code": detail.get("code")}))
        return 2
    receipts: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    hint: int | None = None
    for mode in args.modes:
        cursor = 0
        for page in range(args.max_pages):
            url = REPLY + "?" + urlencode({"type": ctype, "oid": oid, "mode": mode,
                                            "next": cursor, "ps": 20})
            try:
                data, raw = get(url, args.timeout)
            except Exception as exc:
                receipts.append({"mode": mode, "page": page, "status": "failed",
                                 "error": type(exc).__name__})
                break
            (out / f"replies-m{mode}-p{page}.json").write_bytes(raw)
            payload = data.get("data") or {}
            batch = payload.get("replies") or []
            c = payload.get("cursor") or {}
            if isinstance(c.get("all_count"), int):
                hint = c["all_count"]
            for row in batch:
                key = str(row.get("rpid") or row.get("id") or "")
                if key and key not in seen:
                    seen.add(key)
                    rows.append({"id": key, "mode": mode, "author": (row.get("member") or {}).get("uname"),
                                 "text": (row.get("content") or {}).get("message"),
                                 "like_count": row.get("like"), "root": row.get("root")})
            receipts.append({"mode": mode, "page": page, "status": "ok", "rows": len(batch),
                             "http_sha256": hashlib.sha256(raw).hexdigest(),
                             "is_end": c.get("is_end"), "next": c.get("next")})
            nxt = c.get("next")
            if c.get("is_end") or not isinstance(nxt, int) or nxt == cursor or not batch:
                break
            cursor = nxt
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok" if rows else "failed",
        "dynamic_id": ident, "resolved_oid": oid, "comment_type": ctype,
        "detail_url": detail_url, "detail_sha256": hashlib.sha256(raw_detail).hexdigest(),
        "comment_count_hint": hint, "unique_comments": len(rows),
        "modes": args.modes, "receipts": receipts, "comments": rows,
        "complete": False, "authentication": "none", "cookies_read": False,
        "limitations": [
            "The detail endpoint exposes a comment oid, not a complete comment tree.",
            "Cursor windows are bounded and platform counts are hints only.",
            "No login, cookie, token or browser profile is read; verification pages are not bypassed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "resolved_oid", "comment_type",
                                            "comment_count_hint", "unique_comments", "complete")},
                     ensure_ascii=True))
    return 0 if rows else 2


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dynamic-id", required=True, help="B站 dynamic id or opus URL")
    p.add_argument("--modes", default="2,3")
    p.add_argument("--max-pages", type=int, default=20)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--timeout", type=int, default=25)
    args = p.parse_args(argv)
    args.modes = [int(x) for x in args.modes.split(",") if x.strip()]
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
