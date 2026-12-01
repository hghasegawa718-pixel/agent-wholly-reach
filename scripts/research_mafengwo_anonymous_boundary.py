"""Certify the anonymous boundary of a Mafengwo POI review corpus.

Inputs are fresh receipts from the bundled dual-window comment adapter and a
type/just_comment probe over the same public pagelet endpoint. The verifier
requires the service's own five-page cap, duplicate terminal pages, no new IDs
from other public windows, and a real image fetched through the shared media
reader. It records a boundary; it never claims the full hinted corpus.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA = "research-mafengwo-anonymous-boundary-v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def boundary_check(dual: dict[str, Any], probe: dict[str, Any], media: dict[str, Any] | None) -> dict[str, Any]:
    by_type: dict[str, dict[int, dict[str, Any]]] = {}
    for row in dual.get("pages") or []:
        by_type.setdefault(str(row.get("type")), {})[int(row.get("page") or 0)] = row
    capped = []
    for kind in ("0", "1"):
        pages = by_type.get(kind) or {}
        hint = pages.get(1, {}).get("page_count_hint")
        terminal = pages.get(5, {}).get("sha256")
        beyond = pages.get(6, {}).get("sha256")
        capped.append(bool(hint == 5 and terminal and terminal == beyond))
    probe_rows = probe.get("summary") or []
    no_new = bool(probe_rows) and all(not row.get("new") for row in probe_rows)
    media_ok = bool(media and media.get("media_type") == "image"
                    and (media.get("image") or {}).get("bytes", 0) > 0
                    and (media.get("visual_review") or {}).get("images"))
    hint = dual.get("hinted_total")
    unique = dual.get("unique_reviews")
    return {
        "hinted_total": hint,
        "unique_reviews": unique,
        "hinted_pages": dual.get("hinted_pages"),
        "terminal_pages_duplicate": capped,
        "other_public_windows_add_no_ids": no_new,
        "probe_windows": len(probe_rows),
        "probe_new_ids": len(probe.get("new_ids") or []),
        "embedded_replies": dual.get("embedded_replies"),
        "media_fetched_and_viewed": media_ok,
        "boundary_confirmed": bool(all(capped) and no_new and hint and unique and unique < hint and media_ok),
        "complete": False,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dual-window-result", required=True)
    p.add_argument("--type-probe-result", required=True)
    p.add_argument("--media-result", required=True)
    p.add_argument("--output-dir", required=True)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "mafengwo-anonymous-comment-boundary-result.json"
    if marker.exists():
        raise FileExistsError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    paths = {"dual": Path(args.dual_window_result).resolve(),
             "probe": Path(args.type_probe_result).resolve(),
             "media": Path(args.media_result).resolve()}
    dual = json.loads(paths["dual"].read_text(encoding="utf-8"))
    probe = json.loads(paths["probe"].read_text(encoding="utf-8"))
    media = json.loads(paths["media"].read_text(encoding="utf-8"))
    checks = boundary_check(dual, probe, media)
    receipts = []
    names = {"dual": "dual-window-result.json", "probe": "type-probe-result.json",
             "media": "media-result.json"}
    for kind, source in paths.items():
        target = out / names[kind]
        if target.exists():
            raise FileExistsError("receipt_exists:" + names[kind])
        target.write_bytes(source.read_bytes())
        receipts.append({"kind": kind, "file": names[kind], "sha256": sha(target)})
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "poi_id": dual.get("poi_id"), "status": "ok" if checks["boundary_confirmed"] else "partial",
        "checks": checks,
        "scope": "Anonymous public review windows for this POI. The service caps pagination; the remainder of the hinted corpus is not anonymously enumerable.",
        "complete": False,
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "captcha_solved": False, "identity_rotated": False, "paid_calls": 0,
        "receipts": receipts,
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "poi_id": result["poi_id"], **checks}, ensure_ascii=False))
    return 0 if checks["boundary_confirmed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())