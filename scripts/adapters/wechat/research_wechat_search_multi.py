#!/usr/bin/env python3
"""Multi-engine WeChat Official Account article search (anonymous).

Sogou's WeChat index (``research_sogou_wechat.py``) frequently returns a
verification page.  General search engines index ``mp.weixin.qq.com/s`` article
pages independently.  This adapter probes public site-restricted indexes and
keeps only canonical WeChat article URLs.  When a result title is the generic
"WeChat public platform" placeholder, it can optionally fetch the article's
public ``og:title`` to verify relevance — no login, cookies or profiles.

Inspired by the approach documented by ChenyuHeee/scrape-hub (Bing / Baidu /
360 site search for mp.weixin.qq.com), implemented here with stdlib only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = "research-wechat-search-multi-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
MP_HOST = "mp.weixin.qq.com"
TOKEN_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]{2,}")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _http(url: str, timeout: int, proxy: str | None = None,
          accept_language: str = "zh-CN,zh;q=0.9,en;q=0.5") -> dict:
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "*/*", "Accept-Language": accept_language,
    })
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = resp.read(5_000_000)
            return {"status": getattr(resp, "status", None), "url": resp.geturl(),
                    "bytes": data, "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"status": getattr(exc, "code", None), "url": None, "bytes": b"",
                "error": f"{type(exc).__name__}: {exc}"[:240]}


def _is_article_url(url: str) -> bool:
    try:
        u = urllib.parse.urlsplit(url)
    except Exception:  # noqa: BLE001
        return False
    if (u.hostname or "").lower() != MP_HOST:
        return False
    if u.path.startswith("/cgi-bin/") or "loginpage" in u.path:
        return False
    return u.path == "/s" or u.path.startswith("/s/")


def _norm_url(url: str) -> str:
    url = html.unescape(url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    try:
        u = urllib.parse.urlsplit(url)
        pairs = urllib.parse.parse_qsl(u.query, keep_blank_values=True)
        if u.path.rstrip("/") == "/s":
            keep = [(k, v) for k, v in pairs
                    if k in {"__biz", "mid", "idx", "sn", "chksm", "scene"}]
            q = urllib.parse.urlencode(keep)
        else:
            q = ""
        return urllib.parse.urlunsplit(("https", MP_HOST, u.path, q, ""))
    except Exception:  # noqa: BLE001
        return url


def _clean_text(value: str) -> str:
    value = re.sub(r"<script.*?</script>|<style.*?</style>", " ", value or "",
                   flags=re.S | re.I)
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def _tokens(query: str) -> list[str]:
    toks = [t.lower() for t in TOKEN_RE.findall(query or "")]
    # Ignore common site/operator noise and one-character particles.
    stop = {"site", "mp", "weixin", "qq", "com", "http", "https", "www", "的", "和", "与"}
    return [t for t in dict.fromkeys(toks) if t not in stop]


def _relevant(text: str, tokens: list[str]) -> bool:
    if not tokens:
        return True
    low = (text or "").lower()
    return any(tok in low for tok in tokens)


def _bing_rss(query: str, limit: int, timeout: int, proxy: str | None) -> tuple[list[dict], dict]:
    items: list[dict] = []
    receipts: list[dict] = []
    # US market keeps the RSS endpoint stable; CN/Sogou frequently returns
    # verification or unrelated defaults.
    variants = [f"site:{MP_HOST} {query}", f"{MP_HOST}/s {query}"]
    for qi, q in enumerate(variants):
        url = "https://www.bing.com/search?" + urllib.parse.urlencode({
            "q": q, "format": "rss", "count": "30", "setlang": "en-US",
            "cc": "US", "mkt": "en-US",
        })
        got = _http(url, timeout, proxy, accept_language="en-US,en;q=0.9")
        raw = got.get("bytes") or b""
        rec = {"engine": "bing_rss_us", "variant": qi, "url": url[:400],
               "http_status": got.get("status"), "bytes": len(raw),
               "sha256": _hash(raw) if raw else None, "error": got.get("error")}
        receipts.append(rec)
        if not raw:
            continue
        try:
            root = ET.fromstring(raw)
        except Exception as exc:  # noqa: BLE001
            rec["parse_error"] = str(exc)[:120]
            continue
        for node in root.findall(".//item"):
            link = (node.findtext("link") or "").strip()
            if not _is_article_url(link):
                continue
            items.append({
                "title": html.unescape((node.findtext("title") or "").strip()),
                "url": _norm_url(link), "summary": _clean_text(node.findtext("description") or ""),
                "published": (node.findtext("pubDate") or "").strip() or None,
                "engine": "bing_rss_us", "relevance": "unverified",
            })
            if len([x for x in items if x.get("engine") == "bing_rss_us"]) >= limit * 2:
                break
        if items:
            break
    return items, {"engine": "bing_rss_us", "requests": receipts}


def _yahoo(query: str, limit: int, timeout: int, proxy: str | None) -> tuple[list[dict], dict]:
    items: list[dict] = []
    q = f"site:{MP_HOST} {query}"
    url = "https://search.yahoo.com/search?" + urllib.parse.urlencode({"p": q})
    got = _http(url, timeout, proxy, accept_language="en-US,en;q=0.9")
    raw = got.get("bytes") or b""
    rec = {"engine": "yahoo", "url": url[:400], "http_status": got.get("status"),
           "bytes": len(raw), "sha256": _hash(raw) if raw else None,
           "error": got.get("error")}
    if not raw:
        return items, {"engine": "yahoo", "requests": [rec]}
    text = raw.decode("utf-8", "replace")
    seen: set[str] = set()
    for href, body in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', text, re.S | re.I):
        target = html.unescape(href)
        if "rd.search.yahoo.com" in target or "r.search.yahoo.com" in target:
            parsed = urllib.parse.urlsplit(target)
            qs = urllib.parse.parse_qs(parsed.query)
            target = (qs.get("RU") or [""])[0]
            if not target and parsed.fragment:
                inner = urllib.parse.parse_qs(urllib.parse.urlsplit(
                    "https://x/?" + parsed.fragment.lstrip("?")).query)
                target = (inner.get("RU") or [""])[0]
        if not _is_article_url(target):
            continue
        norm = _norm_url(target)
        if norm in seen:
            continue
        seen.add(norm)
        items.append({
            "title": _clean_text(body), "url": norm, "summary": "",
            "published": None, "engine": "yahoo", "relevance": "unverified",
        })
        if len(items) >= limit * 2:
            break
    return items, {"engine": "yahoo", "requests": [rec]}


def _so360(query: str, limit: int, timeout: int, proxy: str | None) -> tuple[list[dict], dict]:
    items: list[dict] = []
    q = f"site:{MP_HOST} {query}"
    url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": q})
    got = _http(url, timeout, proxy)
    raw = got.get("bytes") or b""
    rec = {"engine": "so360", "url": url[:400], "http_status": got.get("status"),
           "bytes": len(raw), "sha256": _hash(raw) if raw else None,
           "error": got.get("error")}
    if not raw:
        return items, {"engine": "so360", "requests": [rec]}
    text = raw.decode("utf-8", "replace")
    seen: set[str] = set()
    # Direct WeChat URLs in href/data-mdurl; 360 often wraps clicks in
    # so.com/link?m=... which cannot be expanded without its JS, so only
    # direct mp.weixin.qq.com/s links are accepted here.
    for m in re.finditer(r'(?:https?:)?//mp\.weixin\.qq\.com/s[^"\'<>\s]+', text):
        norm = _norm_url(m.group(0))
        if norm in seen or not _is_article_url(norm):
            continue
        seen.add(norm)
        around = _clean_text(text[max(0, m.start() - 500):m.start() + 300])
        items.append({
            "title": "", "url": norm, "summary": around[:300],
            "published": None, "engine": "so360", "relevance": "unverified",
        })
        if len(items) >= limit * 2:
            break
    return items, {"engine": "so360", "requests": [rec]}


def _normalize_share_url(url: str) -> str:
    """Mirror research_wechat_mp_article.normalize_share_url without import side effects."""
    u = urllib.parse.urlsplit(url)
    if u.path.rstrip("/") != "/s" or not u.query:
        return url
    pairs = urllib.parse.parse_qsl(u.query, keep_blank_values=True)
    values = dict(pairs)
    if not values.get("chksm"):
        pairs = [(k, v) for k, v in pairs if k != "chksm"]
        pairs.append(("chksm", hashlib.sha256(("mp-share:" + url).encode("utf-8")).hexdigest()))
    if not values.get("scene"):
        pairs = [(k, v) for k, v in pairs if k != "scene"]
        pairs.append(("scene", "27"))
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(pairs)))


def _resolve_article(item: dict, timeout: int, proxy: str | None) -> dict:
    """Fetch public article to replace generic title; bounded/optional."""
    target = _normalize_share_url(item["url"])
    got = _http(target, timeout, proxy)
    raw = got.get("bytes") or b""
    out = {"http_status": got.get("status"), "bytes": len(raw),
           "resolved": False, "content_found": False}
    if not raw:
        return out
    page = raw.decode("utf-8", "replace")
    m = re.search(r'<meta\s+property="og:title"\s+content="([^"]*)"', page, re.I)
    title = html.unescape(m.group(1)).strip() if m else ""
    d = re.search(r'<meta\s+property="og:description"\s+content="([^"]*)"', page, re.I)
    desc = html.unescape(d.group(1)).strip() if d else ""
    content = bool(re.search(r'id=["\']js_content["\']', page, re.I))
    out.update({"resolved": bool(title), "content_found": content,
                "title": title, "description": desc,
                "shell": len(raw) < 100_000})
    if title:
        item["title"] = title
    if desc and not item.get("summary"):
        item["summary"] = desc[:400]
    item["resolved"] = bool(title and content)
    item["resolve_bytes"] = len(raw)
    item["resolve_sha256"] = _hash(raw)
    item["relevance"] = "article_title" if title else "unverified"
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--resolve", type=int, default=2,
                    help="Fetch up to N candidate articles anonymously to verify generic titles (0 disables).")
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--proxy")
    args = ap.parse_args(argv)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    started = time.time()
    tokens = _tokens(args.query)
    all_items: list[dict] = []
    engine_receipts: list[dict] = []
    for fn in (_bing_rss, _yahoo, _so360):
        try:
            items, rec = fn(args.query, args.limit, args.timeout, args.proxy)
        except Exception as exc:  # noqa: BLE001
            items, rec = [], {"engine": fn.__name__, "error": f"{type(exc).__name__}: {exc}"[:240]}
        engine_receipts.append(rec)
        all_items.extend(items)
    # Deduplicate by normalized URL, preserving engine provenance.
    merged: dict[str, dict] = {}
    for item in all_items:
        key = item.get("url") or ""
        if not key:
            continue
        if key in merged:
            prev = merged[key]
            if item.get("title") and (not prev.get("title") or prev["title"] in ("微信公众平台", "WeChat")):
                prev["title"] = item["title"]
            if item.get("summary") and not prev.get("summary"):
                prev["summary"] = item["summary"]
            prev.setdefault("engines", []).append(item.get("engine"))
            continue
        item["engines"] = [item.get("engine")]
        merged[key] = item
    candidates = list(merged.values())[: max(args.limit * 3, args.limit)]
    # Resolve generic titles first (bounded), then enforce token relevance.
    generic = [x for x in candidates if not _relevant(
        (x.get("title") or "") + " " + (x.get("summary") or ""), tokens)]
    if args.resolve > 0:
        for item in generic[: args.resolve]:
            try:
                _resolve_article(item, args.timeout, args.proxy)
            except Exception as exc:  # noqa: BLE001
                item["resolve_error"] = f"{type(exc).__name__}: {exc}"[:160]
    final: list[dict] = []
    seen: set[str] = set()
    for item in candidates:
        title = item.get("title") or "微信公众平台"
        summary = item.get("summary") or ""
        # A resolved og:title is still held to the query-token relevance gate:
        # generic engines sometimes return unrelated cached WeChat pages.
        if not _relevant(title + " " + summary, tokens):
            continue
        if item["url"] in seen:
            continue
        seen.add(item["url"])
        final.append({
            "title": title, "url": item["url"], "summary": summary[:400] or None,
            "account": item.get("account"), "published": item.get("published"),
            "engine": ",".join(x for x in item.get("engines", []) if x),
            "engines": item.get("engines", []), "relevance": item.get("relevance", "unverified"),
            "resolved": bool(item.get("resolved")),
        })
        if len(final) >= args.limit:
            break
    result = {
        "schema": SCHEMA, "retrieved_at": _now(), "query": args.query,
        "status": "ok" if final else "empty", "stop_reason": None if final else "EMPTY",
        "items": final, "items_returned": len(final), "complete": False,
        "tokens": tokens, "resolve_budget": args.resolve,
        "authentication": "none", "cookies_read": False,
        "engine_receipts": engine_receipts,
        "elapsed_seconds": round(time.time() - started, 2),
        "limitations": [
            "General-engine site: indexes are incomplete and may omit old or low-ranked WeChat articles.",
            "Some Bing RSS pages return generic placeholder titles; --resolve fetches up to N public article bodies to verify them.",
            "Unrelated default results are filtered out; an empty result is not proof that no WeChat article exists.",
        ],
    }
    (out / "wechat-search-multi-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "items_returned", "elapsed_seconds")},
                     ensure_ascii=False))
    return 0 if final else 2


if __name__ == "__main__":
    raise SystemExit(main())
