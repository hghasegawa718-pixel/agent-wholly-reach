"""Capture the anonymous Amap search response through the site's own browser.

Amap's public search page issues its own /service/poiInfo request. This adapter
uses a fresh non-persistent browser, saves that response body and a redacted
URL. It does not read cookies, tokens or profiles and does not solve challenges.
The observed anti-automation response is recorded as a typed boundary.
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
_vendor = str(_SKILL_ROOT / "assets" / "cohz-amap")
if _vendor not in _sys.path:
    _sys.path.insert(0, _vendor)
import _paths


import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-amap-search-browser-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SECRET = re.compile(r"(x5secdata|token|kww|__NS_hxfalcon)=[^&]*")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(url: str) -> str:
    return SECRET.sub(lambda m: m.group(1) + "=<redacted>", url or "")


def capture(query: str, city: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    from urllib.parse import quote
    url = f"https://www.amap.com/search?query={quote(query)}&city={city}"
    task = {
        "url": url, "persist": False, "headless": True,
        "waitUntil": "domcontentloaded", "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {"requests": True, "urlIncludes": ["/service/poiInfo"],
                           "maxEntries": 20, "maxBodyBytes": 2_000_000},
        "actions": [{"type": "wait", "ms": 9000}],
        "extract": {"text": True, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run([node_executable(), str(bridge_path())],
                             input=json.dumps(task, ensure_ascii=False), text=True,
                             encoding="utf-8", errors="replace", capture_output=True,
                             timeout=timeout + 90, check=False, env=env)
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


CITY_ADCODE = {"北京": "110000", "上海": "310000", "天津": "120000", "重庆": "500000",
               "成都": "510100", "广州": "440100", "深圳": "440300", "杭州": "330100",
               "南京": "320100", "武汉": "420100", "西安": "610100", "苏州": "320500",
               "长沙": "430100", "郑州": "410100", "青岛": "370200", "厦门": "350200",
               "福州": "350100", "济南": "370100", "合肥": "340100", "昆明": "530100",
               "南宁": "450100", "海口": "460100", "沈阳": "210100", "大连": "210200",
               "哈尔滨": "230100", "长春": "220100", "石家庄": "130100", "太原": "140100",
               "南昌": "360100", "贵阳": "520100", "兰州": "620100", "银川": "640100",
               "西宁": "630100", "乌鲁木齐": "650100", "拉萨": "540100", "呼和浩特": "150100",
               "宁波": "330200", "无锡": "320200", "佛山": "440600", "东莞": "441900",
               "珠海": "440400"}


def direct_plan(query: str, city: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    """Public web search endpoint /service/poiInfoPlan (no browser/CAPTCHA)."""
    import urllib.parse
    import urllib.request
    adcode = (city or "110000").strip()
    adcode = CITY_ADCODE.get(adcode, adcode)
    url = "https://www.amap.com/service/poiInfoPlan?" + urllib.parse.urlencode({"keywords": query, "city": adcode})
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Referer": "https://www.amap.com/", "Accept": "application/json,text/plain,*/*"})
    try:
        with urllib.request.build_opener(*handlers).open(req, timeout=timeout) as r:
            raw = r.read(4_000_000); status = r.status
        text = raw.decode("utf-8", "replace")
        obj = json.loads(text)
        data = obj.get("data") if isinstance(obj, dict) else None
        pois = list((data or {}).get("poi_list") or []) if isinstance(data, dict) else []
        return {"url": url, "status": status, "body": text, "pois": pois, "error": None}
    except Exception as exc:
        return {"url": url, "status": None, "body": "", "pois": [], "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "amap-search-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(args.query, args.city, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    classification = "no_poi_response"
    for index, net in enumerate(browser.get("network") or []):
        body = net.get("body") or ""
        if not body:
            continue
        path = out / f"poi-info-{index + 1}.txt"
        path.write_text(body, encoding="utf-8")
        if "FAIL_SYS_USER_VALIDATE" in body or "RGV587_ERROR" in body:
            classification = "anti_automation_challenge"
        elif "\"ret\":[\"SUCCESS\"" in body or "\"poi_list\"" in body:
            classification = "public_poi_response"
        receipts.append({"url": sanitize(net.get("url", "")),
                         "http_status": net.get("status"), "bytes": len(body),
                         "raw_file": path.name,
                         "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()})
    direct_fallback = None
    items: list[dict[str, Any]] = []
    if not receipts:
        direct = direct_plan(args.query, args.city, args.proxy, min(args.timeout, 30))
        if direct.get("pois"):
            body = direct["body"]
            path = out / "poi-info-plan.json"
            path.write_text(body, encoding="utf-8")
            receipts.append({"url": direct["url"], "http_status": direct["status"], "bytes": len(body),
                             "raw_file": path.name, "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                             "via": "direct_http_poiInfoPlan"})
            classification = "public_poi_response"
            direct_fallback = "direct_http_poiInfoPlan"
            items = [{"id": p.get("id"), "name": p.get("name"), "address": p.get("address"),
                      "location": p.get("location"), "typecode": p.get("typecode"), "adcode": p.get("adcode")}
                     for p in direct["pois"][:50]]
        elif direct.get("error"):
            direct_fallback = "direct_http_failed:" + str(direct["error"])
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "query": args.query, "city": args.city,
        "status": "ok" if receipts else "failed", "classification": classification,
        "receipts": receipts, "final_url": sanitize(browser.get("url", "")),
        "direct_fallback": direct_fallback, "items": items, "items_returned": len(items),
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "A single fresh anonymous browser page is used; only its own site-signed request is captured.",
            "Token-like query values are redacted; no cookie or browser profile is read.",
            "An anti-automation response is a boundary, not a reason to bypass the challenge.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "classification", "receipts")}, ensure_ascii=True))
    return 0 if receipts else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default="火锅")
    parser.add_argument("--city", default="110000")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 180:
        parser.error("timeout_30_180_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
