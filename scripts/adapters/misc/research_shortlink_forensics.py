#!/usr/bin/env python3
"""Resolve or rigorously classify Taobao/Xianyu m.tb.cn share short links.

Live links: parse the tbshare page's `var url = '...'`, extract item id from
goofish/2.taobao target, and return resolved status.
Expired links: tbshare returns `var status = "false"` / `var url = ''` and
redirects to scanError.htm.  In that case check Internet Archive availability
and CDX (short-name without query); if there is no snapshot the link is marked
`expired_no_archive` and NO item id is guessed.  A short code is an opaque
server-side mapping, so once Taobao expires it there is no local decode.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

SCHEMA = "research-shortlink-forensics-v1"
UA_MOBILE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
SHORT_RE = re.compile(r"(?:https?://)?m\.tb\.cn/(h\.[A-Za-z0-9]+)")
ITEM_RE = re.compile(r"(?:goofish\.com/item\?id=|2\.taobao\.com/item\.htm\?id=|item\.taobao\.com/item\.htm\?id=)(\d+)")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_tbshare(html: str) -> dict[str, Any]:
    def grab(pattern: str) -> str | None:
        m = re.search(pattern, html or "")
        return m.group(1) if m else None
    target = grab(r"var\s+url\s*=\s*['\"]([^'\"]*)['\"]") or ""
    status_raw = grab(r"var\s+status\s*=\s*['\"]([^'\"]*)['\"]")
    ecode = grab(r'var\s+ecode\s*=\s*["\']([^"\']*)["\']')
    short = grab(r'var\s+shortName\s*=\s*["\']([^"\']*)["\']')
    invalid = grab(r'var\s+invalidUrl\s*=\s*["\']([^"\']*)["\']')
    return {"target_url": target or None, "status_raw": status_raw, "ecode": ecode,
            "short_name": short, "invalid_url": invalid,
            "live": bool(target) and status_raw == "true"}


def extract_item_id(url: str) -> str | None:
    if not url:
        return None
    # Mobile targets look like https://h5.m.goofish.com/item?...&itemId=123&id=123...
    try:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        for key in ("itemId", "id"):
            for val in q.get(key, []):
                if val.isdigit() and 6 <= len(val) <= 20:
                    return val
    except Exception:  # noqa: BLE001
        pass
    m = ITEM_RE.search(url)
    return m.group(1) if m else None


def classify(*, parsed: dict[str, Any], archive_snapshot: bool, archived_target: str | None) -> str:
    if parsed.get("live") and extract_item_id(parsed.get("target_url") or ""):
        return "resolved"
    if parsed.get("live"):
        return "live_unrecognized_target"
    if archive_snapshot and archived_target and extract_item_id(archived_target):
        return "archived_resolvable"
    if archive_snapshot:
        return "archive_snapshot_without_target"
    if parsed.get("status_raw") == "false" or not parsed.get("target_url"):
        return "expired_no_archive"
    return "unresolved"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args(argv)
    import requests
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    m = SHORT_RE.search(args.url); short_name = ("h." + m.group(1).split(".", 1)[1]) if m else None
    canonical = f"https://m.tb.cn/{short_name}" if short_name else args.url
    tk = urllib.parse.parse_qs(urllib.parse.urlsplit(args.url).query).get("tk", [None])[0]
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": _now(), "input_url": args.url, "short_name": short_name,
        "tk": tk, "canonical_short_url": canonical, "authentication": "none: public tbshare page",
        "cookies_read": False, "complete": True, "item_id": None, "recoverable": False,
        "archive": {"wayback_available": None, "wayback_cdx_count": None, "snapshot_url": None},
        "notes": [
            "Short code is an opaque server-side mapping; there is no offline decode.",
            "If expired and no archive exists, only matching the original post/photo/context can identify the item.",
        ],
    }
    parsed: dict[str, Any] = {}
    raw = b""
    try:
        r = requests.get(args.url, headers={"User-Agent": UA_MOBILE, "Accept-Language": "zh-CN,zh;q=0.9"}, timeout=args.timeout)
        raw = r.content; page = raw.decode("utf-8", "replace")
        parsed = parse_tbshare(page)
        result["live_http"] = {"status": r.status_code, "url": r.url, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        result["tbshare"] = parsed
        iid = extract_item_id(parsed.get("target_url") or "")
        if iid:
            result["item_id"] = iid; result["recoverable"] = True
            result["resolved_url"] = parsed["target_url"]
    except Exception as exc:  # noqa: BLE001
        result["live_http"] = {"error": f"{type(exc).__name__}: {exc}"[:200]}
    # If the live link is expired (or unresolved), check public archives.
    if not result["item_id"]:
        try:
            a = requests.get("https://archive.org/wayback/available", params={"url": canonical}, timeout=args.timeout).json()
            snaps = (a or {}).get("archived_snapshots") or {}
            result["archive"]["wayback_available"] = bool(snaps)
            if snaps.get("closest", {}).get("url"):
                result["archive"]["snapshot_url"] = snaps["closest"]["url"]
        except Exception as exc:  # noqa: BLE001
            result["archive"]["wayback_error"] = f"{type(exc).__name__}: {exc}"[:160]
        try:
            cdx = requests.get("http://web.archive.org/cdx/search/cdx", params={"url": canonical, "matchType": "prefix", "output": "json", "limit": "5"}, timeout=args.timeout)
            rows = cdx.json() if cdx.ok and cdx.text.strip().startswith("[") else []
            result["archive"]["wayback_cdx_count"] = max(0, len(rows) - 1) if rows else 0
        except Exception as exc:  # noqa: BLE001
            result["archive"]["cdx_error"] = f"{type(exc).__name__}: {exc}"[:160]
        archived_target = None
        snap = result["archive"].get("snapshot_url")
        if snap:
            try:
                sr = requests.get(snap, timeout=args.timeout); sp = parse_tbshare(sr.text)
                archived_target = sp.get("target_url")
                result["archive"]["archived_tbshare"] = sp
            except Exception as exc:  # noqa: BLE001
                result["archive"]["snapshot_error"] = f"{type(exc).__name__}: {exc}"[:160]
        result["status"] = classify(parsed=parsed, archive_snapshot=bool(snap), archived_target=archived_target)
        ai = extract_item_id(archived_target or "")
        if ai:
            result["item_id"] = ai; result["recoverable"] = True; result["resolved_url"] = archived_target
    else:
        result["status"] = "resolved"
    (out / "shortlink-forensics-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "short_name", "tk", "item_id", "recoverable")}, ensure_ascii=False))
    return 0 if result.get("recoverable") else 3


if __name__ == "__main__":
    raise SystemExit(main())
