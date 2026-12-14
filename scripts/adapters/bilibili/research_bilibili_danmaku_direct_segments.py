"""Read B站 danmaku directly from public segmented protobuf endpoint.

No browser, no login, no Cookie/token value, no browser profile. Each segment
is fetched anonymously from the site's public endpoint and hashed verbatim.
Rows are deduplicated by protobuf message bytes, not only by display text.
Counts from the video view API are hints and never prove complete coverage.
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
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_bilibili_comments as bc  # noqa: E402

SCHEMA = "research-bilibili-danmaku-direct-segments-v1"
SEGMENT = "https://api.bilibili.com/x/v2/dm/web/seg.so?"
VIEW = "https://api.bilibili.com/x/web-interface/view?"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def save(out: Path, name: str, raw: bytes) -> dict[str, Any]:
    path = out / name
    path.write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": sha(raw)}


def varint(buf: bytes, index: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while index < len(buf):
        byte = buf[index]
        index += 1
        value += (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, index
        shift += 7
    raise ValueError("truncated_varint")


def fields(buf: bytes) -> list[tuple[int, Any]]:
    index = 0
    rows: list[tuple[int, Any]] = []
    while index < len(buf):
        try:
            key, index = varint(buf, index)
        except ValueError:
            break
        number, wire = key >> 3, key & 7
        if number == 0:
            break
        if wire == 0:
            try:
                value, index = varint(buf, index)
            except ValueError:
                break
        elif wire == 2:
            try:
                length, index = varint(buf, index)
            except ValueError:
                break
            value = buf[index:index + length]
            index += length
        elif wire == 5:
            value = buf[index:index + 4]
            index += 4
        elif wire == 1:
            value = buf[index:index + 8]
            index += 8
        else:
            break
        rows.append((number, value))
    return rows


def messages(raw: bytes) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for number, value in fields(raw):
        if number != 1 or not isinstance(value, bytes):
            continue
        text = None
        for inner_number, inner in fields(value):
            if inner_number not in (3, 7) or not isinstance(inner, bytes):
                continue
            try:
                candidate = inner.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if candidate:
                text = candidate
                break
        result.append({"bytes_sha256": sha(value), "text": text})
    return result


def fetch_segment(oid: str, index: int, timeout: int) -> dict[str, Any]:
    url = SEGMENT + urllib.parse.urlencode(
        {"type": 1, "oid": oid, "segment_index": index})
    request = Request(url, headers=bc.API_HEADERS)
    with urlopen(request, timeout=timeout) as response:
        return {"http_status": response.status, "raw": response.read()}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-direct-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    view_url = VIEW + urllib.parse.urlencode({"bvid": args.input}
                                             if not args.input.isdigit()
                                             else {"aid": args.input})
    response = bc.api_get(view_url, args.timeout)
    body = response.get("json") or {}
    data = body.get("data") or {}
    oid = str(data.get("cid") or "")
    if not oid:
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
                                      "error": "cid_unresolved"}, ensure_ascii=False,
                                     indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "cid_unresolved"}, ensure_ascii=True))
        return 2
    view_receipt = save(out, "view.json",
                        json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8"))

    segments: list[dict[str, Any]] = []
    rows: dict[str, str] = {}
    empty = 0
    for index in range(1, args.max_segments + 1):
        try:
            got = fetch_segment(oid, index, args.timeout)
        except Exception as exc:  # transport failure is recorded, never retried
            segments.append({"index": index, "error": type(exc).__name__})
            break
        receipt = save(out, "segment-%04d.bin" % index, got["raw"])
        receipt.update({"index": index, "http_status": got["http_status"]})
        if got["raw"].lstrip().startswith(b"{"):
            try:
                error_body = json.loads(got["raw"].decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                error_body = {}
            receipt["api_code"] = error_body.get("code")
            receipt["api_message"] = error_body.get("message")
            segments.append(receipt)
            break
        parsed = messages(got["raw"])
        receipt["messages"] = len(parsed)
        for row in parsed:
            rows.setdefault(row["bytes_sha256"], row["text"] or "")
        segments.append(receipt)
        if not parsed:
            empty += 1
            if empty >= 2:
                break
        else:
            empty = 0
        time.sleep(0.05)

    texts = sorted({value for value in rows.values() if value})
    (out / "danmaku-texts.txt").write_text("\n".join(texts) + "\n", encoding="utf-8")
    text_receipt = save(out, "danmaku-texts.txt", (out / "danmaku-texts.txt").read_bytes())
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "bvid": data.get("bvid"),
        "oid": oid,
        "hint_danmaku": (data.get("stat") or {}).get("danmaku"),
        "hint_is_not_coverage": True,
        "segments_fetched": len(segments),
        "nonempty_segments": sum(1 for s in segments if s.get("messages")),
        "stopped_by_api_code": segments[-1].get("api_code") if segments else None,
        "message_rows": sum(s.get("messages", 0) for s in segments),
        "unique_messages": len(rows),
        "unique_texts": len(texts),
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "automatic_retries": 0,
        "receipts": {"view": view_receipt, "segments": segments,
                     "texts": text_receipt},
        "limitations": [
            "The public segment endpoint exposes a bounded anonymous window.",
            "Hint counts include folded, hidden or deleted rows and are not proof of missing segments.",
            "No browser, login, Cookie value, token or browser profile is used.",
        ],
    }
    marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "oid": oid,
                      "hint": report["hint_danmaku"],
                      "segments": report["segments_fetched"],
                      "unique_messages": report["unique_messages"],
                      "unique_texts": report["unique_texts"],
                      "complete": False}, ensure_ascii=True))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="BV/av id or video URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-segments", type=int, default=200)
    args = parser.parse_args()
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    if not 1 <= args.max_segments <= 300:
        parser.error("max_segments 1-300 required")
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()
