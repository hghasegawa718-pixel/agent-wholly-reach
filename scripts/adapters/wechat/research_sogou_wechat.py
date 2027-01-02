"""Read public Sogou WeChat search metadata without login or browser state.

Sogou's public WeChat index returns article titles, snippets, account names and
timestamps. Its /link redirect to mp.weixin.qq.com currently enters an
anti-spider gate in an anonymous session; this adapter records only the public
search metadata and an optional redirect classification. Transient link tokens
and redirect parameters never enter the receipt.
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
import html
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
import urllib.request
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-sogou-wechat-v1"
BASE = "https://weixin.sogou.com/weixin"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
UA_V2 = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
ITEM = re.compile(r'<li id="sogou_vr_\d+_box_\d+"[\s\S]*?</li>', re.I)
TITLE = re.compile(r"<h3>[\s\S]*?<a[^>]*>([\s\S]*?)</a>[\s\S]*?</h3>", re.I)
SUMMARY = re.compile(r'<p class="txt-info"[^>]*>([\s\S]*?)</p>', re.I)
ACCOUNT = re.compile(r'<span class="all-time-y2">([\s\S]*?)</span>', re.I)
STAMP = re.compile(r"timeConvert\('(\d+)'\)")
TOKEN = re.compile(r"(token=)[A-Za-z0-9]+", re.I)
URLTOKEN = re.compile(r"([?&]url=)[^&\"']+", re.I)

# 2026-12 Sogou WeChat redesign redirects /weixin to www.sogou.com/iweixin,
# a Next.js/RSC page whose result cards are <article class="result-card"> and
# whose title anchor is already a signed direct mp.weixin.qq.com URL.
IWEIXIN_CARD = re.compile(r'<article\s+class="result-card"[^>]*>[\s\S]*?</article>', re.I)
IWEIXIN_TITLE = re.compile(r'<a\b([^>]*linkid&quot;:&quot;title&quot;[^>]*)>([\s\S]*?)</a>', re.I)
IWEIXIN_SUMMARY = re.compile(r'linkid&quot;:&quot;summary&quot;[\s\S]*?<p\b[^>]*>([\s\S]*?)</p>', re.I)
IWEIXIN_META = re.compile(
    r'linkid&quot;:&quot;metainfo&quot;[\s\S]*?<span\b[^>]*>([\s\S]*?)</span>\s*'
    r'<span\b[^>]*>([\s\S]*?)</span>', re.I)
HREF_ATTR = re.compile(r'href\s*=\s*"([^"]*)"', re.I)


def modern_headers(referer: str | None = None) -> dict[str, str]:
    """Full browser fetch-metadata headers needed by the iweixin frontend."""
    h = {
        "User-Agent": UA_V2,
        "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
                   "image/avif,image/webp,image/apng,*/*;q=0.8,"
                   "application/signed-exchange;v=b3;q=0.7"),
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin", "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
        "sec-ch-ua": '"Chromium";v="142", "Microsoft Edge";v="142", "Not?A_Brand";v="24"',
        "sec-ch-ua-mobile": "?0", "sec-ch-ua-platform": '"Windows"',
    }
    if referer:
        h["Referer"] = referer
    return h


def parse_iweixin_items(raw: bytes) -> list[dict[str, Any]]:
    """Parse 2026-12 iweixin RSC result-card markup (direct WeChat links)."""
    text = raw.decode("utf-8", "replace")
    rows: list[dict[str, Any]] = []
    for card in IWEIXIN_CARD.findall(text):
        title_match = IWEIXIN_TITLE.search(card)
        if not title_match:
            continue
        attrs, title_html = title_match.group(1), title_match.group(2)
        href_match = HREF_ATTR.search(attrs)
        link = html.unescape(href_match.group(1)) if href_match else ""
        summary_match = IWEIXIN_SUMMARY.search(card)
        meta_match = IWEIXIN_META.search(card)
        title = scrub(title_html)
        rows.append({
            "title": title,
            "summary": scrub(summary_match.group(1)) if summary_match else None,
            "account": scrub(meta_match.group(1)) if meta_match else None,
            "timestamp": scrub(meta_match.group(2)) if meta_match else None,
            "publish_time": scrub(meta_match.group(2)) if meta_match else None,
            "url": link or None,
            "result_id": hashlib.sha256((title + "\n" + link).encode("utf-8")).hexdigest()[:16],
            "route": "iweixin_result_card",
        })
    return rows


def fetch_search(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    """Warm a fresh Sogou session and fetch the search page.

    The 2026-12 frontend answers a bare urllib request with an empty body or
    a captcha redirect; a session that first visits weixin.sogou.com/ (to get
    SNUID/SUV) plus full Sec-Fetch/sec-ch UA hints gets the real result-card
    HTML.  This is anonymous public-page reading; no user cookie is read.
    """
    try:
        import requests
    except Exception:  # pragma: no cover - requests is bundled with the runtime
        return fetch(url, proxy, timeout)
    session = requests.Session()
    session.trust_env = False
    proxies = {"http": proxy, "https": proxy} if proxy else None
    try:
        session.get("https://weixin.sogou.com/", headers=modern_headers(),
                    timeout=min(timeout, 15), proxies=proxies)
        response = session.get(url, headers=modern_headers("https://weixin.sogou.com/"),
                               timeout=timeout, proxies=proxies, allow_redirects=True)
        return {"http_status": response.status_code,
                "raw": response.content[:4_000_000],
                "location": None, "final_url": response.url,
                "error": (f"http_{response.status_code}" if response.status_code >= 400 else None)}
    except Exception as exc:  # noqa: BLE001
        return {"http_status": None, "raw": b"", "location": None,
                "final_url": None, "error": type(exc).__name__}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def scrub(value: str) -> str:
    text = re.sub(r"<!--.*?-->", "", value, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).replace("\xa0", " ").strip()


def redact(text: str) -> str:
    return TOKEN.sub(r"\1<redacted>", URLTOKEN.sub(r"\1<redacted>", text))


def request_headers() -> dict[str, str]:
    return {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9"}


def fetch(url: str, proxy: str | None, timeout: int, follow: bool = True) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = build_opener(*handlers)
    if not follow:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        handlers.append(NoRedirect())
        opener = build_opener(*handlers)
    request = Request(url, headers=request_headers())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000],
                    "location": response.headers.get("Location"), "error": None}
    except HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(65536),
                "location": exc.headers.get("Location"), "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"", "location": None,
                "error": type(exc).__name__}


def parse_items(raw: bytes) -> list[dict[str, Any]]:
    text = raw.decode("utf-8", "replace")
    rows: list[dict[str, Any]] = []
    for block in ITEM.findall(text):
        title_match = TITLE.search(block)
        if not title_match:
            continue
        summary_match = SUMMARY.search(block)
        account_match = ACCOUNT.search(block)
        stamp = STAMP.search(block)
        rows.append({
            "title": scrub(title_match.group(1)),
            "summary": scrub(summary_match.group(1)) if summary_match else None,
            "account": scrub(account_match.group(1)) if account_match else None,
            "timestamp": int(stamp.group(1)) if stamp else None,
            "result_id": hashlib.sha256(title_match.group(1).encode("utf-8")).hexdigest()[:16],
        })
    return rows


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    if not 1 <= args.pages <= 10:
        raise ValueError("pages_1_10_required")
    out = Path(args.output_dir).resolve()
    marker = out / "sogou-wechat-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    pages: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    first_link: str | None = None
    last_route = "sogou_wechat_legacy"
    terminal_stop: str | None = None
    for page_no in range(1, args.pages + 1):
        url = BASE + "?" + urlencode({"type": 2, "s_from": "input", "query": args.query,
                                      "ie": "utf8", "page": page_no,
                                      "_sug_": "n", "_sug_type_": ""})
        response = fetch_search(url, args.proxy, args.timeout)
        raw_text = response["raw"].decode("utf-8", "replace")
        if first_link is None:
            link_match = re.search(r'href="(/link\?url=[^"]+)"', raw_text)
            if link_match:
                first_link = link_match.group(1).replace("&amp;", "&")
        path = out / f"search-page-{page_no}.html"
        path.write_text(redact(raw_text), encoding="utf-8")
        batch = parse_iweixin_items(response["raw"])
        route = "iweixin_result_card" if batch else "sogou_wechat_legacy"
        if batch:
            last_route = route
        if not batch:
            batch = parse_items(response["raw"])
            if batch:
                last_route = route
        fresh = 0
        for row in batch:
            key = row["result_id"]
            if key and key not in seen:
                seen.add(key)
                rows.append(row)
                fresh += 1
        low_html = raw_text.lower()
        final_url = response.get("final_url") or ""
        challenge_detected = bool(
            response["http_status"] == 200
            and not batch
            and (
                len(response["raw"]) == 0
                or "/captcha/" in final_url
                or "antispider" in low_html
                or "seccode" in low_html
                or "验证码" in raw_text
            )
        )
        page_error = response["error"] or ("PLATFORM_BLOCKED" if challenge_detected else None)
        if page_error:
            if challenge_detected or str(page_error) in ("http_403", "http_412"):
                terminal_stop = "PLATFORM_BLOCKED"
            elif str(page_error) == "http_429":
                terminal_stop = "RATE_LIMITED"
            elif str(page_error) == "http_401":
                terminal_stop = "NEED_LOGIN"
            else:
                terminal_stop = str(page_error)
        pages.append({"page": page_no, "url": url, "http_status": response["http_status"],
                      "final_url": final_url, "route": route,
                      "rows": len(batch), "new": fresh, "bytes": len(response["raw"]),
                      "raw_sha256": sha256(response["raw"]), "error": page_error,
                      "challenge_detected": challenge_detected, "file": path.name})
        if not batch:
            break
    boundary: dict[str, Any] = {"checked": False}
    if args.probe_redirect and rows:
        # The raw first link stays in memory only; no token is retained.
        if first_link:
            redirect = fetch("https://weixin.sogou.com" + first_link, args.proxy,
                             args.timeout, follow=False)
            raw_location = redirect.get("location") or ""
            boundary = {"checked": True, "http_status": redirect["http_status"],
                        "classification": "antispider" if "antispider" in raw_location
                        else "mp_weixin" if "mp.weixin.qq.com" in raw_location else "other",
                        "location_sha256": sha256(raw_location.encode("utf-8")),
                        "location_value_persisted": False}
    fallback_meta = None
    recovered_by_fallback = False
    if not rows:
        # Sogou captcha/antispider: automatically switch to Baidu's
        # site:mp.weixin.qq.com public index in an isolated child output dir.
        fallback_dir = out / "baidu-wechat-fallback"
        fallback_meta = {"route": "baidu_wechat_search", "started": True}
        try:
            fallback_dir.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("research_wechat_search_baidu.py")),
                 "--query", args.query, "--pages", str(min(max(args.pages, 1), 10)),
                 "--timeout", str(args.timeout), "--resolve", "0", "--output-dir", str(fallback_dir)],
                capture_output=True, text=True, timeout=args.timeout + 20)
            fallback_marker = fallback_dir / "wechat-search-baidu-result.json"
            data = json.loads(fallback_marker.read_text(encoding="utf-8")) if fallback_marker.exists() else {}
            fallback_rows = data.get("results") or []
            if fallback_rows:
                rows = fallback_rows
                recovered_by_fallback = True
                last_route = "public Baidu site:mp.weixin.qq.com index"
                fallback_meta.update(ok=True, rows=len(fallback_rows), status=data.get("status"))
            else:
                fallback_meta.update(ok=False, rows=0, status=data.get("status"), returncode=proc.returncode)
        except Exception as exc:  # noqa: BLE001
            fallback_meta.update(ok=False, error=type(exc).__name__)
    stop_reason = None
    if not rows:
        if terminal_stop:
            stop_reason = terminal_stop
        elif any(p.get("challenge_detected") for p in pages):
            stop_reason = "PLATFORM_BLOCKED"
        elif pages and pages[-1].get("error"):
            stop_reason = str(pages[-1]["error"])
    elif terminal_stop and not recovered_by_fallback:
        stop_reason = terminal_stop
    status = (("partial" if terminal_stop and not recovered_by_fallback else "ok") if rows else "failed")
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "query": args.query,
        "status": status, "source": "Sogou WeChat public web index",
        "route": last_route, "pages": pages, "results": rows, "results_returned": len(rows),
        "stop_reason": stop_reason, "fallback": fallback_meta,
        "redirect_boundary": boundary, "complete": False,
        "authentication": "none", "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "This is a third-party public index, not the official WeChat search API.",
            "Only search metadata is read; article bodies behind Sogou /link are outside this route.",
            "Transient link tokens and redirect URLs are redacted or hashed, never persisted as values.",
            "Result counts are page samples and do not prove exhaustive coverage.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "results_returned", "stop_reason", "pages", "redirect_boundary")}, ensure_ascii=True))
    return 0 if result["status"] in ("ok", "partial") else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--probe-redirect", action="store_true")
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout_5_120_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
