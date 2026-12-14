"""Read public Xianyu item descriptions through the anonymous MTOP gateway.

The gateway issues a short-lived _m_h5_tk token to an unauthenticated visitor.
That token stays in memory for this one request pair; only response data and
redacted request metadata are saved. No user cookie, login state or browser
profile is read. Results are bounded, complete=false, and price is a hint.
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
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from http.cookiejar import CookieJar

SCHEMA = "research-xianyu-item-mtop-v1"
API = "https://h5api.m.goofish.com/h5/mtop.taobao.idle.item.info/1.0/"
APP_KEY = "12574478"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
ITEM_ID = re.compile(r"(?:itemId|id)=(\d{6,20})")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_item_id(value: str) -> str | None:
    match = ITEM_ID.search(value or "")
    if match:
        return match.group(1)
    if (value or "").strip().isdigit():
        return value.strip()
    return None


def utc_ms() -> str:
    return str(int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000))


def fetch(url: str, proxy: str | None, timeout: int, jar: CookieJar) -> dict[str, Any]:
    handlers = [HTTPCookieProcessor(jar)]
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    request = Request(url, headers={"User-Agent": UA, "Referer": "https://h5.m.goofish.com/",
                                    "Accept": "application/json"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(10_000_001)
            return {"http_status": response.status, "raw": raw[:10_000_000], "error": None}
    except Exception as exc:
        return {"http_status": getattr(exc, "code", None), "raw": b"", "error": type(exc).__name__}


def call(item_id: str, proxy: str | None, timeout: int) -> tuple[dict[str, Any], dict[str, Any]]:
    jar = CookieJar()
    data = json.dumps({"itemId": item_id}, separators=(",", ":"), ensure_ascii=False)
    params = {"jsv": "2.7.2", "appKey": APP_KEY, "api": "mtop.taobao.idle.item.info",
              "v": "1.0", "type": "json", "dataType": "json"}
    handshake = fetch(API + "?" + urlencode({**params, "t": utc_ms(), "data": data}),
                      proxy, timeout, jar)
    token = ""
    for cookie in jar:
        if cookie.name == "_m_h5_tk":
            token = (cookie.value or "").split("_")[0]
            break
    if not token:
        return handshake, {"token_obtained": False, "sign": None}
    timestamp = utc_ms()
    sign = hashlib.md5(f"{token}&{timestamp}&{APP_KEY}&{data}".encode("utf-8")).hexdigest()
    response = fetch(API + "?" + urlencode({**params, "t": timestamp, "sign": sign, "data": data}),
                     proxy, timeout, jar)
    # The signature and token are deliberately not returned to the caller.
    return response, {"token_obtained": True, "sign": "<redacted>"}


def normalize(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    images = data.get("imageInfos") or []
    return {
        "item_id": data.get("itemId"),
        "title": data.get("title"),
        "description": data.get("description"),
        "price_hint": data.get("reservePrice") or data.get("reservePriceMoney"),
        "original_price_hint": data.get("originalPrice"),
        "seller_id": data.get("sellerId"),
        "city": data.get("city"), "province": data.get("prov"),
        "image_count": len(images) if isinstance(images, list) else 0,
        "images": [str(image)[:300] for image in images[:5]] if isinstance(images, list) else [],
        "publish_time": data.get("gmtCreate") or data.get("userModified"),
        "ret": payload.get("ret"),
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    item_id = parse_item_id(args.url or args.item_id or "")
    if not item_id:
        raise ValueError("public_item_id_required")
    out = Path(args.output_dir).resolve()
    marker = out / "xianyu-item-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    response, meta = call(item_id, args.proxy, args.timeout)
    raw_path = out / "item-info.json"
    raw_path.write_bytes(response["raw"])
    payload: dict[str, Any] = {}
    if response["error"] is None:
        try:
            payload = json.loads(response["raw"].decode("utf-8"))
        except ValueError:
            response["error"] = "invalid_json"
    item = normalize(payload)
    ok = bool(item.get("title") or item.get("description"))
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "item_id": item_id,
        "status": "ok" if ok else "failed", "item": item,
        "request_meta": meta, "receipts": [{
            "url": API.rsplit("/", 2)[0] + "/<api>", "http_status": response["http_status"],
            "bytes": len(response["raw"]), "raw_file": raw_path.name,
            "raw_sha256": hashlib.sha256(response["raw"]).hexdigest(),
            "error": response["error"]}],
        "complete": False, "authentication": "site_issued_anonymous_token_in_memory",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "A short-lived gateway token is obtained anonymously and used only in memory; no user cookie or login state is read.",
            "The chat area is login-gated and is not covered by this item-info adapter.",
            "Price and image counts are service hints; no completeness claim is made.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "item_id")}, ensure_ascii=True))
    return 0 if ok else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--item-id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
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
