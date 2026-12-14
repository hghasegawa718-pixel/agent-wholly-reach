"""Read SMZDM article comments and replies through its public comment endpoint.

The desktop article page embeds only the first comment page. Its own Nuxt
script exposes a public comment API with root-comment cursor paging and a
reply list per root. No login, cookie, token or browser profile is read;
every HTTP response is saved verbatim with SHA-256 and the result is always
marked complete=false.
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
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-smzdm-comments-v1"
BASE = "https://zhiyou.smzdm.com/web/article/ajax_comment_list"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ARTICLE_RE = re.compile(r"/p/([A-Za-z0-9]+)")


def detect_channel(value: str, aid: str, proxy: str | None, timeout: int) -> int:
    page_url = value if value.startswith("http") else f"https://post.smzdm.com/p/{aid}/"
    got = get(page_url, proxy, timeout, page_url)
    text = got["raw"].decode("utf-8", "replace")
    match = re.search(r'"channel_id":"(\d+)"', text)
    return int(match.group(1)) if match else 6


def article_id(value: str) -> str:
    value = (value or "").strip()
    match = ARTICLE_RE.search(value)
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9]+", value):
        return value
    raise SystemExit("provide a public SMZDM article URL or article id")


def get(url: str, proxy: str | None, timeout: int, referer: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": referer,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"raw": response.read(20_000_001), "status": response.status}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None),
                "error": type(exc).__name__}


def endpoint(params: dict[str, Any]) -> str:
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    return BASE + "?" + query


def payload(got: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    try:
        obj = json.loads(got["raw"].decode("utf-8", "replace"))
    except Exception:
        return -999, {}
    return int(obj.get("error_code", -1)), obj.get("data") or {}


def record(out: Path, name: str, url: str, got: dict[str, Any]) -> dict[str, Any]:
    path = out / "raw" / (name + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(got["raw"])
    return {"file": str(path.relative_to(out)).replace("\\", "/"),
            "endpoint": url, "status": got["status"],
            "bytes": len(got["raw"]),
            "sha256": hashlib.sha256(got["raw"]).hexdigest(),
            "error": got.get("error")}


def compact(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "comment_id": row.get("comment_id"),
        "root_id": row.get("root_id"),
        "content": row.get("content", ""),
        "display_name": row.get("display_name", ""),
        "creation_time": row.get("creation_time", ""),
        "up_num": row.get("up_num"),
        "down_num": row.get("down_num"),
        "child_total": row.get("child_total"),
        "comment_parent_id": row.get("comment_parent_id"),
        "is_folded": row.get("is_folded"),
    }


def collect(aid: str, channel: int, proxy: str | None, timeout: int,
            max_pages: int, max_reply_pages: int, out: Path) -> dict[str, Any]:
    referer = f"https://post.smzdm.com/p/{aid}/"
    hints: dict[str, Any] = {}
    roots: dict[int, dict[str, Any]] = {}
    replies: dict[int, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    common = {"channel_id": channel, "article_id": aid,
              "with_atta": 1, "with_smiles": 1, "with_self": 0}
    params: dict[str, Any] = {**common, "sort": "hot", "root_id": 0,
                              "limit": 20, "is_fold_comment": 0}
    root_pages = 0
    for page in range(max_pages):
        url = endpoint(params)
        got = get(url, proxy, timeout, referer)
        receipts.append(record(out, f"roots-{page:03d}", url, got))
        code, data = payload(got)
        if code != 0:
            hints["root_error_code"] = code
            break
        if page == 0:
            hints = {"total": data.get("total"), "total_root": data.get("total_root")}
        for row in list(data.get("rows") or []):
            if isinstance(row.get("comment_id"), int):
                roots[row["comment_id"]] = row
        root_pages += 1
        if not data.get("next_comment_id"):
            break
        params = {**common, "sort": "hot", "root_id": 0, "limit": 20,
                  "comment_id": data["next_comment_id"],
                  "sort_v2": data.get("next_sort_v2"),
                  "self_id": data.get("next_self_id"),
                  "is_fold_comment": data.get("next_has_fold_comment")}
    reply_hint = 0
    for root_id, root in list(roots.items()):
        hint = int(root.get("child_total") or 0)
        if hint <= 0:
            continue
        reply_hint += hint
        rp: dict[str, Any] = {**common, "sort": "old", "root_id": root_id,
                              "limit": 50, "comment_id": root_id,
                              "is_fold_comment": -1}
        for page in range(max_reply_pages):
            url = endpoint(rp)
            got = get(url, proxy, timeout, referer)
            receipts.append(record(out, f"replies-{root_id}-{page:03d}", url, got))
            code, data = payload(got)
            if code != 0:
                break
            rows = list(data.get("rows") or [])
            for row in rows:
                if isinstance(row.get("comment_id"), int):
                    replies[row["comment_id"]] = row
            if len(rows) < 50:
                break
            rp = {**rp, "comment_id": rows[-1].get("comment_id")}
    root_hint = hints.get("total_root") or hints.get("total")
    total_hint = hints.get("total")
    nodes_read = len(roots) + len(replies)
    coverage_closed = bool(
        isinstance(root_hint, int) and root_hint > 0 and root_hint == len(roots)
        and reply_hint == len(replies)
        and isinstance(total_hint, int) and total_hint == nodes_read)
    coverage_basis = ("total_root equals roots read, the sum of child_total equals replies read, "
                      "and total equals roots plus replies" if coverage_closed else
                      "one or more public coverage checks did not close; treat as a bounded sample")
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "article_id": aid,
        "channel_id": channel,
        "source_url": referer,
        "endpoint": BASE,
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": coverage_closed,
        "complete_basis": "coverage_closed: every public count matches; scope is this article's anonymous window",
        "root_hint": root_hint,
        "total_hint": total_hint,
        "root_pages": root_pages,
        "roots_read": len(roots),
        "reply_hint": reply_hint,
        "replies_read": len(replies),
        "nodes_read": nodes_read,
        "coverage_closed": coverage_closed,
        "coverage_basis": coverage_basis,
        "roots": [compact(row) for row in roots.values()],
        "replies": [{**compact(row), "reply_root_id": row.get("root_id")}
                    for row in replies.values()],
        "receipts": receipts,
        "limitations": [
            "The public comment API is an anonymous bounded window; hints are not proof of complete trees.",
            "Reply listing only accepts limit<=50; no hidden, folded or deleted comments are recovered.",
            "No login, cookie, token or browser profile is read or persisted.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=None)
    parser.add_argument("--article-id", default=None)
    parser.add_argument("--channel-id", type=int, default=None,
                        help="article channel id; detected from the public article page when omitted")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--max-pages", type=int, default=80)
    parser.add_argument("--max-reply-pages", type=int, default=20)
    args = parser.parse_args()
    supplied = args.url or args.article_id or ""
    aid = article_id(supplied)
    channel = args.channel_id or detect_channel(supplied, aid, args.proxy, args.timeout)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result = collect(aid, channel, args.proxy, args.timeout,
                     args.max_pages, args.max_reply_pages, out)
    (out / "smzdm-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("schema", "article_id", "channel_id", "roots_read", "root_hint",
                       "replies_read", "reply_hint", "root_pages", "coverage_closed", "complete")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
