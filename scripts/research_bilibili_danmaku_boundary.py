"""Certify the anonymous danmaku boundary for one B站 video.

Reads the existing all-layer union receipt, a fresh history-segment probe and
real video media receipts. The public real-time XML and segment windows are
bounded; historical segments answer -101 account_not_logged_in. The result is
a boundary record and never claims that the public hint is fully covered.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-danmaku-boundary-v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def boundary_check(union: dict[str, Any], history: dict[str, Any],
                   ytdlp: dict[str, Any], media: dict[str, Any]) -> dict[str, Any]:
    meta = union.get("meta") or {}
    xml = union.get("xml") or {}
    seg = union.get("segments") or {}
    hint = (meta.get("count_hint") or 0)
    xml_rows = xml.get("rows") or 0
    segment_stop = seg.get("segments_read") or 0
    last_empty = False
    # The browser segment receipt records the terminal empty segment.
    hint_rows = {"bound": int(hint) > 0, "xml_rows": int(xml_rows) > 0,
                 "hint_exceeds_xml": int(hint) > int(xml_rows)}
    history_login = bool(history.get("login_required") and (history.get("rows") or []))
    video_bytes = 0
    for row in ytdlp.get("files") or []:
        if row.get("kind") == "media":
            video_bytes = int(row.get("bytes") or 0)
            break
    media_ok = bool(media.get("media_type") == "video" and video_bytes > 0
                    and (media.get("frames") or []) and (media.get("audio") or {}).get("bytes", 0) > 0
                    and (media.get("visual_review") or {}).get("images"))
    return {
        "count_hint": hint,
        "xml_rows": xml_rows,
        "xml_hint_gap": max(0, hint - xml_rows),
        "segment_messages": seg.get("messages_returned"),
        "segment_stop": segment_stop,
        "union_unique_texts": ((union.get("union") or {}).get("unique_text_count")),
        "hint_exceeds_xml": hint_rows["hint_exceeds_xml"],
        "history_login_required": history_login,
        "history_windows": len(history.get("rows") or []),
        "video_bytes": video_bytes,
        "frames_reviewed": len(media.get("frames") or []),
        "audio_present": bool((media.get("audio") or {}).get("bytes", 0) > 0),
        "media_downloaded_and_read": media_ok,
        "boundary_confirmed": bool(hint_rows["bound"] and hint_rows["hint_exceeds_xml"]
                                   and history_login and media_ok),
        "complete": False,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--union-result", required=True)
    p.add_argument("--history-result", required=True)
    p.add_argument("--ytdlp-result", required=True)
    p.add_argument("--media-result", required=True)
    p.add_argument("--output-dir", required=True)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-boundary-result.json"
    if marker.exists():
        raise FileExistsError("output_directory_already_consumed")
    out.mkdir(parents=True, exist_ok=True)
    paths = {"union": Path(args.union_result).resolve(),
             "history": Path(args.history_result).resolve(),
             "ytdlp": Path(args.ytdlp_result).resolve(),
             "media": Path(args.media_result).resolve()}
    docs = {k: json.loads(v.read_text(encoding="utf-8")) for k, v in paths.items()}
    checks = boundary_check(docs["union"], docs["history"], docs["ytdlp"], docs["media"])
    names = {"union": "union-result.json", "history": "history-probe-result.json",
             "ytdlp": "ytdlp-result.json", "media": "media-full-read-result.json"}
    receipts = []
    for kind, source in paths.items():
        target = out / names[kind]
        if target.exists():
            raise FileExistsError("receipt_exists:" + names[kind])
        target.write_bytes(source.read_bytes())
        receipts.append({"kind": kind, "file": names[kind], "sha256": sha(target)})
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "bvid": docs["union"].get("bvid"), "oid": docs["union"].get("oid"),
        "status": "ok" if checks["boundary_confirmed"] else "partial", "checks": checks,
        "scope": "Anonymous real-time XML and segment windows only; historical segments require login and are not read.",
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "captcha_solved": False, "identity_rotated": False,
        "paid_calls": 0, "receipts": receipts,
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "bvid": result["bvid"], **checks}, ensure_ascii=False))
    return 0 if checks["boundary_confirmed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())