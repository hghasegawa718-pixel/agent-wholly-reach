#!/usr/bin/env python3
"""Paginate Douyin public comments across multiple anonymous windows.

Wraps the existing research_douyin_comments.py cursor API (no login/cookies),
merges comments by cid, and stops on has_more=0, missing/repeating cursor,
empty pages, or --max-pages.  Note: cursors are platform hints; windows can
overlap and total_hint may exceed unique retrievable top-level comments.
Replies are not fetched by this wrapper.
"""
from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-douyin-comments-pages-v1"
HERE = Path(__file__).resolve().parent
ONE = HERE / "research_douyin_comments.py"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--count", type=int, default=50, help="per-window count 1-50")
    ap.add_argument("--max-pages", type=int, default=6)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=75, help="per-window timeout seconds")
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    count = max(1, min(50, args.count))
    merged: dict[str, dict[str, Any]] = {}
    pages: list[dict[str, Any]] = []
    cursor: Any = 0
    total_hint = None
    stop_reason = "MAX_PAGES"
    status = "ok"
    for page_no in range(1, max(1, args.max_pages) + 1):
        pdir = out / f"page_{page_no}_cursor_{cursor}"
        pdir.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, "-X", "utf8", str(ONE), "--url", args.url, "--cursor", str(cursor),
               "--count", str(count), "--output-dir", str(pdir), "--timeout", str(args.timeout)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=args.timeout + 40)
            data = json.loads((pdir / "douyin-comments-result.json").read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            stop_reason = f"ERROR:{type(exc).__name__}:{str(exc)[:120]}"
            status = "partial" if merged else "failed"
            break
        cs = data.get("comments") or []
        new = 0
        for c in cs:
            cid = str(c.get("cid") or "")
            if cid and cid not in merged:
                merged[cid] = c; new += 1
        pg = data.get("pagination") or {}
        total_hint = pg.get("total_hint", total_hint)
        nxt = pg.get("cursor")
        pages.append({"page": page_no, "cursor_in": cursor, "status": data.get("status"),
                      "returned": len(cs), "new_unique": new, "total_hint": pg.get("total_hint"),
                      "has_more": pg.get("has_more"), "cursor_next": nxt,
                      "receipt": str(pdir / "douyin-comments-result.json")})
        if data.get("status") != "ok" or not cs:
            stop_reason = f"UPSTREAM_{data.get('status') or 'EMPTY'}"
            status = "partial" if merged else "failed"
            break
        if not pg.get("has_more"):
            stop_reason = "HAS_MORE_FALSE"
            break
        if nxt in (None, "", cursor):
            stop_reason = "CURSOR_NOT_ADVANCING"
            break
        cursor = nxt
    result = {"schema": SCHEMA, "retrieved_at": _now(), "input_url": args.url, "status": status,
              "authentication": "none: existing research_douyin_comments.py anonymous browser bridge",
              "video_id": (pages and None) or None, "count_requested_per_page": count,
              "pages_fetched": len(pages), "total_hint": total_hint, "unique_comments": len(merged),
              "stop_reason": stop_reason, "pages": pages, "comments": list(merged.values()),
              "complete": False,
              "limitations": ["Anonymous public windows via AWR research_douyin_comments.py; no user login or cookies.",
                              "Cursor windows can overlap; unique_comments may be less than total_hint.",
                              "Reply bodies are not included; folded/missing comments may not be retrievable anonymously."]}
    (out / "douyin-comments-pages-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": status, "pages_fetched": len(pages),
                      "unique_comments": len(merged), "total_hint": total_hint, "stop_reason": stop_reason}, ensure_ascii=False))
    return 0 if merged else 2


if __name__ == "__main__":
    raise SystemExit(main())
