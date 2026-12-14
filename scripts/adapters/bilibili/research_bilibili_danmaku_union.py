"""Union anonymous B站 segmented danmaku with command/interactive entries.

The segmented protobuf endpoint and the DmWebViewReply metadata endpoint expose
different parts of the same public danmaku surface. This adapter joins two
existing receipts by oid, keeps the command payload summary alongside regular
danmaku counts, and never claims a complete rendered corpus. No login, cookie,
token or browser profile is read here.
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
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-danmaku-union-v1"
SUMMARY_KEYS = ("aid", "bvid", "title", "question", "vote_id", "duration",
                "show_status", "posX", "posY", "arc_type")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_summary(row: dict[str, Any]) -> dict[str, Any]:
    payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
    summary = {key: payload[key] for key in SUMMARY_KEYS if key in payload}
    if isinstance(payload.get("options"), list):
        summary["options"] = [
            {key: option[key] for key in ("idx", "desc", "cnt") if key in option}
            for option in payload["options"] if isinstance(option, dict)
        ][:10]
    return {
        "command_type": row.get("command_type"), "title": row.get("title"),
        "position_ms": row.get("position_ms"),
        "payload_keys": [key for key in SUMMARY_KEYS if key in payload] + (["options"] if isinstance(payload.get("options"), list) else []), "payload_summary": summary,
        "payload_parse_error": bool(row.get("payload_parse_error")),
    }


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run(args: argparse.Namespace) -> int:
    meta_dir = Path(args.meta_dir).resolve()
    segments_dir = Path(args.segments_dir).resolve()
    meta_path = meta_dir / "bilibili-danmaku-meta-result.json"
    segments_path = segments_dir / "danmaku-segments-result.json"
    if not meta_path.is_file() or not segments_path.is_file():
        raise SystemExit("both meta and segment receipts are required")
    meta = load_json(meta_path)
    segments = load_json(segments_path)
    meta_oid = str(meta.get("oid") or "")
    segment_oid = str(segments.get("oid") or "")
    if meta_oid != segment_oid:
        raise SystemExit("oid_mismatch")
    parsed = meta.get("parsed") if isinstance(meta.get("parsed"), dict) else {}
    commands = [command_summary(row) for row in parsed.get("command_danmaku") or []
                if isinstance(row, dict)]
    rows = segments.get("danmaku") or []
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-union-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": meta_oid,
        "bvid": segments.get("bvid"), "complete": False,
        "authentication": "none", "cookies_read": False, "automatic_retries": 0,
        "count_hint": parsed.get("count_hint"),
        "regular_danmaku_read": len(rows),
        "regular_samples": [row.get("text") for row in rows[:5] if isinstance(row, dict)],
        "command_danmaku_read": len(commands), "command_danmaku": commands,
        "special_danmaku_url_count": len(parsed.get("special_danmaku_urls") or []),
        "input_receipts": [
            {"path": str(meta_path), "sha256": digest(meta_path)},
            {"path": str(segments_path), "sha256": digest(segments_path)},
        ],
        "limitations": [
            "Metadata command danmaku and segmented regular danmaku are separate public views; their counts must not be added into a total.",
            "Hidden, deleted or unrendered danmaku are not proven; every result stays complete=false.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "oid": meta_oid,
                      "regular_danmaku_read": result["regular_danmaku_read"],
                      "command_danmaku_read": result["command_danmaku_read"],
                      "complete": False}, ensure_ascii=True))
    return 0 if rows or commands else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meta-dir", required=True)
    parser.add_argument("--segments-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
