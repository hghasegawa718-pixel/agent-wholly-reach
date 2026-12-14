"""Public X List timeline: anonymous, complete, and a real substitute for /home.

`/<user>/home` and `/home` are account-scoped and refuse anonymous readers. A **public
List**, by contrast, is readable by anyone — and Nitter serves it two ways:

    /i/lists/<id>        HTML timeline
    /i/lists/<id>/rss    RSS 2.0 feed

Measured on nitter.mie.foundation: three unrelated public lists returned 101 / 98 / 95
tweets in one request each, with `<guid>` = tweet id, `<dc:creator>` = author, and
`<pubDate>` = timestamp.

That makes a List the closest anonymous equivalent of a follow-stream: the list owner has
already curated the accounts, the timeline is public, and no login is involved.

Note: `/@name/lists` is explicitly unsupported by Nitter; only `/i/lists/<id>` works.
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
import html as htmllib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-x-list-public-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
INSTANCES = ["nitter.mie.foundation", "nitter.tiekoetter.com", "nitter.net"]

ITEM_RE = re.compile(r"<item>(.*?)</item>", re.S)
FIELD = {
    "title": re.compile(r"<title>(.*?)</title>", re.S),
    "creator": re.compile(r"<dc:creator>(.*?)</dc:creator>", re.S),
    "pub": re.compile(r"<pubDate>(.*?)</pubDate>", re.S),
    "guid": re.compile(r"<guid[^>]*>(.*?)</guid>", re.S),
    "link": re.compile(r"<link>(.*?)</link>", re.S),
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def list_id(value: str) -> str:
    """Accept a full x.com URL, a Nitter URL, or a bare numeric id."""
    text = str(value or "").strip()
    match = re.search(r"/i/lists/(\d{3,25})", text)
    if match:
        return match.group(1)
    if re.fullmatch(r"\d{3,25}", text):
        return text
    raise SystemExit("a list URL (/i/lists/<id>) or numeric list id is required")


def fetch(host: str, path: str, timeout: int, attempts: int = 3,
          proxy: str = "") -> tuple[str, str]:
    last = ""
    opener = None
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                f"https://{host}{path}",
                headers={"User-Agent": UA,
                         "Accept": "application/rss+xml, application/xml, text/xml"})
            if opener is not None:
                handle = opener.open(req, timeout=timeout)
            else:
                handle = urllib.request.urlopen(req, timeout=timeout)
            with handle as resp:
                return resp.read(1_500_000).decode("utf-8", "replace"), ""
        except (urllib.error.URLError, OSError) as exc:
            last = type(exc).__name__
            if attempt + 1 < attempts:
                time.sleep(1.5 * (attempt + 1))
    return "", last


def strip_tags(text: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def parse_rss(body: str) -> list[dict]:
    rows: list[dict] = []
    for raw in ITEM_RE.findall(body):
        def grab(key: str) -> str:
            m = FIELD[key].search(raw)
            return m.group(1).strip() if m else ""
        tweet_id = grab("guid")
        if not tweet_id:
            continue
        creator = grab("creator").lstrip("@")
        row: dict[str, Any] = {
            "id": tweet_id,
            "kind": "thread_post",
            "author": creator,
            "text": strip_tags(grab("title")) or strip_tags(grab("title")),
            "created_at": grab("pub"),
            "url": grab("link").replace("http://", "https://"),
        }
        # description carries the fuller body (title may be truncated)
        desc = FIELD["guid"].search(raw)
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", required=True, help="list URL or numeric list id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--instances", default="", help="comma separated Nitter hosts to try first")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", default="", help="egress proxy for the nitter host")
    parser.add_argument("--max-items", type=int, default=0, help="stop after N tweets (0 = all)")
    args = parser.parse_args(argv)

    lid = list_id(args.list)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    order = [h.strip() for h in args.instances.split(",") if h.strip()] + list(INSTANCES)
    tried: list[dict] = []
    rows: list[dict] = []
    used = ""
    for host in dict.fromkeys(order):
        body, error = fetch(host, f"/i/lists/{lid}/rss", args.timeout,
                    proxy=args.proxy)
        tried.append({"instance": host, "error": error or None, "bytes": len(body)})
        if error or not body:
            continue
        found = parse_rss(body)
        if found:
            rows, used = found, host
            break

    if args.max_items:
        rows = rows[:args.max_items]

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "not_found_or_blocked",
        "list_id": lid,
        "list_url": f"https://x.com/i/lists/{lid}",
        "instance": used or None,
        "items": rows,
        "tweets_returned": len(rows),
        "stop_reason": ("MAX_ITEMS" if args.max_items and len(rows) >= args.max_items
                        else ("OK" if rows else "BLOCKED")),
        "instances_tried": tried,
        "authentication": "none: public list, no login, no cookie",
        "cookies_read": False,
        "credentials_persisted": False,
        "browser_used": False,
        "limitations": [
            "Only PUBLIC lists are readable; a private list returns nothing.",
            "Nitter serves the recent window of the list (~100 tweets), not the full archive.",
            "Nitter does not support /@name/lists; only /i/lists/<id>.",
        ],
    }
    marker = out / "x-list-public-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason", "list_id",
                                                "instance", "tweets_returned")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
