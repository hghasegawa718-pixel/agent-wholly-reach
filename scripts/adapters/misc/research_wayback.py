"""Wayback Machine snapshots: what a page looked like, and whether it still exists.

Measured 2026-11-29 (no key):
    github.com/soxoj/maigret      310 snapshots with status 200, newest 2026-11-16
    docs.python.org json          1,168 snapshots, newest 2026-11-21
    python.org PEP 8              173 snapshots, newest 2022-02-20 (page has since moved)
    weibo.com/1195230310           0 snapshots with status 200 — every capture is a 302
                                   or the site's 418 anti-bot page, so Wayback cannot
                                   recover social posts

That last line is the important negative result: Wayback is useful for ordinary web pages
(including ones that have since been deleted or changed), not for social timelines.

Wayback's TLS drops connections from this machine unless a proxy is used, and even through
the proxy it is intermittent — so every request here retries.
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
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-wayback-snapshots-v1"
UA = "Mozilla/5.0 (compatible; agent-wholly-reach/0.3)"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str, timeout: int, retries: int = 3) -> tuple:
    """Wayback drops TLS often; retry before reporting failure."""
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    last: Any = None
    for attempt in range(retries):
        t0 = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with opener.open(req, timeout=timeout) as r:
                return r.status, r.read(1_200_000).decode("utf-8", "replace"), round(time.time() - t0, 1)
        except urllib.error.HTTPError as e:
            return e.code, e.read(400).decode("utf-8", "replace"), round(time.time() - t0, 1)
        except Exception as e:
            last = f"{type(e).__name__}"
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    return None, last, 0.0


def visible_text(html: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True, help="page URL (or bare host/path)")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--max-snapshots", type=int, default=2000)
    ap.add_argument("--only-ok", action="store_true", default=True,
                    help="only snapshots archived with status 200")
    ap.add_argument("--fetch-newest", action="store_true",
                    help="also download the newest snapshot body")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    target = re.sub(r"^https?://", "", args.url).rstrip("/")
    cdx = ("https://web.archive.org/cdx/search/cdx?url=" + target
           + f"&output=json&limit={args.max_snapshots}"
           + "&fl=timestamp,original,statuscode,mimetype&collapse=digest")
    if args.only_ok:
        cdx += "&filter=statuscode:200"

    st, body, secs = fetch(cdx, args.proxy, args.timeout)
    snapshots: list[dict[str, Any]] = []
    note = ""
    if st != 200:
        note = f"CDX HTTP {st}: {str(body)[:120]}"
    else:
        try:
            rows = json.loads(body)
        except ValueError:
            rows = []
            note = "CDX returned non-JSON"
        data = rows[1:] if rows and isinstance(rows[0], list) else rows
        for row in data:
            if not isinstance(row, list) or len(row) < 3:
                continue
            snapshots.append({
                "id": f"wayback:{row[0]}",
                "kind": "snapshot",
                "timestamp": row[0],
                "original": row[1],
                "status": row[2],
                "mimetype": row[3] if len(row) > 3 else "",
                "url": f"https://web.archive.org/web/{row[0]}/{row[1]}",
            })

    items: list[dict[str, Any]] = list(snapshots)
    body_chars = 0
    body_used = ""

    if args.fetch_newest and snapshots:
        newest = snapshots[-1]
        st2, html, secs2 = fetch(newest["url"], args.proxy, args.timeout)
        if st2 == 200 and isinstance(html, str):
            text = visible_text(html)
            body_chars = len(text)
            body_used = newest["timestamp"]
            items.insert(0, {
                "id": f"wayback-body:{newest['timestamp']}",
                "kind": "article",
                "text": text[:20000],
                "title": text[:160],
                "timestamp": newest["timestamp"],
                "original": newest["original"],
                "url": newest["url"],
            })

    if not snapshots and not note:
        note = "no captures with status 200"

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if items else "empty",
        "target": target,
        "snapshots_found": len(snapshots),
        "earliest": snapshots[0]["timestamp"] if snapshots else "",
        "latest": snapshots[-1]["timestamp"] if snapshots else "",
        "body_fetched_for": body_used,
        "body_chars": body_chars,
        "items": items,
        "rows_returned": len(items),
        "stop_reason": "OK" if items else "EMPTY",
        "elapsed_seconds": secs,
        "authentication": "none: the CDX index and the /web/ endpoints are public",
        "cookies_read": False,
        "note": note,
        "limitations": [
            "Social platforms archive only redirects and anti-bot pages: weibo.com had 92 "
            "captures and ZERO with status 200, so Wayback cannot recover social posts.",
            "Wayback TLS drops frequently from this machine; requests retry before failing.",
            "A snapshot is what the crawler saw, not necessarily the original page.",
        ],
    }
    (out / "wayback-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "target", "snapshots_found",
                                                "earliest", "latest", "body_chars")},
                     ensure_ascii=True))
    return 0 if items else 2


if __name__ == "__main__":
    raise SystemExit(main())
