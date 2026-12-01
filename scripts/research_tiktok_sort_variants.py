"""Probe TikTok anonymous comment sort_type variants against one fixed exit.

The packaged scraper reads /api/comment/list/ without sort_type. This adapter
calls the same vendored signed API with sort_type=0/1 to check whether site
sorting opens a different anonymous comment window. Fixed country, no login,
no user cookie, token, browser profile, CAPTCHA bypass, identity rotation or
automatic retry. Every sample stays bounded and complete=false.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
VENDOR = SKILL_ROOT / "assets" / "vendor" / "omkar-tiktok-scraper-1.0"
SCHEMA = "research-tiktok-sort-variants-v1"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_vendor() -> Path:
    """Make the vendored scraper importable without touching installed packages."""
    if (VENDOR / "tiktok" / "fetch.py").is_file():
        return VENDOR
    from _safe_extract import safe_extract_zip
    work = Path(tempfile.mkdtemp(prefix="tiktok-sort-"))
    safe_extract_zip(VENDOR, work)
    return work


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--country", default="sg")
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--pages", type=int, default=6)
    parser.add_argument("--stride", type=int, default=50)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    marker = out / "tiktok-sort-variants-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    os.environ["TIKTOK_PROXY"] = args.proxy or ""
    root = load_vendor()
    sys.path.insert(0, str(root))
    from tiktok import fetch  # noqa: E402

    variants: dict[str, Any] = {}
    for sort_type in (0, 1, 2):
        rows: list[dict[str, Any]] = []
        first_hint = None
        for page_number in range(args.pages):
            cursor = page_number * args.stride
            payload = fetch.api("/api/comment/list/", {
                "aweme_id": str(args.video), "count": 30,
                "cursor": cursor, "sort_type": sort_type,
            }, country=args.country, label=f"sort{sort_type}-p{page_number}")
            if first_hint is None:
                first_hint = payload.get("total")
            comments = payload.get("comments") or []
            for row in comments:
                if isinstance(row, dict) and row.get("cid"):
                    rows.append({"cid": str(row["cid"]),
                                 "text": row.get("text"),
                                 "create_time": row.get("create_time")})
            raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
            (out / f"sort{sort_type}-p{page_number}.json").write_bytes(raw)
            if not comments:
                break
        ids = sorted({row["cid"] for row in rows})
        variants[str(sort_type)] = {
            "hint": first_hint, "pages": page_number + 1,
            "rows": len(rows), "unique": len(ids), "ids": ids[:50],
            "sha256": sha_bytes(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode("utf-8")),
        }
    all_ids = {cid for v in variants.values() for cid in v["ids"]}
    result = {
        "schema": SCHEMA,
        "status": "ok",
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": str(args.video),
        "country": args.country,
        "stride": args.stride,
        "page_budget": args.pages,
        "variants": variants,
        "union_sample_ids": len(all_ids),
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "Only the first 50 ids per sort variant are projected into the summary.",
            "Fixed exit country; no identity or proxy rotation.",
            "Hints are platform counts and may vary between requests.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "file": marker.name,
                      "sha256": sha_bytes(marker.read_bytes()),
                      "union_sample_ids": result["union_sample_ids"],
                      "complete": False}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())