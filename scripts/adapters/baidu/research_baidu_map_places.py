"""Read public Baidu Map POI search results, ratings and visible comments.

The endpoint used by the public map web page returns JSON with place details,
rating hints and a small visible comment sample. This adapter reads only that
anonymous public endpoint; no user cookie, token, login state or browser
profile is used. Counts remain hints and every sample is complete=false.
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
import base64
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-baidu-map-places-v1"
ENDPOINT = "https://map.baidu.com/?"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")

CITY_CODES: dict[str, str] = {
    "北京": "131", "上海": "289", "广州": "257", "深圳": "340", "佛山": "138",
    "东莞": "119", "珠海": "140", "中山": "187", "惠州": "301", "江门": "302",
    "汕头": "303", "湛江": "198", "天津": "332", "重庆": "132", "成都": "75",
    "杭州": "179", "南京": "315", "武汉": "218", "西安": "233", "苏州": "224",
    "长沙": "158", "郑州": "268", "青岛": "236", "大连": "167", "厦门": "194",
    "宁波": "180", "无锡": "317", "合肥": "127", "福州": "300", "济南": "288",
    "沈阳": "58", "哈尔滨": "48", "昆明": "104", "南宁": "261", "贵阳": "146",
    "海口": "125", "长春": "53", "石家庄": "150", "太原": "176", "南昌": "163",
    "兰州": "36", "乌鲁木齐": "92", "香港": "2912", "澳门": "2911",
}


def resolve_city_code(city: str) -> str:
    raw = str(city or "131").strip()
    if raw.isdigit():
        return raw
    stripped = raw[:-1] if raw.endswith("市") and len(raw) > 1 else raw
    return CITY_CODES.get(raw) or CITY_CODES.get(stripped) or raw


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={"User-Agent": UA, "Referer": "https://map.baidu.com/",
                                    "Accept": "application/json,text/plain,*/*"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(30_000_001)
            return {"http_status": response.status, "raw": raw[:30_000_000], "error": None}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "error": type(exc).__name__}


def decode_text(value: Any) -> Any:
    if not isinstance(value, str) or not value or len(value) % 4 or not re.fullmatch(r"[A-Za-z0-9+/=]+", value):
        return value
    try:
        decoded = base64.b64decode(value, validate=True).decode("utf-8")
    except Exception:
        return value
    return decoded or value


def normalize(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    places: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    for row in payload.get("content") or []:
        if not isinstance(row, dict):
            continue
        detail = row.get("ext", {}).get("detail_info") if isinstance(row.get("ext"), dict) else {}
        detail = detail if isinstance(detail, dict) else {}
        uid = detail.get("uid") or row.get("uid")
        name = row.get("name")
        places.append({
            "uid": uid, "name": name, "address": row.get("addr") or detail.get("address"),
            "overall_rating": detail.get("overall_rating"),
            "comment_count_hint": detail.get("comment_num"),
            "tags": [tag.get("name") for tag in (detail.get("poi_tags") or {}).get("new_content_tag", {}).get("tag", [])
                     if isinstance(tag, dict) and tag.get("name")],
        })
        for comment in detail.get("comments") or []:
            if not isinstance(comment, dict):
                continue
            comments.append({
                "place_uid": uid, "place_name": name,
                "author": decode_text(comment.get("user_name")) or comment.get("author") or comment.get("cn_name"),
                "body": decode_text(comment.get("content")),
                "rating": comment.get("overall_rating"),
                "time": comment.get("time") or comment.get("date"),
            })
    return places, comments


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    if not 1 <= args.pages <= 20:
        raise ValueError("pages_1_20_required")
    out = Path(args.output_dir).resolve()
    marker = out / "baidu-map-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    pages: list[dict[str, Any]] = []
    places: list[dict[str, Any]] = []
    comments: list[dict[str, Any]] = []
    seen_places: set[str] = set()
    seen_comments: set[str] = set()
    city_code = resolve_city_code(args.city)
    for page in range(args.pages):
        params = {"qt": "s", "wd": args.query, "c": city_code, "pn": page * 20, "nn": 0}
        url = ENDPOINT + urlencode(params)
        response = fetch(url, args.proxy, args.timeout)
        raw_path = out / f"search-{page + 1}.json"
        raw_path.write_bytes(response["raw"])
        payload = None
        if response["error"] is None:
            try:
                payload = json.loads(response["raw"].decode("utf-8"))
            except ValueError:
                response["error"] = "invalid_json"
        batch_places, batch_comments = normalize(payload or {})
        anti_session = ((payload or {}).get("result") or {}).get("anti_session")
        challenge_detected = bool(
            isinstance(anti_session, dict) and anti_session.get("need_recaptcha")
        )
        if challenge_detected and not batch_places and response["error"] is None:
            response["error"] = "PLATFORM_BLOCKED"
        fresh_places = 0
        for row in batch_places:
            key = str(row.get("uid") or row.get("name") or "")
            if key and key not in seen_places:
                seen_places.add(key); places.append(row); fresh_places += 1
        fresh_comments = 0
        for row in batch_comments:
            key = "|".join(str(row.get(x) or "") for x in ("place_uid", "author", "body"))
            if key not in seen_comments:
                seen_comments.add(key); comments.append(row); fresh_comments += 1
        pages.append({"page": page + 1, "url": url, "http_status": response["http_status"],
                      "bytes": len(response["raw"]),
                      "raw_sha256": hashlib.sha256(response["raw"]).hexdigest(),
                      "places": len(batch_places), "new_places": fresh_places,
                      "comments": len(batch_comments), "new_comments": fresh_comments,
                      "challenge_detected": challenge_detected,
                      "error": response["error"]})
        if not batch_places:
            break
    stop_reason = None
    if not places:
        if any(p.get("challenge_detected") for p in pages):
            stop_reason = "PLATFORM_BLOCKED"
        elif pages and pages[-1].get("error"):
            stop_reason = str(pages[-1]["error"])
    amap_fallback = None
    if not places and any(p.get("challenge_detected") or p.get("error") for p in pages):
        # Baidu Maps anti-bot / reCAPTCHA: switch to Amap browser search as an
        # independent second source and keep its full receipt for cross-checking.
        amap_dir = out / "amap-browser-fallback"
        amap_script = Path(__file__).resolve().parents[1] / "amap" / "research_amap_search_browser.py"
        try:
            amap_dir.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [sys.executable, str(amap_script), "--query", args.query,
                 "--output-dir", str(amap_dir), "--timeout", "90"],
                capture_output=True, text=True, timeout=120)
            marker_amap = amap_dir / "amap-search-result.json"
            payload = json.loads(marker_amap.read_text(encoding="utf-8")) if marker_amap.exists() else {}
            amap_fallback = {"route": "research_amap_search_browser.py", "returncode": proc.returncode,
                             "status": payload.get("status"), "receipt": payload}
        except Exception as exc:  # noqa: BLE001
            amap_fallback = {"route": "research_amap_search_browser.py", "returncode": None,
                             "error": type(exc).__name__}
    cross_source_ok = bool(amap_fallback and amap_fallback.get("status") == "ok"
                           and (amap_fallback.get("receipt") or {}).get("items"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "query": args.query,
        "city": args.city, "city_code": city_code,
        "status": "ok" if (places or cross_source_ok) else "failed",
        "stop_reason": None if cross_source_ok else stop_reason, "pages": pages,
        "via": "amap_cross_source" if cross_source_ok and not places else "baidu_map",
        "amap_fallback": amap_fallback,
        "places": places, "places_returned": len(places),
        "comments": comments, "comments_returned": len(comments),
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "This is a public map search projection; ratings, comment counts and tags are service hints.",
            "The visible comment array is a bounded sample, not a full review tree.",
            "No user login, cookie, token, browser profile or challenge-solving is performed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "city_code", "places_returned", "comments_returned", "stop_reason")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--city", default="131")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--pages", type=int, default=1)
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
