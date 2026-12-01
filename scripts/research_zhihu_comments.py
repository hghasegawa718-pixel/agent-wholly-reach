"""Read public Zhihu answer comments through the endpoint used by Tardis pages.

The ordinary Zhihu answer API returns 403 need_login for comments, but the
site's own public Tardis client fetches answer comments from
/api/v4/answers/<id>/comments with order=normal, status=open, limit and offset
plus X-Requested-With. That anonymous route is used here. No login, cookie,
token or browser profile is read; every response is saved with SHA-256 and the
result is always complete=false.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-zhihu-answer-comments-v1"
BASE = "https://www.zhihu.com/api/v4/answers/{}/comments"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ANSWER_RE = re.compile(r"(?:answers/|answer/|/ans/)(\d+)")
TAG_RE = re.compile(r"<[^>]+>")


def answer_id(value: str) -> str:
    value = (value or "").strip()
    match = ANSWER_RE.search(value)
    if match:
        return match.group(1)
    if value.isdigit():
        return value
    raise SystemExit("provide a public Zhihu answer URL or numeric answer id")


def opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(urllib.request.ProxyHandler(
            {"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def get(url: str, proxy: str | None, timeout: int, referer: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
        "Referer": referer, "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        with opener(proxy).open(request, timeout=timeout) as response:
            return {"raw": response.read(5_000_001), "status": response.status}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None),
                "error": type(exc).__name__}


def clean(content: Any) -> str:
    if not isinstance(content, str):
        return ""
    return html.unescape(TAG_RE.sub("", content)).strip()


def compact(row: dict[str, Any]) -> dict[str, Any]:
    author = ((row.get("author") or {}).get("member") or {})
    reply_to = ((row.get("reply_to_author") or {}).get("member") or {})
    return {
        "id": row.get("id"),
        "text": clean(row.get("content")),
        "author": author.get("name", ""),
        "reply_to": reply_to.get("name", ""),
        "created_time": row.get("created_time"),
        "vote_count": row.get("vote_count"),
        "is_author": bool(row.get("is_author")),
        "url": row.get("url", ""),
    }


def collect(aid: str, proxy: str | None, timeout: int, limit: int,
            max_pages: int, out: Path) -> dict[str, Any]:
    referer = f"https://www.zhihu.com/tardis/landing/zm/ans/{aid}"
    url = BASE.format(aid) + (f"?order=normal&limit={limit}&offset=0&status=open")
    comments: dict[int, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    hints: dict[str, Any] = {}
    pages = 0
    for _ in range(max_pages):
        got = get(url, proxy, timeout, referer)
        raw_path = out / "raw" / f"page-{pages:03d}.json"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_bytes(got["raw"])
        receipts.append({"file": str(raw_path.relative_to(out)).replace("\\", "/"),
                         "endpoint": url, "status": got["status"],
                         "bytes": len(got["raw"]),
                         "sha256": hashlib.sha256(got["raw"]).hexdigest(),
                         "error": got.get("error")})
        try:
            data = json.loads(got["raw"].decode("utf-8", "replace"))
        except Exception:
            break
        if not isinstance(data, dict) or "data" not in data:
            hints["error"] = data.get("error") if isinstance(data, dict) else "invalid_json"
            break
        if pages == 0:
            hints = {"common_counts": data.get("common_counts"),
                     "featured_counts": data.get("featured_counts"),
                     "collapsed_counts": data.get("collapsed_counts"),
                     "totals": (data.get("paging") or {}).get("totals")}
        for row in list(data.get("data") or []):
            if isinstance(row.get("id"), int):
                comments[row["id"]] = row
        pages += 1
        paging = data.get("paging") or {}
        if paging.get("is_end") or not paging.get("next"):
            break
        url = paging["next"]
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "answer_id": aid,
        "source_url": referer,
        "endpoint": BASE.format(aid),
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "hints": hints,
        "pages": pages,
        "comments_read": len(comments),
        "comments": [compact(row) for row in comments.values()],
        "receipts": receipts,
        "limitations": [
            "Only the anonymous public answer-comment window is read; hidden, collapsed and reviewing comments are not recovered.",
            "Replies appear as flat comments with reply_to and no verified server-side parent tree.",
            "No login, cookie, token or browser profile is read or persisted.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None)
    parser.add_argument("--answer-id", default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-pages", type=int, default=50)
    args = parser.parse_args()
    aid = answer_id(args.url or args.answer_id or "")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = collect(aid, args.proxy, args.timeout, args.limit, args.max_pages, out)
    (out / "zhihu-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("schema", "answer_id", "comments_read", "hints", "pages", "complete")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
