"""Robust public search across community platforms.

No credentials, cookies, browser profiles or writes. Uses explicit proxy when
provided, classifies native/fallback/no-result/login boundaries separately.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import ProxyHandler, Request, build_opener, urlopen

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
if str(SKILL_ROOT / "assets" / "agent-reach" / "wheels") not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT / "assets" / "agent-reach" / "wheels"))

SCHEMA = "research-platform-search-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
from research_community import MANDATORY_SOURCES
from research_public_index import search_index
BASE_PLATFORMS = ("douyin", "xiaohongshu", "tieba", "bilibili", "weibo", "x",
                  "youtube", "tiktok", "tumblr", "instagram", "facebook", "reddit")
MANDATORY_PLATFORM_IDS = tuple(s["id"] for s in MANDATORY_SOURCES)
PLATFORMS = BASE_PLATFORMS + MANDATORY_PLATFORM_IDS
MANDATORY_DOMAINS = {s["id"]: s["domains"][0] for s in MANDATORY_SOURCES}
BASE_DOMAINS = {
    "douyin": "douyin.com",
    "xiaohongshu": "xiaohongshu.com",
    "tieba": "tieba.baidu.com",
    "bilibili": "bilibili.com",
    "weibo": "weibo.com",
    "x": "x.com",
    "youtube": "youtube.com",
    "tiktok": "tiktok.com",
    "tumblr": "tumblr.com",
    "instagram": "instagram.com",
    "facebook": "facebook.com",
    "reddit": "reddit.com",
}
ALL_DOMAINS = {**BASE_DOMAINS, **MANDATORY_DOMAINS}


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch_urllib(url: str, proxy: str | None, headers: dict[str, str], timeout: int) -> dict:
    try:
        handlers = []
        if proxy:
            handlers = [ProxyHandler({"http": proxy, "https": proxy})]
            opener = build_opener(*handlers)
        else:
            opener = build_opener()
        request = Request(url, headers=headers)
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"status": response.status, "raw": raw[:4_000_000], "error": None}
    except HTTPError as exc:
        return {"status": exc.code, "raw": b"", "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def _curl_site() -> Path:
    from _safe_extract import safe_extract_zip, user_cache_dir
    base = user_cache_dir("curl-cffi-0170")
    if not (base / "curl_cffi" / "__init__.py").is_file():
        wheel = SKILL_ROOT / "assets" / "agent-reach" / "wheels" / "curl_cffi-0.17.0-cp310-abi3-win_amd64.whl"
        if not wheel.is_file():
            # Fallback to sibling deep-research-loop wheels when invoked from AWR
            for cand in (
                SKILL_ROOT.parent / "deep-research-loop" / "assets" / "agent-reach" / "wheels" / wheel.name,
                Path.home() / ".codex" / "skills" / "deep-research-loop" / "assets" / "agent-reach" / "wheels" / wheel.name,
            ):
                if cand.is_file():
                    wheel = cand
                    break
        if wheel.is_file():
            safe_extract_zip(wheel, base, ready_marker="curl_cffi/__init__.py")
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
    return base


def fetch_requests(url: str, proxy: str | None, headers: dict[str, str], timeout: int) -> dict:
    try:
        import requests
    except ImportError:
        return fetch_urllib(url, proxy, headers, timeout)
    try:
        kwargs = {"headers": headers, "timeout": timeout}
        if proxy:
            kwargs["proxies"] = {"http": proxy, "https": proxy}
        response = requests.get(url, **kwargs)
        return {"status": response.status_code, "raw": response.content[:4_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def fetch_chrome(url: str, proxy: str | None, timeout: int, headers: dict[str, str] | None = None) -> dict:
    try:
        _curl_site()
        from curl_cffi import requests as cffi
        kwargs = {"impersonate": "chrome", "timeout": timeout}
        if headers:
            kwargs["headers"] = headers
        if proxy:
            kwargs["proxy"] = proxy
        response = cffi.get(url, **kwargs)
        return {"status": response.status_code, "raw": response.content[:4_000_000],
                "error": None}
    except Exception as exc:
        return fetch_urllib(url, proxy, {"User-Agent": UA}, timeout)


def search_bilibili(query: str, proxy: str, timeout: int) -> dict:
    url = "https://api.bilibili.com/x/web-interface/search/type?" + urlencode(
        {"search_type": "video", "keyword": query, "page": 1})
    r = fetch_requests(url, proxy, {"User-Agent": UA, "Referer": "https://www.bilibili.com/"}, timeout)
    if r["error"] or r["status"] != 200:
        return {"status": "blocked", "error": r["error"] or f"http_{r['status']}", "items": [], "route": "bilibili-web-search-api"}
    data = json.loads(r["raw"].decode("utf-8"))
    if data.get("code") != 0:
        return {"status": "blocked", "error": f"api_code_{data.get('code')}", "items": [], "route": "bilibili-web-search-api"}
    rows = ((data.get("data") or {}).get("result") or [])
    items = [{"title": re.sub(r"<.*?>", "", x.get("title") or ""),
              "url": x.get("arcurl") or f"https://www.bilibili.com/video/{x.get('bvid')}",
              "author": x.get("author")} for x in rows[:20]]
    return {"status": "native_results" if items else "no_results", "items": items,
            "total_hint": (data.get("data") or {}).get("numResults"),
            "route": "bilibili-web-search-api", "raw_sha256": sha(r["raw"])}


def _walk_renderers(node: Any, out: list) -> None:
    if isinstance(node, dict):
        if "videoRenderer" in node:
            v = node["videoRenderer"]
            title = "".join(x.get("text", "") for x in (v.get("title") or {}).get("runs", []))
            out.append({"title": title, "url": "https://www.youtube.com/watch?v=" + v.get("videoId", ""),
                        "author": "".join(x.get("text", "") for x in (v.get("ownerText") or {}).get("runs", []))})
        for value in node.values():
            _walk_renderers(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk_renderers(value, out)


def search_youtube(query: str, proxy: str, timeout: int) -> dict:
    url = "https://www.youtube.com/results?search_query=" + quote(query)
    r = fetch_chrome(url, proxy, timeout)
    if r["error"] or r["status"] != 200:
        return {"status": "blocked", "error": r["error"] or f"http_{r['status']}", "items": [], "route": "youtube-chrome-impersonation"}
    text = r["raw"].decode("utf-8", "replace")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", text, re.S)
    if not m:
        return {"status": "blocked", "error": "ytInitialData_missing", "items": [], "route": "youtube-chrome-impersonation"}
    items: list = []
    _walk_renderers(json.loads(m.group(1)), items)
    return {"status": "native_results" if items else "no_results", "items": items[:20],
            "route": "youtube-chrome-impersonation", "raw_sha256": sha(r["raw"])}


def search_tumblr(query: str, proxy: str, timeout: int) -> dict:
    url = "https://www.tumblr.com/search/" + quote(query)
    r = fetch_chrome(url, proxy, timeout)
    if r["error"] or r["status"] != 200:
        return {"status": "blocked", "error": r["error"] or f"http_{r['status']}", "items": [], "route": "tumblr-search-ssr"}
    text = r["raw"].decode("utf-8", "replace")
    m = re.search(r'<script type="application/json" id="___INITIAL_STATE___">(.*?)</script>', text, re.S)
    if not m:
        return {"status": "blocked", "error": "initial_state_missing", "items": [], "route": "tumblr-search-ssr"}
    state = json.loads(m.group(1))
    items = []
    for q in ((state.get("queries") or {}).get("queries") or []):
        data = (q.get("state") or {}).get("data")
        if not isinstance(data, dict) or "pages" not in data:
            continue
        for page in data["pages"] or []:
            for post in page.get("items") or []:
                if post.get("objectType") != "post":
                    continue
                summary = " ".join(str(x.get("text", "")) for x in post.get("content", []) if isinstance(x, dict))
                items.append({"title": (summary or post.get("summary") or "")[:180],
                              "url": post.get("postUrl") or f"https://www.tumblr.com/{post.get('blogName')}/{post.get('idString')}",
                              "author": post.get("blogName"), "notes": post.get("noteCount")})
    return {"status": "native_results" if items else "no_results", "items": items[:20],
            "route": "tumblr-search-ssr", "raw_sha256": sha(r["raw"])}


def search_weibo(query: str, proxy: str, timeout: int) -> dict:
    """Use the anonymous mobile DOM route instead of the login-walled desktop search."""
    import subprocess
    with tempfile.TemporaryDirectory(prefix="dr-weibo-search-") as td:
        cmd = [sys.executable, str(HERE / "research_weibo_search.py"),
               "--query", query, "--output-dir", td, "--timeout", str(timeout)]
        if proxy:
            cmd += ["--proxy", proxy]
        try:
            proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace",
                                  capture_output=True, timeout=timeout + 90)
        except Exception as exc:
            return {"status": "blocked", "error": type(exc).__name__, "items": [],
                    "route": "m.weibo.cn/search mobile anonymous DOM"}
        marker = Path(td) / "weibo-search-result.json"
        if not marker.is_file():
            return {"status": "blocked", "error": "no_result_file", "items": [],
                    "route": "m.weibo.cn/search mobile anonymous DOM"}
        data = json.loads(marker.read_text(encoding="utf-8"))
        items = [{"title": (row.get("text") or "")[:180], "url": row.get("url") or "",
                  "author": row.get("author") or ""} for row in data.get("items") or []]
        return {"status": data.get("status") or "blocked", "items": items,
                "route": data.get("route") or "m.weibo.cn/search mobile anonymous DOM",
                "desktop_search_requires_login": True,
                "note": "Desktop s.weibo.com requires login; mobile anonymous DOM results are used."}


def search_expanded_source(platform: str, query: str, timeout: int, proxy: str | None = None) -> dict:
    domain = ALL_DOMAINS[platform]
    allowed = next((source['domains'] for source in MANDATORY_SOURCES if source['id'] == platform), [domain])
    return search_index(domain, allowed, query, timeout, proxy)


def search(platform: str, query: str, proxy: str | None, timeout: int) -> dict:
    fn = {"bilibili": search_bilibili, "youtube": search_youtube,
          "tumblr": search_tumblr, "weibo": search_weibo}.get(platform)
    if fn:
        return fn(query, proxy or "", timeout)
    return search_expanded_source(platform, query, timeout, proxy)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--platform", required=True, choices=PLATFORMS)
    p.add_argument("--query", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--timeout", type=int, default=30)
    args = p.parse_args(argv)
    out = Path(args.output_dir).resolve(); out.mkdir(parents=True, exist_ok=True)
    result = {"schema": SCHEMA, "retrieved_at": now(), "platform": args.platform,
              "query": args.query, "proxy_used": bool(args.proxy),
              "authentication": "none", "cookies_read": False,
              "result": search(args.platform, args.query, args.proxy, args.timeout)}
    (out / "platform-search-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "platform": args.platform,
                      "status": result["result"]["status"],
                      "items": len(result["result"].get("items") or []),
                      "route": result["result"].get("route"),
                      "failure_layer": result["result"].get("failure_layer")}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
