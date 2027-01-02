"""Read a public Dianping (大众点评) ranklist page's inline SSR state anonymously.

The 必吃榜/必玩榜/必住榜 ranklist pages embed window.__INITIAL_STATE__ with real
shop ids, names, categories, prices, scores and recommendation reasons. Shop
detail pages (/shop/<id>) and review pages (/shop/<id>/review) redirect to
verify.meituan.com or mlogin.dianping.com for anonymous clients, so this
adapter reads only the public ranklist discovery surface. It never logs in,
reads cookies/tokens/profiles, solves CAPTCHAs, or rotates identity. Raw HTML,
the exact state substring and the decoded result are saved with SHA-256
receipts. Shop discovery is real; reviews/comments are not available and the
result is always complete=false.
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


import argparse, datetime, hashlib, json, re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

SCHEMA = "research-dianping-rank-v1"
UA = ("Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Mobile Safari/537.36")
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*</script>", re.S)
DEFAULT_URL = "https://m.dianping.com/an/ranklist/musteat2023/page/index?cityid=1&ranktype=3"
VALID_RANKTYPES = {"3": "must_eat", "9": "must_play", "10": "must_stay"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, timeout: int, proxy: str | None) -> tuple[int, bytes, str]:
    request = Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    if proxy:
        import urllib.request as ur
        opener = ur.build_opener(ur.ProxyHandler({"http": proxy, "https": proxy}))
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(8_000_001), response.url
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read(8_000_001), response.url


def rank_type(url: str) -> str:
    qs = parse_qs(urlsplit(url).query)
    value = (qs.get("ranktype") or qs.get("rankType") or ["3"])[0]
    return VALID_RANKTYPES.get(value, "must_eat")


def decode_state(state: dict[str, Any]) -> dict[str, Any]:
    base = state.get("baseInfo") or {}
    shop = state.get("shopInfo") or {}
    ids = [v for v in (shop.get("shopIds") or []) if isinstance(v, (int, str))]
    rows = []
    for raw in (shop.get("shopList") or []):
        if not isinstance(raw, dict):
            continue
        rows.append({
            "shop_id": raw.get("shopId"),
            "shop_uuid": raw.get("shopUuid") or raw.get("uuid"),
            "shop_name": raw.get("shopName"),
            "category": raw.get("mainCategoryName"),
            "region": raw.get("mainRegionName"),
            "price": raw.get("price"),
            "five_score": raw.get("fiveScore"),
            "shop_star": raw.get("shopStar"),
            "rank_years": raw.get("inRankYearText"),
            "recommend_reasons": raw.get("recommendReasonList") or [],
            "shop_tags": raw.get("shopTags") or [],
            "pic_urls": raw.get("picUrlList") or [],
        })
    return {
        "city": base.get("cityName"),
        "rank_type": base.get("rankType"),
        "scene_id": base.get("sceneId"),
        "year": base.get("year"),
        "is_login": base.get("isLogin"),
        "shop_id_count": len(ids),
        "shop_ids": ids,
        "shop_rows": rows,
        "review": {
            "available": False,
            "complete": False,
            "note": (
                "Anonymous shop/review pages redirect to verify.meituan.com "
                "or mlogin.dianping.com. Only ranklist discovery is read here."),
        },
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "dianping-rank-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    transport_error = None
    status, html, final_url = None, b"", args.url
    try:
        status, html, final_url = fetch(args.url, args.timeout, args.proxy)
    except HTTPError as exc:
        status = exc.code
        final_url = str(getattr(exc, "url", None) or args.url)
        try:
            html = exc.read(8_000_001)
        except Exception:  # noqa: BLE001
            html = b""
        transport_error = {401: "NEED_LOGIN", 403: "PLATFORM_BLOCKED", 412: "PLATFORM_BLOCKED",
                           429: "RATE_LIMITED"}.get(status, f"http_{status}")
    except (URLError, TimeoutError, OSError) as exc:
        transport_error = f"transport:{type(exc).__name__}"
    (out / "ranklist.html").write_bytes(html)
    text = html.decode("utf-8", "replace")
    report: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "url": args.url,
        "final_url": final_url, "rank": rank_type(args.url),
        "key_used": False, "paid_calls": False, "cookies_read": False,
        "login_or_profile_read": False, "challenge_bypass": False,
        "page": {"http_status": status, "bytes": len(html), "sha256": sha256(html)},
    }
    if transport_error:
        report.update({"status": "failed", "error": transport_error})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": transport_error}, ensure_ascii=True))
        return 2
    match = STATE_RE.search(text)
    if status != 200 or not match:
        report.update({"status": "failed", "error": "initial_state_not_found",
                       "classified_as": "verify_or_login_shell" if "verify" in final_url or "login" in final_url else "unexpected_page"})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=True))
        return 1
    raw_state = match.group(1)
    (out / "initial-state.json").write_text(raw_state, encoding="utf-8")
    try:
        state = json.loads(raw_state)
    except (ValueError, TypeError):
        report.update({"status": "failed", "error": "state_decode_failed",
                       "state": {"chars": len(raw_state), "sha256": sha256(raw_state.encode("utf-8"))}})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "state_decode_failed"}, ensure_ascii=True))
        return 2
    decoded = decode_state(state)
    report.update({
        "status": "ok", "complete": False,
        "state": {"chars": len(raw_state), "sha256": sha256(raw_state.encode("utf-8"))},
        "discovery": decoded,
    })
    if not decoded["shop_ids"]:
        report["status"] = "partial"
        report["note"] = "state present but shop list empty"
    marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
                      "shop_id_count": decoded["shop_id_count"],
                      "shop_rows": len(decoded["shop_rows"]),
                      "complete": False, "sha256": sha256(html)}, ensure_ascii=True))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL,
                        help="public Dianping ranklist page URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=30)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
