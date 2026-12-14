"""Read Douban group topic replies through the public mobile rexxar endpoints.

The comments list exposes root comments but no child replies. A public
single-comment endpoint exposes a `replies` array plus `total_replies`, which
lets an anonymous reader recover the visible reply branch for each root.
No login, cookie, token or browser profile is read; site-issued anonymous
session state, if any, stays in memory. Every response is kept as a SHA-256
receipt and the result remains explicitly incomplete.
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
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-douban-comment-replies-v1"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
TOPIC_RE = re.compile(r"group/topic/(\d+)")


def topic_id(value: str) -> str:
    if (value or "").strip().isdigit():
        return value.strip()
    match = TOPIC_RE.search(value or "")
    if not match:
        raise SystemExit("provide a public Douban group topic URL or numeric topic id")
    return match.group(1) if not value.strip().isdigit() else value.strip()


def get(url: str, proxy: str | None, timeout: int, referer: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": referer,
        "Accept": "application/json", "Accept-Language": "zh-CN,zh;q=0.9"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"raw": response.read(20_000_001), "status": response.status}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None),
                "error": type(exc).__name__}


def payload(got: dict[str, Any]) -> dict[str, Any]:
    try:
        value = json.loads(got["raw"].decode("utf-8", "replace"))
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def compact_comment(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row.get("id", "")),
        "text": row.get("text", ""),
        "create_time": row.get("create_time", ""),
        "author": (row.get("author") or {}).get("name", ""),
        "vote_count": row.get("vote_count"),
        "parent_comment_id": row.get("parent_comment_id"),
    }


def collect(topic: str, proxy: str | None, timeout: int,
            max_roots: int, max_replies_per_root: int) -> dict[str, Any]:
    referer = f"https://m.douban.com/group/topic/{topic}/"
    roots_url = ("https://m.douban.com/rexxar/api/v2/group/topic/"
                 f"{topic}/comments?start=0&count=100")
    roots_got = get(roots_url, proxy, timeout, referer)
    roots_obj = payload(roots_got)
    roots = list(roots_obj.get("comments") or [])
    hint = roots_obj.get("total")
    replies: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = [{
        "endpoint": roots_url, "status": roots_got["status"],
        "bytes": len(roots_got["raw"]),
        "sha256": hashlib.sha256(roots_got["raw"]).hexdigest(),
        "error": roots_got.get("error")}]
    reply_hint = 0
    for root in roots[:max_roots]:
        cid = str(root.get("id", ""))
        if not cid:
            continue
        endpoint = (f"https://m.douban.com/rexxar/api/v2/group/topic/"
                    f"{topic}/comment/{cid}")
        got = get(endpoint, proxy, timeout, referer)
        receipts.append({"endpoint": endpoint, "status": got["status"],
                         "bytes": len(got["raw"]),
                         "sha256": hashlib.sha256(got["raw"]).hexdigest(),
                         "error": got.get("error")})
        single = payload(got).get("comment") or {}
        total = single.get("total_replies")
        if isinstance(total, int):
            reply_hint += total
        for row in list(single.get("replies") or [])[:max_replies_per_root]:
            item = compact_comment(row)
            item["root_id"] = cid
            replies.append(item)
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "topic_id": topic,
        "source_url": referer,
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "root_hint": hint,
        "roots_read": len(roots[:max_roots]),
        "reply_hint": reply_hint,
        "replies_read": len(replies),
        "roots": [compact_comment(row) for row in roots[:max_roots]],
        "replies": replies,
        "receipts": receipts,
        "limitations": [
            "The mobile rexxar comment list and single-comment endpoint are anonymous bounded windows.",
            "No login, cookie, token or browser profile is read or persisted.",
            "total_replies is a platform hint, not proof that every reply was returned.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None, help="public Douban group topic URL")
    parser.add_argument("--topic-id", default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--max-roots", type=int, default=200)
    parser.add_argument("--max-replies-per-root", type=int, default=100)
    args = parser.parse_args()
    topic = topic_id(args.url or args.topic_id or "")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = collect(topic, args.proxy, args.timeout,
                     args.max_roots, args.max_replies_per_root)
    (out / "douban-replies-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("schema", "topic_id", "roots_read", "root_hint",
                       "replies_read", "reply_hint", "complete")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
