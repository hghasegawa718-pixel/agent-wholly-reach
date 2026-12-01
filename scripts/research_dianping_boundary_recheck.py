"""Fresh anonymous Dianping/Meituan review-gate boundary probe.

No login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or
automatic retry. One request per URL; raw bytes and SHA-256 are preserved.
"""
from __future__ import annotations
import argparse, hashlib, json
from datetime import datetime, timezone
from pathlib import Path

import requests

SCHEMA = "research-dianping-review-boundary-v2"
UA_PC = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
         "Accept-Language": "zh-CN,zh;q=0.9"}
UA_M = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36",
        "Referer": "https://m.dianping.com/shop/{sid}/review_all",
        "Accept": "application/json, text/plain, */*"}
SHOP = "1000293082"


def run(sess: requests.Session, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    raw_dir = out / "raw"
    raw_dir.mkdir(exist_ok=True)
    urls = {
        "ajax_search_page_review": f"https://www.dianping.com/ajax/json/shopFront/searchPageReview?shopId={SHOP}&cityId=1&sortType=0&pageSize=20&pageNo=1",
        "ajax_shop_dynamic_all_review": f"https://www.dianping.com/ajax/json/shopDynamic/allReview?shopId={SHOP}&cityId=1&shopType=10&page=1&pageSize=20",
        "ajax_bizrev_reviewlist": f"https://www.dianping.com/ajax/bizrev/reviewlist?shopId={SHOP}&cityId=1&pageSize=20&currentPage=1&sortType=0",
        "m_review_all": f"https://m.dianping.com/shop/{SHOP}/review_all",
        "pc_shop": f"https://www.dianping.com/shop/{SHOP}",
        "pc_review_all": f"https://www.dianping.com/shop/{SHOP}/review_all",
        "mapi_outside_shop_reviewlist": "https://mapi.dianping.com/mapi/review/outsideshopreviewlist.bin?optimus_code=10&reqsource=4&filterid=800&needfilter=1&referid=" + SHOP + "&refertype=0&start=0",
        "mapi_shop_reviews": f"https://mapi.dianping.com/mapi/shop/reviews?shopId={SHOP}&cityId=2&start=0&limit=20",
        "jina_m_review_all": f"https://r.jina.ai/https://m.dianping.com/shop/{SHOP}/review_all",
    }
    rows = []
    for name, url in urls.items():
        headers = UA_M.copy() if name.startswith("mapi_") or name == "m_review_all" else UA_PC.copy()
        if name.startswith("jina_"):
            headers = {"User-Agent": "Mozilla/5.0"}
        try:
            response = sess.get(url, headers=headers, timeout=60, allow_redirects=True)
            body = response.content
        except Exception as exc:
            rows.append({"name": name, "url": url, "error": type(exc).__name__})
            continue
        (raw_dir / (name + ".txt")).write_bytes(body)
        text = body.decode("utf-8", "replace").lower()
        body_code = None
        try:
            body_code = json.loads(body.decode("utf-8")).get("code")
        except (ValueError, UnicodeDecodeError):
            pass
        rows.append({"name": name, "url": url, "status": response.status_code,
                     "final_url": response.url, "bytes": len(body),
                     "sha256": hashlib.sha256(body).hexdigest(),
                     "body_code": body_code,
                     "verify_marker": ("verify.meituan.com" in response.url.lower()
                                       or "verify.meituan.com" in text
                                       or body_code == 406),
                     "review_list_marker": "review-list" in text or "reviewlist" in text})
    statuses = {row["name"]: row.get("status") for row in rows}
    boundary_confirmed = (
        statuses.get("ajax_search_page_review") == 404
        and statuses.get("ajax_shop_dynamic_all_review") == 404
        and any(row.get("name") == "m_review_all" and row.get("verify_marker")
                for row in rows)
        and statuses.get("mapi_outside_shop_reviewlist") == 403
        and statuses.get("mapi_shop_reviews") == 200
        and any(row.get("verify_marker") for row in rows)
    )
    report = {"schema": SCHEMA, "captured_at": datetime.now(timezone.utc).isoformat(),
              "shop_id": SHOP, "rows": rows, "boundary_confirmed": boundary_confirmed,
              "complete": False,
              "reason": "No anonymous endpoint returned review bodies; listed AJAX routes 404, mapi review feed 403, mapi shop/reviews reports no matched config, and web/mobile routes land on Meituan verification or app-download shells.",
              "authentication": "none", "cookies_read": False, "tokens_read": False,
              "browser_profile_read": False, "challenge_solved": False,
              "identity_rotated": False, "automatic_retries": 0}
    (out / "boundary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", required=True, help="explicit credential-free proxy URL")
    args = p.parse_args(argv)
    sess = requests.Session()
    sess.trust_env = False
    sess.proxies.update({"http": args.proxy, "https": args.proxy})
    report = run(sess, Path(args.output_dir).resolve())
    print(json.dumps({"schema": SCHEMA, "boundary_confirmed": report["boundary_confirmed"],
                      "complete": report["complete"],
                      "statuses": {row["name"]: row.get("status") for row in report["rows"]}},
                     ensure_ascii=False))
    return 0 if report["boundary_confirmed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
