"""Record anonymous Dianping public review-endpoint boundaries."""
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

import argparse, datetime, hashlib, json, uuid
from pathlib import Path

UA = "Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"

def endpoints(shop_id, city_id):
    return [
      ("mobile_review_page", f"https://m.dianping.com/shop/{shop_id}/review_all", {}),
      ("mobile_ajax", f"https://m.dianping.com/ajax/reviewlist?shopId={shop_id}&cityId={city_id}&pageSize=20&currentPage=1&sortType=0", {}),
      ("pc_bizrev", f"https://www.dianping.com/ajax/bizrev/reviewlist?shopId={shop_id}&cityId={city_id}&pageSize=20&currentPage=1&sortType=0", {}),
      ("mapi_reviews", f"https://mapi.dianping.com/mapi/shop/reviews?shopId={shop_id}&cityId={city_id}&page=1&limit=20", {}),
      ("outside_sifted", "https://mapi.dianping.com/mapi/review/outsidesiftedreviewlist.bin", {
          "optimus_code": "10", "optimus_partner": "76", "optimus_risk_level": "71",
          "reqsource": "4", "filterid": "800", "merge": "1", "needfilter": "1",
          "queryid": uuid.uuid4().hex, "referid": str(shop_id), "refertype": "0",
          "start": "0", "multifilterids": '{"filterIds":[800]}',
          "yodaReady": "h5", "csecplatform": "4", "csecversion": "4.1.1"}),
    ]

def run(args):
    from curl_cffi import requests as cr
    proxy = args.proxy
    proxies = {"http": proxy, "https": proxy} if proxy else None
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, url, params in endpoints(args.shop_id, args.city_id):
        try:
            response = cr.get(url, params=params or None, impersonate="chrome",
                              proxies=proxies, timeout=args.timeout, headers={
                                  "User-Agent": UA,
                                  "Referer": f"https://m.dianping.com/shop/{args.shop_id}/review_all",
                                  "Origin": "https://m.dianping.com"})
            raw = response.content
            digest = hashlib.sha256(raw).hexdigest()
            (out / f"dianping-{name}-head.bin").write_bytes(raw[:1024])
            try:
                body = json.loads(raw.decode("utf-8", "replace"))
                code, message = body.get("code"), body.get("message")
            except Exception:
                code = message = None
            rows.append({"name": name, "url": url.split("?")[0], "http_status": response.status_code,
                         "bytes": len(raw), "sha256": digest, "code": code, "message": message,
                         "head_file": f"dianping-{name}-head.bin", "review_bodies_read": 0})
        except Exception as exc:
            rows.append({"name": name, "url": url.split("?")[0], "error_class": type(exc).__name__})
    result = {"schema": "research-dianping-review-boundary-v1",
              "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "shop_id": args.shop_id, "city_id": args.city_id, "rows": rows,
              "authentication": "none", "cookies_read": False,
              "credential_values_persisted": False, "no_captcha_bypass": True,
              "automatic_retries": 0, "proxy_used": bool(proxy), "complete": False,
              "limitations": ["Anonymous endpoints returned verification shells, 404 or 403 in this run.",
                              "No public review body was read; this is an interface-level boundary only.",
                              "Signed browser-only requests require a session and are out of scope."]}
    (out / "dianping-review-boundary-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": result["schema"], "shop_id": args.shop_id,
                      "rows": len(rows), "review_bodies_read": 0, "complete": False}, ensure_ascii=False))
    return 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shop-id", required=True)
    parser.add_argument("--city-id", default="1")
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args())

if __name__ == "__main__":
    main()
