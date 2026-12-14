"""Read public Kuaishou video metadata through the unsigned H5REST endpoint.

The share-page H5 endpoint /rest/wd/ugH5App/photo/simple/info accepts an
anonymous POST with a photoId and no cookie or login state. The adapter saves
the raw JSON, extracts public metadata and media URLs, and optionally records
the unsigned comment endpoint's typed boundary. No signature, token, user
cookie or browser profile is read or persisted. All results complete=false.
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
from pathlib import Path
from typing import Any
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-kuaishou-h5-photo-v1"
INFO = "https://c.kuaishou.com/rest/wd/ugH5App/photo/simple/info"
COMMENTS = "https://c.kuaishou.com/rest/wd/photo/comment/list"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
PHOTO_ID = re.compile(r"(?:short-video/|fw/photo/|photo/|photoId=|id=)([a-z0-9]{10,30})")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_photo_id(value: str) -> str | None:
    match = PHOTO_ID.search(value or "")
    if match:
        return match.group(1)
    if re.fullmatch(r"[a-z0-9]{10,30}", (value or "").strip()):
        return value.strip()
    return None


def post(url: str, body: dict[str, Any], referer: str, proxy: str | None,
         timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, data=json.dumps(body, separators=(",", ":")).encode("utf-8"),
                      headers={"User-Agent": UA, "Referer": referer,
                               "Origin": "https://c.kuaishou.com",
                               "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(20_000_001)
            return {"http_status": response.status, "raw": raw[:20_000_000], "error": None}
    except Exception as exc:
        return {"http_status": getattr(exc, "code", None), "raw": b"", "error": type(exc).__name__}


def normalize(payload: dict[str, Any]) -> dict[str, Any]:
    photo = payload.get("photo") if isinstance(payload.get("photo"), dict) else {}
    counts = payload.get("counts") if isinstance(payload.get("counts"), dict) else {}
    media = photo.get("mainMvUrls") or []
    covers = photo.get("coverUrls") or []
    return {
        "result": payload.get("result"), "photo_id": photo.get("photoId"),
        "caption": photo.get("caption"), "author": photo.get("userName"),
        "author_id": photo.get("userId"), "timestamp": photo.get("timestamp"),
        "duration_ms": photo.get("duration"),
        "view_count_hint": photo.get("viewCount"), "like_count_hint": photo.get("likeCount"),
        "comment_count_hint": photo.get("commentCount"),
        "share_count_hint": photo.get("shareCount"),
        "fan_count_hint": counts.get("fanCount"),
        "media_urls": [str(item)[:400] for item in media[:3]] if isinstance(media, list) else [],
        "cover_urls": [str(item)[:400] for item in covers[:3]] if isinstance(covers, list) else [],
        "error_msg": payload.get("error_msg"),
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    photo_id = parse_photo_id(args.url or args.photo_id or "")
    if not photo_id:
        raise ValueError("public_photo_id_required")
    out = Path(args.output_dir).resolve()
    marker = out / "kuaishou-photo-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    referer = f"https://c.kuaishou.com/fw/photo/{photo_id}"
    info_response = post(INFO, {"photoId": photo_id}, referer, args.proxy, args.timeout)
    info_path = out / "photo-info.json"
    info_path.write_bytes(info_response["raw"])
    payload: dict[str, Any] = {}
    if info_response["error"] is None:
        try:
            payload = json.loads(info_response["raw"].decode("utf-8"))
        except ValueError:
            info_response["error"] = "invalid_json"
    photo = normalize(payload)
    receipts = [{"kind": "photo_info", "url": INFO, "http_status": info_response["http_status"],
                 "bytes": len(info_response["raw"]), "raw_file": info_path.name,
                 "raw_sha256": hashlib.sha256(info_response["raw"]).hexdigest(),
                 "error": info_response["error"]}]
    comment_boundary = None
    if args.probe_comments:
        comment_response = post(COMMENTS, {"photoId": photo_id, "pcursor": "", "count": 20},
                                referer, args.proxy, args.timeout)
        comment_path = out / "comment-boundary.json"
        comment_path.write_bytes(comment_response["raw"])
        comment_boundary = {
            "url": COMMENTS, "http_status": comment_response["http_status"],
            "bytes": len(comment_response["raw"]), "raw_file": comment_path.name,
            "raw_sha256": hashlib.sha256(comment_response["raw"]).hexdigest(),
            "error": comment_response["error"],
            "classification": "site_signature_required" if comment_response["raw"] else "unknown",
        }
        receipts.append(comment_boundary)
    ok = str(photo.get("result")) == "1" and bool(photo.get("caption"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "photo_id": photo_id,
        "status": "ok" if ok else "failed", "photo": photo,
        "comment_boundary": comment_boundary, "receipts": receipts,
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "Public H5 metadata only; counts are service hints, not proof of full coverage.",
            "The comment endpoint requires a site-signed request and is recorded as a boundary, not bypassed.",
            "No user login, cookie, token, browser profile or challenge solving is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "photo_id")}, ensure_ascii=True))
    return 0 if ok else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--photo-id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--probe-comments", action="store_true")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 10 <= args.timeout <= 120:
        parser.error("timeout_10_120_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
