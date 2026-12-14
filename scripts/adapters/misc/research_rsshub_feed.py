"""Read any RSSHub route through the instances that actually answer.

Correction to an earlier note: this bundle had no RSSHub route at all. The seven "RSS
instances" were Nitter mirrors for X. RSSHub is new here.

Measured 2026-11-29 (through proxy, nine instances probed):
    rsshub.app               403   (Cloudflare)
    rsshub.rssforever.com    200   works on most routes
    rsshub.ktachibana.party  200   works, fast on hackernews
    rsshub.liumingye.cn      200   works
    pseudoyu / feeded / henry.wang / owo.nz / voids.cat   URLError (dead)

Route names matter — one changed:
    /github/trending/daily       503 everywhere
    /github/trending/daily/any   200, 16 items, 21s      <- the working spelling

Routes confirmed working:
    /v2ex/topics/latest          41 items  0.9s
    /github/trending/daily/any   16 items 21.4s
    /github/issue/DIYgod/RSSHub  12 items 13.9s
    /weibo/user/1195230310       10 items  5.8s
    /bilibili/user/video/2267573 30 items  2.5s
    /36kr/newsflashes            20 items  6.6s
    /solidot/linux               20 items  9.7s
    /hackernews/best             30 items  1.6s
    /sspai/matrix                20 items  2.9s
Routes failing today: /zhihu/hotlist, /producthunt/today (503 on every instance)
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
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

SCHEMA = "research-rsshub-feed-v1"
UA = "Mozilla/5.0 (compatible; agent-wholly-reach/0.3)"

# Local instance first: measured 2026-11-29, it served /weibo/user/1195230310 with 10 items
# while all four public instances returned 503/429/503/403. Falls through when it is not running.
INSTANCES = (
    "http://127.0.0.1:1200",
    "https://rsshub.rssforever.com",
    "https://rsshub.ktachibana.party",
    "https://rsshub.liumingye.cn",
    "https://rsshub.app",
)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str, timeout: int) -> tuple[int | None, str]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, */*"})
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return None, type(e).__name__


def parse_feed(xml: str) -> tuple[list[dict[str, Any]], str]:
    rows: list[dict[str, Any]] = []
    channel_title = ""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return rows, channel_title

    # RSS 2.0
    for ch in root.iter("channel"):
        channel_title = (ch.findtext("title") or "").strip()
        break
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        creator = ""
        for child in item:
            if child.tag.endswith("creator"):
                creator = (child.text or "").strip()
                break
        text = re.sub(r"<[^>]+>", " ", desc)
        text = re.sub(r"\s+", " ", text).strip()
        rows.append({
            "id": guid or link or title[:80],
            "kind": "feed_item",
            "text": (title + (" — " + text if text else ""))[:4000],
            "title": title[:300],
            "author": creator,
            "published": pub,
            "url": link,
        })

    # Atom
    ns = {"a": "http://www.w3.org/2005/Atom"}
    if not rows and root.tag.endswith("feed"):
        channel_title = (root.findtext("a:title", default="", namespaces=ns) or "").strip()
        for e in root.findall("a:entry", ns):
            title = (e.findtext("a:title", default="", namespaces=ns) or "").strip()
            summ = (e.findtext("a:summary", default="", namespaces=ns)
                    or e.findtext("a:content", default="", namespaces=ns) or "").strip()
            link = ""
            for lk in e.findall("a:link", ns):
                if lk.get("rel") in (None, "alternate"):
                    link = lk.get("href") or link
            body = re.sub(r"<[^>]+>", " ", summ)
            body = re.sub(r"\s+", " ", body).strip()
            rows.append({
                "id": (e.findtext("a:id", default="", namespaces=ns) or link)[:200],
                "kind": "feed_item",
                "text": (title + (" — " + body if body else ""))[:4000],
                "title": title[:300],
                "published": (e.findtext("a:updated", default="", namespaces=ns) or ""),
                "url": link,
            })
    return rows, channel_title


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--route", default="", help="RSSHub path, e.g. /hackernews/best")
    ap.add_argument("--url", default="", help="a full URL (rsshub instance or any feed)")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--timeout", type=int, default=40)
    ap.add_argument("--max", type=int, default=200)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    if args.url:
        candidates = [args.url]
    elif args.route:
        route = args.route if args.route.startswith("/") else "/" + args.route
        candidates = [inst.rstrip("/") + route for inst in INSTANCES]
    else:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "no_route_or_url"},
                         ensure_ascii=True))
        return 2

    rows: list[dict[str, Any]] = []
    channel_title = ""
    used = ""
    tried: list[dict[str, Any]] = []
    started = datetime.datetime.now(datetime.timezone.utc)

    for url in candidates:
        # never proxy a loopback address
        use_proxy = "" if "127.0.0.1" in url or "localhost" in url else args.proxy
        st, body = fetch(url, use_proxy, args.timeout)
        if st == 200 and body:
            got, title = parse_feed(body)
            tried.append({"url": url, "http": st, "items": len(got)})
            if got:
                rows, channel_title, used = got, title, url
                break
        else:
            tried.append({"url": url, "http": st, "items": 0})

    elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()
    rows = rows[: args.max]

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "route": args.route or args.url,
        "feed_title": channel_title,
        "served_by": used,
        "instances_tried": tried,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "ALL_INSTANCES_FAILED",
        "elapsed_seconds": round(elapsed, 1),
        "authentication": "none: public RSSHub instances",
        "cookies_read": False,
        "limitations": [
            "Public instances rate-limit and die: 5 of 9 probed instances did not answer at all.",
            "Route names change — /github/trending/daily returns 503 while "
            "/github/trending/daily/any returns 16 items.",
            "Some routes need a self-hosted instance or a key (zhihu/hotlist, producthunt/today).",
        ],
    }
    (out / "rsshub-feed-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "route", "feed_title", "rows_returned",
                                                "served_by", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
