"""Read B站 danmaku through WBI public segments with one explicit APP fallback.

Each segment is first requested through the public WBI endpoint. A JSON -352
response selects the public APP endpoint once for the same segment; both raw
responses are retained and hashed. The third plain endpoint is only consulted
after both public signed routes fail. No browser, login, Cookie/token value,
browser profile, captcha bypass, identity rotation or automatic retry is used.
Counts from the video view API are hints; results stay complete=false.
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

import argparse, datetime, hashlib, json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402
import research_bilibili_danmaku_direct_segments as ds  # noqa: E402

SCHEMA = "research-bilibili-danmaku-wbi-app-v1"
VIEW = "https://api.bilibili.com/x/web-interface/view?"
NAV = "https://api.bilibili.com/x/web-interface/nav"
ENDPOINTS = [
    ("wbi", "https://api.bilibili.com/x/v2/dm/wbi/web/seg.so?"),
    ("app", "https://api.bilibili.com/x/v2/dm/list/seg.so?"),
    ("plain", "https://api.bilibili.com/x/v2/dm/web/seg.so?"),
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def save(out: Path, name: str, raw: bytes) -> dict[str, Any]:
    (out / name).write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": sha(raw)}


def fetch(label: str, base: str, oid: str, index: int, mixin: str,
          timeout: int) -> tuple[bytes, dict[str, Any]]:
    params: dict[str, Any] = {"type": 1, "oid": oid, "segment_index": index}
    if label == "wbi":
        params = wbi.wbi_sign({**params, "web_location": 1315875, "plat": 1}, mixin)
    url = base + urllib.parse.urlencode(params)
    raw = urllib.request.urlopen(
        urllib.request.Request(url, headers=bc.API_HEADERS), timeout=timeout).read()
    return raw, {"endpoint": label, "url": url, "bytes": len(raw), "sha256": sha(raw)}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-danmaku-wbi-app-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    view_id = {"bvid": args.input} if not args.input.isdigit() else {"aid": args.input}
    view_raw = bc.api_get(VIEW + urllib.parse.urlencode(view_id), args.timeout)
    info = (view_raw.get("json") or {}).get("data") or {}
    save(out, "view.json", json.dumps(view_raw.get("json") or {},
         ensure_ascii=False, sort_keys=True).encode("utf-8"))
    oid = str(info.get("cid") or "")
    if not oid:
        marker.write_text(json.dumps({"schema": SCHEMA, "ok": False,
                                      "error": "cid_unresolved"}, ensure_ascii=False), encoding="utf-8")
        return 2
    duration = int(info.get("duration") or 0)
    hinted = (info.get("stat") or {}).get("danmaku")
    expected = max(1, math.ceil(duration / 360)) if duration > 0 else None
    nav_raw = urllib.request.urlopen(
        urllib.request.Request(NAV, headers=bc.API_HEADERS), timeout=args.timeout).read()
    save(out, "nav.json", nav_raw)
    mixin = wbi.wbi_mixin_key(json.loads(nav_raw.decode("utf-8", "replace")))
    if not mixin:
        marker.write_text(json.dumps({"schema": SCHEMA, "ok": False,
                                      "error": "public_mixin_unavailable"}, ensure_ascii=False), encoding="utf-8")
        return 2
    rows: list[dict[str, Any]] = []
    messages: dict[str, dict[str, Any]] = {}
    texts: dict[str, int] = {}
    last_segment = None
    limit = args.max_segments or (expected + 4 if expected else 80)
    for index in range(1, limit + 1):
        if index > 1 and args.pause:
            time.sleep(args.pause)
        attempts: list[dict[str, Any]] = []
        accepted = False
        for label, base in ENDPOINTS:
            try:
                raw, row = fetch(label, base, oid, index, mixin, args.timeout)
                (out / f"{label}-{index:03d}.bin").write_bytes(raw)
                if raw[:1] in (b"{", b"["):
                    body = json.loads(raw.decode("utf-8", "replace"))
                    row["api_code"] = body.get("code")
                    row["api_message"] = body.get("message")
                else:
                    parsed = ds.messages(raw)
                    row["messages"] = len(parsed)
                    for item in parsed:
                        messages[item["bytes_sha256"]] = item
                        if item["text"]:
                            texts[item["text"]] = texts.get(item["text"], 0) + 1
                    accepted = True
                attempts.append(row)
                if accepted:
                    break
            except Exception as exc:
                attempts.append({"endpoint": label, "error": type(exc).__name__,
                                 "detail": str(exc)[:200]})
        last = attempts[-1] if attempts else {}
        rows.append({"segment_index": index, "attempts": attempts,
                     "accepted_endpoint": last.get("endpoint") if accepted else None})
        if accepted:
            last_segment = index
            continue
        if last.get("api_code") not in (None, 0) or last.get("error") or last.get("bytes", 1) < 100:
            break
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "input": args.input,
        "bvid": info.get("bvid"), "oid": oid, "duration_seconds": duration,
        "expected_segments_from_duration": expected,
        "hinted_danmaku_count": hinted, "hint_is_not_coverage": True,
        "segments": rows, "segments_with_messages": sum(
            1 for row in rows if any(a.get("messages") for a in row["attempts"])),
        "unique_messages": len(messages), "unique_texts": len(texts),
        "last_successful_segment": last_segment,
        "authentication": "public_wbi_sign_and_public_app_endpoint",
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "A -352 response selects a different public endpoint once for the same segment; no blind or automatic retry.",
            "Segments are deduplicated by message protobuf bytes, then text counts are reported separately.",
            "Counts from the video view endpoint are hints and never prove full-stream coverage.",
            "The model must review sampled danmaku in context; this adapter only retains text and bytes.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "oid": oid,
                      "segments": result["segments_with_messages"],
                      "unique_messages": len(messages), "unique_texts": len(texts),
                      "last_successful_segment": last_segment,
                      "hinted": hinted, "complete": False}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="BV/av id or video URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-segments", type=int, default=0)
    parser.add_argument("--pause", type=float, default=0.1)
    parser.add_argument("--timeout", type=int, default=25)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
