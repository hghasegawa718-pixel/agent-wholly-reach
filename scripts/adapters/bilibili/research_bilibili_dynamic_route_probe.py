"""Bounded anonymous route probe for one Bilibili dynamic comment thread.

Complements research_bilibili_dynamic_ceiling.py with parameter dimensions not
covered there: mode 0/1, explicit pagination_str forms, plat variants,
seek_rpid and alternate public comment endpoints. Raw responses are hashed.
No login, cookie, token, profile, captcha bypass, identity rotation or retry.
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

import argparse, datetime, hashlib, json, sys, urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_bilibili_comments as bc  # noqa: E402
import research_bilibili_wbi_comments as wbi  # noqa: E402

SCHEMA = "research-bilibili-dynamic-route-probe-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes | str) -> str:
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(data).hexdigest()


def save(out: Path, name: str, obj: Any) -> dict[str, Any]:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
    (out / name).write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": sha(raw)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--dynamic-id", type=int, default=1256741885056122905)
    parser.add_argument("--reply-type", type=int, default=11)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--media-url", default="", help="Public media URL observed in the rendered page.")
    args = parser.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "route-probe-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    nav = bc.api_get("https://api.bilibili.com/x/web-interface/nav", args.timeout)
    mixin = wbi.wbi_mixin_key(nav.get("json"))
    if not mixin:
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "public_nav_mixin_unavailable"}))
        return 2
    probes: list[dict[str, Any]] = []

    def wbi_probe(label: str, params: dict[str, Any]) -> None:
        signed = wbi.wbi_sign(params, mixin)
        url = "https://api.bilibili.com/x/v2/reply/wbi/main?" + urllib.parse.urlencode(signed)
        response = bc.api_get(url, args.timeout)
        body = response.get("json") or {}
        data = body.get("data") or {}
        cursor = data.get("cursor") or {}
        ids = [str(row.get("rpid")) for row in (data.get("replies") or []) if isinstance(row, dict)]
        artifact = save(out, "probe-" + label + ".json", response)
        probes.append({
            "probe": label, "http_status": response.get("http_status"),
            "api_code": body.get("code"), "reply_count": len(ids),
            "first_ids": ids[:3], "hinted_count": cursor.get("all_count"),
            "support_mode": cursor.get("support_mode"),
            "is_end": cursor.get("is_end"),
            "has_next_offset": bool((cursor.get("pagination_reply") or {}).get("next_offset")),
            "raw": artifact,
        })

    base = {"type": args.reply_type, "oid": args.oid, "ps": 20,
            "web_location": 1315875, "plat": 1}
    for mode in (0, 1, 2, 3):
        wbi_probe(f"mode-{mode}", dict(base, mode=mode))
    for plat in (0, 2):
        wbi_probe(f"plat-{plat}", dict(base, mode=3, plat=plat))
    for label, pagination in (
        ("type1-dir1-pn1", {"type": 1, "direction": 1, "data": {"pn": 1}}),
        ("type1-dir2-pn1", {"type": 1, "direction": 2, "data": {"pn": 1}}),
        ("type1-dir2-pn100", {"type": 1, "direction": 2, "data": {"pn": 100}}),
        ("type3-dir1-cursor0", {"type": 3, "direction": 1, "Data": {"cursor": 0}}),
        ("type3-dir2-cursor0", {"type": 3, "direction": 2, "Data": {"cursor": 0}}),
    ):
        params = dict(base, mode=3 if "type1" in label else 2)
        params["pagination_str"] = json.dumps(pagination, separators=(",", ":"))
        wbi_probe(label, params)
    for label, seek in (("seek-first", "322650995648"), ("seek-last", "156481168097")):
        wbi_probe(label, dict(base, mode=3, seek_rpid=seek))

    def plain_probe(label: str, endpoint: str, params: dict[str, Any]) -> None:
        url = endpoint + urllib.parse.urlencode(params)
        response = bc.api_get(url, args.timeout)
        body = response.get("json") or {}
        data = body.get("data") or {}
        ids = [str(row.get("rpid")) for row in (data.get("replies") or []) if isinstance(row, dict)]
        artifact = save(out, "probe-" + label + ".json", response)
        probes.append({
            "probe": label, "http_status": response.get("http_status"),
            "api_code": body.get("code"), "reply_count": len(ids),
            "first_ids": ids[:3], "hinted_count": None,
            "is_end": None, "has_next_offset": False, "raw": artifact,
        })

    plain_probe("legacy-reply-sort2", "https://api.bilibili.com/x/v2/reply?", {
        "type": args.reply_type, "oid": args.oid, "pn": 1, "ps": 20, "sort": 2})
    plain_probe("legacy-reply-sort0", "https://api.bilibili.com/x/v2/reply?", {
        "type": args.reply_type, "oid": args.oid, "pn": 1, "ps": 20, "sort": 0})
    plain_probe("legacy-main-app", "https://api.bilibili.com/x/v2/reply/main?", {
        "type": args.reply_type, "oid": args.oid, "mode": 3, "next": 0, "ps": 20,
        "mobi_app": "android", "build": "7260300", "platform": "android"})
    plain_probe("reply-hot", "https://api.bilibili.com/x/v2/reply/hot?", {
        "type": args.reply_type, "oid": args.oid, "ps": 20})
    plain_probe("reply-wbi-hot", "https://api.bilibili.com/x/v2/reply/wbi/hot?", {
        "type": args.reply_type, "oid": args.oid, "ps": 20})
    plain_probe("subject-description", "https://api.bilibili.com/x/v2/reply/subject/description?", {
        "oid": args.oid, "type": args.reply_type})
    plain_probe("interaction-status", "https://api.bilibili.com/x/v2/reply/subject/interaction-status?", {
        "oid": args.oid, "type": args.reply_type})

    media: dict[str, Any] = {"attempted": False}
    media_urls: list[str] = []
    if args.media_url:
        media_urls.append(args.media_url)
    page = bc.api_get("https://t.bilibili.com/" + str(args.dynamic_id), args.timeout)
    html = str(page.get("text") or "")
    for match in __import__("re").finditer(r"https?://[^\s\"']+\.(?:png|webp|jpg|jpeg)(?:@[^\s\"']*)?", html):
        media_urls.append(match.group(0).replace("\\u002F", "/"))
    from urllib.request import Request as _Request, urlopen as _urlopen
    for media_url in media_urls[:3]:
        try:
            with _urlopen(_Request(media_url, headers=bc.API_HEADERS), timeout=args.timeout) as _response:
                payload = _response.read()
                status = _response.status
        except Exception:
            continue
        if payload[:4] in (b"\x89PNG", b"RIFF"):
            name = "dynamic-media-" + str(len(media)) + (".png" if payload[:1] == b"\x89" else ".webp")
            (out / name).write_bytes(payload)
            media = {"attempted": True, "status": status,
                     "file": name, "bytes": len(payload),
                     "sha256": sha(payload), "url_hash": sha(media_url)}

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": args.oid,
        "dynamic_id": args.dynamic_id, "reply_type": args.reply_type,
        "constraints": "Anonymous only; no login, cookie, token, profile, captcha bypass or identity rotation.",
        "probes": probes, "media": media, "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "note": "Parameter and endpoint variants only. Hinted counts remain clues, never coverage.",
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "probes": len(probes),
                      "max_reply_count": max((p["reply_count"] for p in probes), default=0),
                      "media": media.get("attempted", False), "complete": False},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
