"""Read anonymous B站 danmaku metadata, including BAS and command pointers.

The regular segmented danmaku endpoint does not contain BAS packages or
interactive command danmaku. The public web metadata endpoint returns a
DmWebViewReply protobuf with count, segment config, special_dms URLs and
commandDms. This adapter fetches it once without login, cookie, token or
browser profile, keeps the raw bytes with SHA-256 and reports unknown fields
as unknown. It remains complete=false: hidden/deleted entries are not proven.
Basis: https://github.com/Jk969/bilibili-API-collect/blob/HEAD/docs/danmaku/danmaku_view_proto.md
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
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-danmaku-meta-v1"
ENDPOINT = "https://api.bilibili.com/x/v2/dm/web/view"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def varint(raw: bytes, index: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while index < len(raw):
        byte = raw[index]
        index += 1
        value |= (byte & 0x7f) << shift
        if not byte & 0x80:
            return value, index
        shift += 7
        if shift > 63:
            raise ValueError("varint_too_long")
    raise ValueError("truncated_varint")


def fields(raw: bytes) -> list[tuple[int, int, Any]]:
    result: list[tuple[int, int, Any]] = []
    index = 0
    while index < len(raw):
        key, index = varint(raw, index)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise ValueError("invalid_field_zero")
        if wire == 0:
            value, index = varint(raw, index)
        elif wire == 1:
            value, index = raw[index:index + 8], index + 8
        elif wire == 2:
            length, index = varint(raw, index)
            value, index = raw[index:index + length], index + length
            if len(value) != length:
                raise ValueError("truncated_length_delimited")
        elif wire == 5:
            value, index = raw[index:index + 4], index + 4
        else:
            raise ValueError(f"unsupported_wire_{wire}")
        result.append((number, wire, value))
    return result


def text(value: Any) -> str:
    if not isinstance(value, bytes):
        return ""
    return value.decode("utf-8", "replace")


def redact_url(value: str) -> str:
    parts = urllib.parse.urlsplit(value)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def first(raw: bytes, number: int, wire: int) -> Any:
    for field_number, field_wire, value in fields(raw):
        if field_number == number and field_wire == wire:
            return value
    return None


def decode_command_payload(row: dict[str, Any]) -> dict[str, Any]:
    """Expose the human-readable part of an interactive command danmaku."""
    raw = row.get("field_9")
    row["command_type"] = row.get("field_4")
    row["title"] = row.get("field_5")
    row["position_ms"] = row.get("field_6")
    row["payload"] = {}
    row["payload_parse_error"] = False
    if not isinstance(raw, str) or not raw:
        return row
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        row["payload_parse_error"] = True
        return row
    if not isinstance(data, dict):
        row["payload_parse_error"] = True
        return row
    command = row.get("command_type")
    if command == "#VOTE#":
        keys = ("vote_id", "question", "cnt", "duration")
        row["payload"] = {key: data[key] for key in keys if key in data}
        options = data.get("options")
        if isinstance(options, list):
            row["payload"]["options"] = [
                {key: item[key] for key in ("idx", "desc", "cnt") if isinstance(item, dict) and key in item}
                for item in options[:20]
            ]
    elif command == "#GRADE#":
        keys = ("grade_id", "msg", "count", "avg_score", "mid_score", "duration")
        row["payload"] = {key: data[key] for key in keys if key in data}
    else:
        keys = ("msg", "question", "title", "text", "cnt", "count", "avg_score",
                "vote_id", "grade_id", "duration", "show_status")
        row["payload"] = {key: data[key] for key in keys
                          if key in data and isinstance(data[key], (str, int, float, bool))}
        row["payload"]["available_keys"] = sorted(str(key) for key in data)[:40]
    return row


def decode_expression(value: bytes) -> dict[str, Any]:
    """Decode nested expression variants instead of keeping raw protobuf text."""
    item: dict[str, Any] = {"variants": []}
    try:
        rows = fields(value)
    except ValueError:
        rows = []
    for number, wire, field_value in rows:
        if number != 1 or wire != 2:
            continue
        try:
            nested = fields(field_value)
        except ValueError:
            nested = []
        texts = [text(row_value) for row_number, row_wire, row_value in nested
                 if row_number == 1 and row_wire == 2 and text(row_value)]
        icons = [redact_url(text(row_value)) for row_number, row_wire, row_value in nested
                 if row_number == 2 and row_wire == 2 and text(row_value)]
        item["variants"].append({"texts": texts, "icon": icons[0] if icons else None})
    item["texts"] = [value for variant in item["variants"] for value in variant["texts"]]
    item["icon"] = next((variant["icon"] for variant in item["variants"] if variant["icon"]), None)
    return item


def parse(raw: bytes) -> dict[str, Any]:
    top = fields(raw)
    state = first(raw, 1, 0)
    count = first(raw, 8, 0)
    dm_seg_raw = first(raw, 4, 2)
    flag_raw = first(raw, 5, 2)
    special = [redact_url(text(value)) for number, wire, value in top
               if number == 6 and wire == 2 and text(value)]
    commands: list[dict[str, Any]] = []
    for number, wire, value in top:
        if number != 9 or wire != 2:
            continue
        row: dict[str, Any] = {}
        for field_number, field_wire, field_value in fields(value):
            if field_number in (1, 2, 3, 6, 7, 8) and field_wire == 0:
                row[f"field_{field_number}"] = field_value
            elif field_number in (4, 5, 9, 10) and field_wire == 2:
                row[f"field_{field_number}"] = text(field_value)
        commands.append(decode_command_payload(row))
    expressions: list[dict[str, Any]] = []
    for number, wire, value in top:
        if number != 12 or wire != 2:
            continue
        expressions.append(decode_expression(value))
    return {
        "state": state,
        "count_hint": count,
        "segment_config": {
            "page_size_ms": first(dm_seg_raw, 1, 0) if isinstance(dm_seg_raw, bytes) else None,
            "total_segments": first(dm_seg_raw, 2, 0) if isinstance(dm_seg_raw, bytes) else None,
        },
        "flag_config_fields": len(fields(flag_raw)) if isinstance(flag_raw, bytes) else 0,
        "special_danmaku_urls": special,
        "command_danmaku": commands,
        "expressions": expressions,
        "field_numbers": sorted({number for number, _, _ in top}),
        "unknown_fields_preserved": False,
        "complete": False,
    }


def fetch(oid: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    query = urllib.parse.urlencode({"type": 1, "oid": oid})
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(ENDPOINT + "?" + query, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/",
        "Accept": "application/octet-stream,*/*",
    })
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(4_000_001)
    return {"http_status": response.status, "final_url": response.geturl(),
            "raw": raw[:4_000_000], "truncated": len(raw) > 4_000_000}


def run(args: argparse.Namespace) -> int:
    if not args.oid.isdigit():
        raise SystemExit("oid must be a numeric cid")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.oid, args.proxy, args.timeout)
    (out / "dm-web-view.bin").write_bytes(got["raw"])
    parsed = parse(got["raw"])
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": args.oid,
        "endpoint": ENDPOINT, "http_status": got["http_status"],
        "final_url": got["final_url"], "bytes": len(got["raw"]),
        "sha256": hashlib.sha256(got["raw"]).hexdigest(),
        "truncated": got["truncated"], "authentication": "none",
        "cookies_read": False, "automatic_retries": 0,
        "parsed": parsed,
        "limitations": [
            "The metadata endpoint reports hints and pointers, not a complete rendered danmaku corpus.",
            "BAS packages and interactive command entries exist only when the endpoint returns them; absence here is not inferred for other videos.",
            "Signed query parameters are redacted; raw protobuf bytes are retained for byte verification.",
        ],
    }
    (out / "bilibili-danmaku-meta-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "bytes": len(got["raw"]),
                      "count_hint": parsed["count_hint"],
                      "special_danmaku_urls": len(parsed["special_danmaku_urls"]),
                      "command_danmaku": len(parsed["command_danmaku"]),
                      "expressions": len(parsed["expressions"]), "complete": False},
                     ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", required=True, help="B站 video cid/oid")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
