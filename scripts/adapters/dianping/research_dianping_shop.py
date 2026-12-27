#!/usr/bin/env python3
"""Read public mobile Dianping shop info (no login) from m.dianping.com/shop/<id>.

The mobile shop page embeds a window.__xhrCache__ JSON map; the
mapi/base/unify/shop.bin entry carries name, category, region, price, rating,
component scores, rank title and business hours.  Review bodies are NOT in
this payload and the review endpoint redirects to login, so this adapter
returns shop details only and explicitly says reviews_available=false.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-dianping-shop-v1"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def extract_shop_id(value: str) -> str:
    m = re.search(r"/shop/([A-Za-z0-9]+)", value or "")
    if m:
        return m.group(1)
    m = re.fullmatch(r"[A-Za-z0-9]+", (value or "").strip())
    return m.group(0) if m else ""


def parse_shop_html(page: str) -> dict[str, Any]:
    m = re.search(r"window\.__xhrCache__\s*=\s*", page)
    if not m:
        return {"ok": False, "reason": "xhrCache_missing", "login_redirect": "mlogin" in page[:4000]}
    try:
        cache, _ = json.JSONDecoder().raw_decode(page[m.end():])
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": f"xhrCache_parse_error:{type(exc).__name__}"}
    # Prefer the full mapi/base/unify/shop.bin payload over the thinner
    # wxmapi/shop/shopinfo payload (which only carries name/shopId).
    items = list((cache or {}).items())
    items.sort(key=lambda kv: 0 if "shop.bin" in kv[0] else 1)
    for key, val in items:
        if "shop.bin" not in key and "wxmapi/shop/shopinfo" not in key:
            continue
        data = (val or {}).get("data") if isinstance(val, dict) else None
        if not isinstance(data, dict):
            continue
        # mapi/base/unify/shop.bin returns fields directly; shopinfo nests shopInfo.
        d = data if "name" in data or "avgPrice" in data else data.get("shopInfo") or {}
        if not isinstance(d, dict) or not (d.get("name") or d.get("shopName")):
            continue
        name = d.get("name") or d.get("shopName")
        rank = d.get("rank") or {}
        extras = ((d.get("shopExtraInfo") or {}).get("shopExtraInfos") or [])
        return {
            "ok": True, "shop_id": str(d.get("id") or d.get("shopId") or d.get("shopUuid") or ""),
            "shop_uuid": d.get("shopUuid") or d.get("shopuuid"),
            "name": name, "branch_name": d.get("branchName"),
            "category": d.get("categoryName"), "region": d.get("regionName"),
            "avg_price": d.get("avgPrice"), "price_text": d.get("priceText"),
            "rating": d.get("shopPowerRate"), "rating_10": d.get("shopPower"),
            "score_text_list": d.get("scoreTextList") or [],
            "address": d.get("address"), "rank_title": rank.get("title") if isinstance(rank, dict) else None,
            "business_hours": [x.get("value") for x in extras if isinstance(x, dict) and x.get("name") == "营业时间"],
            "business_status": (d.get("bizStatusTime") or {}).get("bizStatus") if isinstance(d.get("bizStatusTime"), dict) else None,
            "pic_count": d.get("picCount") or d.get("picCountStr"), "video_count": d.get("videoCountStr"),
            "shop_tag": d.get("shopTag"), "dish_tags": d.get("dishTags"),
        }
    return {"ok": False, "reason": "shop_payload_missing"}


def _fetch(url: str, timeout: int) -> dict[str, Any]:
    try:
        import requests
        r = requests.get(url, headers={
            "User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml",
        }, timeout=timeout, allow_redirects=True)
        return {"status": r.status_code, "url": r.url, "raw": r.content[:3_000_000], "error": None}
    except Exception as exc:  # noqa: BLE001
        # stdlib fallback if requests is unavailable or fails on a proxy quirk
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return {"status": getattr(resp, "status", None), "url": resp.geturl(),
                        "raw": resp.read(3_000_000), "error": None}
        except Exception as exc2:  # noqa: BLE001
            return {"status": getattr(exc2, "code", None), "url": "", "raw": b"",
                    "error": f"{type(exc2).__name__}: {exc2}"[:200]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shop-id", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=25)
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    sid = extract_shop_id(args.shop_id or args.url)
    if not sid:
        raise SystemExit("shop id or /shop/<id> URL required")
    url = f"https://m.dianping.com/shop/{sid}"
    got = _fetch(url, args.timeout)
    raw = got["raw"]
    page = raw.decode("utf-8", "replace")
    parsed = parse_shop_html(page)
    # Alphanumeric shop UUID pages may only carry shopinfo(name/id); the
    # numeric shop id page carries the full shop.bin payload (price/scores).
    numeric_id = str(parsed.get("shop_id") or "")
    if parsed.get("ok") and parsed.get("avg_price") is None and numeric_id.isdigit() and numeric_id != sid:
        got2 = _fetch(f"https://m.dianping.com/shop/{numeric_id}", args.timeout)
        parsed2 = parse_shop_html(got2["raw"].decode("utf-8", "replace"))
        if parsed2.get("ok"):
            parsed, got, raw, page = parsed2, got2, got2["raw"], got2["raw"].decode("utf-8", "replace")
    login_redirect = "mlogin" in (got.get("url") or "") or "smslogin" in (got.get("url") or "")
    result = {
        "schema": SCHEMA, "retrieved_at": _now(), "input_shop_id": sid, "request_url": url,
        "final_url": got.get("url"), "http_status": got.get("status"),
        "sha256": hashlib.sha256(raw).hexdigest() if raw else None, "bytes": len(raw),
        "status": "ok" if parsed.get("ok") else ("login_required" if login_redirect else "failed"),
        "login_required": login_redirect, "error": got.get("error"), "shop": parsed if parsed.get("ok") else None,
        "reason": None if parsed.get("ok") else parsed.get("reason"),
        "reviews_available": False, "reviews_note": "m.dianping.com/review/<id> redirects to mlogin; review bodies require a session",
        "authentication": "none: anonymous mobile shop page", "cookies_read": False, "complete": False,
    }
    (out / "dianping-shop-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "login_required", "shop", "reason")}, ensure_ascii=False))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
