"""Anonymous Mafengwo POI comment adapter with two disjoint public windows.

Reads the public pagelet.mafengwo.cn poiCommentListApi with no login, cookies,
tokens or browser profile. Review HTML is projected to selected public fields;
only SHA-256 hashes of raw responses are written to disk. All samples are
bounded and report complete=false.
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
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-mafengwo-poi-comments-v1"
DEFAULT_TYPES = "0,1"
ENDPOINT = "https://pagelet.mafengwo.cn/poi/pagelet/poiCommentListApi"
TAG_RE = re.compile(r"<[^>]+>")


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def clean(value: str) -> str:
    return html.unescape(TAG_RE.sub(" ", value or "")).replace("\xa0", " ").strip()


def fetch(opener, poi_id: str, page: int, kind: int, timeout: int) -> tuple[dict[str, Any], bytes]:
    params = {"poi_id": poi_id, "page": page, "just_comment": 1, "type": kind}
    url = ENDPOINT + "?params=" + urllib.parse.quote(
        json.dumps(params, separators=(",", ":"), ensure_ascii=False))
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Referer": f"https://www.mafengwo.cn/poi/{poi_id}.html",
        "X-Requested-With": "XMLHttpRequest",
    })
    with opener.open(req, timeout=timeout) as response:
        raw = response.read()
        status = response.status
    data = json.loads(raw.decode("utf-8", "replace"))
    payload = data.get("data") or {}
    return {"http_status": status, "html": payload.get("html") or "",
            "controller_data": payload.get("controller_data") or {},
            "params": params}, raw


def parse_reviews(document: str) -> list[dict[str, Any]]:
    chunks = re.split(r'<li class="rev-item', document)[1:]
    out: list[dict[str, Any]] = []
    for chunk in chunks:
        name_match = re.search(r'<a class="name"[^>]*>(.*?)</a>', chunk, re.S)
        text_match = re.search(r'<p class="rev-txt">(.*?)</p>', chunk, re.S)
        author = clean(name_match.group(1)) if name_match else ""
        text = clean(text_match.group(1)) if text_match else ""
        if not author or not text:
            continue
        times = [clean(v) for v in re.findall(r'<span class="time">(.*?)</span>', chunk, re.S)]
        star = re.search(r's-star(\d+)', chunk)
        user = re.search(r'/u/(\d+)\.html', chunk)
        image_count = len(re.findall(r'<div class="rev-img"', chunk))
        key = hashlib.sha256(f"{author}|{times[0] if times else ''}|{text}".encode("utf-8")).hexdigest()
        comment_id = re.search(r'data-comment_id="(\d+)"', chunk)
        replies: list[dict[str, Any]] = []
        for block in re.findall(r"<li[^>]*>(.*?)</li>", chunk, re.S):
            ids = re.search(r'data-id="(\d+)"', block)
            users = re.search(r'data-username="([^"]*)"', block)
            if not ids or not users:
                continue
            body_match = re.search(r"</a>\s*：?(.*?)(?:<a class=\"_j_reply|<br|</li>)", block, re.S)
            replies.append({
                "replyId": ids.group(1),
                "author": html.unescape(users.group(1))[:100],
                "text": clean(body_match.group(1))[:1000] if body_match else "",
            })
        out.append({
            "reviewId": comment_id.group(1) if comment_id else key[:24],
            "author": author[:120],
            "authorId": user.group(1) if user else None,
            "score": int(star.group(1)) if star else None,
            "text": text[:5000],
            "publishTime": times[0] if times else None,
            "imageCount": image_count,
            "replies": replies[:100],
        })
    return out


def run(args: argparse.Namespace) -> int:
    if not args.poi_id.isdigit():
        raise SystemExit("--poi-id must be digits")
    if not 1 <= args.pages <= 1000:
        raise SystemExit("pages must be 1-1000")
    if not 0 <= args.pace <= 5:
        raise SystemExit("pace must be 0-5")
    if not 0 <= args.repeat_stop <= 20:
        raise SystemExit("repeat-stop must be 0-20")
    kinds = [int(x) for x in args.types.split(",") if x]
    if not kinds:
        raise SystemExit("--types must contain at least one integer")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    opener = build_opener(args.proxy)
    reviews: dict[str, dict[str, Any]] = {}
    pages: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    page_count_hint: int | None = None
    for kind in kinds:
        before = set(reviews)
        repeated_streak = 0
        for page in range(1, args.pages + 1):
            try:
                result, raw = fetch(opener, args.poi_id, page, kind, args.timeout)
            except Exception as exc:
                pages.append({"type": kind, "page": page, "error_class": type(exc).__name__})
                break
            page_match = re.search(r'共<span>(\d+)</span>页', result["html"])
            if page_match:
                page_count_hint = int(page_match.group(1))
            rows = parse_reviews(result["html"])
            new = 0
            for row in rows:
                if row["reviewId"] not in reviews:
                    reviews[row["reviewId"]] = row
                    new += 1
            pages.append({
                "type": kind, "page": page, "http_status": result["http_status"],
                "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "returned": len(rows), "new_unique": new,
                "total_unique": len(reviews),
                "comment_count": result["controller_data"].get("comment_count"),
                "page_count_hint": int(page_match.group(1)) if page_match else None,
            })
            if not rows:
                break
            if new == 0:
                repeated_streak += 1
                if args.repeat_stop and repeated_streak >= args.repeat_stop:
                    break
            else:
                repeated_streak = 0
            if args.pace:
                time.sleep(args.pace)
        windows.append({"type": kind, "new_unique": len(set(reviews) - before)})
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "endpoint": ENDPOINT,
        "poi_id": args.poi_id,
        "types": kinds,
        "pages": pages,
        "pages_fetched": len(pages),
        "windows": windows,
        "unique_reviews": len(reviews),
        "reviews": list(reviews.values()),
        "embedded_replies": sum(len(r["replies"]) for r in reviews.values()),
        "hinted_total": max((p.get("comment_count") or 0) for p in pages) if pages else 0,
        "hinted_pages": page_count_hint,
        "authentication": "none",
        "cookies_read": False,
        "credential_values_persisted": False,
        "no_captcha_bypass": True,
        "automatic_retries": 0,
        "proxy_used": bool(args.proxy),
        "complete": False,
        "limitations": [
            "Only selected public review fields are retained; raw HTML is represented by per-page SHA-256.",
            "Embedded replies are a bounded subset; a separate reply tree is not claimed.",
            "Hinted counts are service counters, not proof of coverage.",
            "The public pagelet endpoint may change without notice.",
        ],
    }
    (out / "mafengwo-poi-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "unique_reviews": len(reviews),
                      "pages_fetched": len(pages), "embedded_replies": result["embedded_replies"],
                      "hinted_total": result["hinted_total"], "complete": False}, ensure_ascii=False))
    return 0 if reviews else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poi-id", required=True)
    parser.add_argument("--types", default=DEFAULT_TYPES, help="Comma-separated public comment type windows; 0 and 1 are disjoint anonymous windows")
    parser.add_argument("--pages", type=int, default=20)
    parser.add_argument("--page-size-note", action="store_true",
                        help="Reserved: the public endpoint currently fixes 15 reviews per page")
    parser.add_argument("--pace", type=float, default=0.05)
    parser.add_argument("--repeat-stop", type=int, default=2,
                        help="Consecutive repeated pages before stopping; 0 disables")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--proxy")
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
