#!/usr/bin/env python3
"""Weibo deep comments using the user's own session (authorized completion).

Anonymous Weibo converges at ~11,013 root comments and then returns
``ok=-100 NEED_LOGIN``; four ``max_id_type`` families, 144 parameter
combinations and five session recasts all add zero.  The remaining comments are
a site-level login wall, not a parameter mistake.

This adapter is the authorized way past that wall: the user supplies their own
``SUB``/``SUBP`` cookie through ``agent-wholly-reach auth set weibo``, the CLI
injects it as ``AWR_SESSION_COOKIE``, and this script pages the mobile comment
endpoint until the server stops advancing or the page budget ends.

Every receipt is ``authorized=true`` and must never be counted as anonymous
coverage.  Cookie values are never written to disk.

Endpoints used (mobile web, JSON):
  https://m.weibo.cn/comments/hotflow?id=<mid>&mid=<mid>&max_id=<cursor>&max_id_type=<0|1>
  https://m.weibo.cn/comments/buildComments?...&max_id=<cursor>&count=20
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
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_json(url: str, cookie: str, timeout: int) -> tuple[int, dict | None, bytes]:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": "https://m.weibo.cn/",
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/plain, */*",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        return exc.code, None, (exc.read() if hasattr(exc, "read") else b"")
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, None, b""
    try:
        return status, json.loads(body.decode("utf-8", "replace")), body
    except json.JSONDecodeError:
        return status, None, body


def flatten(payload: dict) -> list[dict]:
    data = payload.get("data") or {}
    rows: list[dict] = []

    def walk(items, parent=None):
        for item in items or []:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("id") or item.get("idstr") or "")
            rows.append({
                "id": cid, "parent_id": parent,
                "author": (item.get("user") or {}).get("screen_name", ""),
                "text": item.get("text", "")[:2000],
                "like_count": item.get("like_count") or item.get("like_counts"),
                "created_at": item.get("created_at"),
                "total_number": item.get("total_number"),
            })
            walk(item.get("comments") or [], cid)

    walk(data.get("data") or data.get("comments") or [])
    return rows


def run(args) -> int:
    cookie = os.environ.get("AWR_SESSION_COOKIE", "")
    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "schema": "research-weibo-session-deep-v1",
        "retrieved_at": now(),
        "authorized": True,
        "platform": "weibo",
        "post_id": args.post_id,
        "anchor": args.anchor,
        "endpoint_family": args.family,
        "items": [],
        "pages": [],
        "files": [],
        "limitations": [
            "Uses the user's own Weibo session; authorized completion, not anonymous coverage.",
            "Hidden, deleted and paid content stays out of scope even with a session.",
            "Server cursors are kept in memory; only counts are written to the receipt.",
        ],
        "complete": False,
        "boundary_confirmed": False,
    }
    if not cookie:
        receipt["status"] = "need_authorization"
        receipt["error"] = {"code": "NEED_AUTHORIZATION",
                            "hint": "run `agent-wholly-reach auth set weibo --cookie \"SUB=...; SUBP=...\"`"}
        _save(out, receipt)
        return _emit(receipt, 2)

    cursor = args.anchor or "0"
    seen: set[str] = set()
    stagnant = 0
    hint = None
    for page in range(args.pages):
        if args.family == "build":
            params = {"is_reply_batch": "1", "id": args.post_id, "mid": args.post_id,
                      "max_id": cursor, "count": str(args.count), "is_reply": "0"}
            url = "https://m.weibo.cn/comments/buildComments?" + urllib.parse.urlencode(params)
        else:
            params = {"id": args.post_id, "mid": args.post_id, "max_id": cursor,
                      "max_id_type": str(args.max_id_type)}
            url = "https://m.weibo.cn/comments/hotflow?" + urllib.parse.urlencode(params)
        status, payload, body = get_json(url, cookie, args.timeout)
        raw = f"page-{page:04d}.json"
        (out / raw).write_bytes(body)
        receipt["files"].append({"relative_path": raw, "bytes": len(body), "sha256": sha256(body)})
        if payload is None:
            receipt["pages"].append({"page": page, "http": status, "rows": 0, "stop": "not_json_or_transport"})
            break
        if payload.get("ok") == -100 or "login" in str(payload.get("msg", "")).lower():
            receipt["pages"].append({"page": page, "http": status, "rows": 0,
                                     "stop": "SESSION_REJECTED", "msg": payload.get("msg")})
            receipt["error"] = {"code": "SESSION_INVALID", "hint": "session expired or not authorised"}
            break
        rows = flatten(payload)
        new = [r for r in rows if r["id"] and r["id"] not in seen]
        for row in new:
            seen.add(row["id"])
        data = payload.get("data") or {}
        if hint is None:
            for row in rows:
                if row.get("total_number"):
                    hint = row["total_number"]
                    break
        next_cursor = str(data.get("max_id") or data.get("max_id_str") or "")
        receipt["pages"].append({"page": page, "http": status, "rows": len(new),
                                 "total_rows": len(rows), "next_cursor_present": bool(next_cursor),
                                 "cursor_family": receipt.get("endpoint_family")})
        receipt["items"].extend(new)
        if not new:
            stagnant += 1
            if stagnant >= args.stall_limit:
                break
        else:
            stagnant = 0
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
        time.sleep(args.pause_seconds)

    receipt["status"] = "ok" if receipt["items"] else "empty"
    receipt["coverage"] = {"unique_nodes": len(seen), "total_hint": hint}
    receipt["complete"] = bool(hint and len(seen) >= int(hint))
    _save(out, receipt)
    return _emit(receipt, 0 if receipt["items"] else 2)


def _save(out: Path, receipt: dict) -> None:
    path = out / "result.json"
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "comments.json").write_text(
        json.dumps(receipt["items"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt.setdefault("files", []).append({"relative_path": "result.json",
                                            "bytes": path.stat().st_size,
                                            "sha256": sha256(path.read_bytes())})


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Weibo deep comments with the user's own session.")
    p.add_argument("--post-id", required=True)
    p.add_argument("--anchor", default=None, help="resume cursor (max_id)")
    p.add_argument("--family", choices=("hotflow", "build"), default="hotflow")
    p.add_argument("--max-id-type", choices=("0", "1"), default="1")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--pages", type=int, default=200)
    p.add_argument("--stall-limit", type=int, default=3)
    p.add_argument("--pause-seconds", type=float, default=0.3)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
