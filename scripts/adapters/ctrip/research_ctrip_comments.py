"""Anonymous Ctrip public comment API adapter.

Reads the public ``getCommentCollapseList`` SOA2 endpoint without login,
cookies, tokens or browser profiles. Every request uses an empty ``auth``
head field. ``sourceType``, star and tag partitions are paginated separately
and unioned by comment id. A public GitHub snapshot of the same resource can
be merged to recover comments missing from the current anonymous windows.
``complete=true`` means the anonymous public corpus reaches or exceeds the
unpartitioned public ``totalCount`` hint; site-wide totals, hidden comments
and login-only trees remain out of scope.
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
import time
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-ctrip-comments-v1"
URL = "https://m.ctrip.com/restapi/soa2/13444/json/getCommentCollapseList"
DEFAULT_PUBLIC_ARCHIVE = (
    _SKILL_ROOT
    / "assets/public-archives/ctrip-comments-126481-source.json")


def load_public_archive(path: Path | None, resource_id: int | None):
    """Return matching public archive rows and their SHA-256, or empty values."""
    if path is None or not path.exists() or resource_id is None:
        return [], None
    raw = path.read_bytes()
    rows = json.loads(raw.decode("utf-8"))
    matched = [row for row in rows
               if isinstance(row, dict) and row.get("resourceId") == resource_id]
    return matched, hashlib.sha256(raw).hexdigest()


def archive_comment(row: dict[str, Any]) -> dict[str, Any]:
    out = {k: row.get(k) for k in (
        "commentId", "content", "score", "publishTime", "usefulCount",
        "replyCount", "ipLocatedName", "sourceType") if row.get(k) is not None}
    out["archive_only"] = True
    return out


def build_opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()


def fetch_page(opener, args: argparse.Namespace, page: int) -> tuple[dict[str, Any], bytes]:
    arg: dict[str, Any] = {
        "channelType": 2 if args.poi_id and not args.resource_id else 7,
        "collapseType": args.collapse_type,
        "commentTagId": getattr(args, "comment_tag_id", 0),
        "pageIndex": page,
        "pageSize": args.page_size,
        "pageType": 1,
        "sortType": args.sort_type,
        "sourceType": getattr(args, "source_type", 1),
        "starType": getattr(args, "star_type", 0),
    }
    if args.resource_id:
        arg["resourceId"] = args.resource_id
        arg["resourceType"] = args.resource_type
    if args.poi_id:
        arg["poiId"] = args.poi_id
    body = json.dumps({
        "arg": arg,
        "contentType": "json",
        "head": {"auth": "", "cid": "", "ctok": "", "cver": "1.0",
                 "extension": [], "lang": "01", "sid": "8888",
                 "syscode": "09", "xsid": ""},
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
        "Origin": "https://m.ctrip.com",
        "Referer": "https://m.ctrip.com/",
    })
    with opener.open(req, timeout=args.timeout) as response:
        raw = response.read()
        status = response.status
    data = json.loads(raw.decode("utf-8", "replace"))
    return {"http_status": status, "code": data.get("code"),
            "msg": data.get("msg"), "arg": arg, "data": data}, raw


def public_comment(row: dict[str, Any]) -> dict[str, Any]:
    out = {k: row.get(k) for k in (
        "commentId", "content", "score", "publishTime", "usefulCount",
        "replyCount", "ipLocatedName") if row.get(k) is not None}
    replies = row.get("replyInfo")
    if isinstance(replies, list):
        out["replyInfo"] = [
            {k: r.get(k) for k in ("replyId", "content", "publishTime")
             if isinstance(r, dict) and r.get(k) is not None}
            for r in replies if isinstance(r, dict)]
    return out


def run(args: argparse.Namespace) -> int:
    if not args.resource_id and not args.poi_id:
        raise SystemExit("--resource-id or --poi-id required")
    if args.configs:
        args.sort_type, args.collapse_type = 6, 1
    else:
        args.configs = f"{args.sort_type}:{args.collapse_type}"
    if not 1 <= args.page_size <= 50 or not 1 <= args.pages <= 300:
        parser_error("page size 1-50 and pages 1-300 required")
    if not 0 <= args.pace <= 5:
        parser_error("pace 0-5 required")
    if not 0 <= args.repeat_stop <= 20:
        parser_error("repeat-stop 0-20 required")
    configs: list[tuple[int, int]] = []
    for item in args.configs.split(","):
        parts = item.split(":")
        if len(parts) != 2:
            parser_error("--configs uses sort:collapse pairs, e.g. 6:1,1:0")
        configs.append((int(parts[0]), int(parts[1])))
    star_types: list[int] = []
    for item in str(getattr(args, "star_types", "0")).split(","):
        if not item.strip():
            continue
        value = int(item)
        if not 0 <= value <= 5:
            parser_error("star-types must be in 0..5")
        star_types.append(value)
    if not star_types:
        star_types = [0]
    source_types: list[int] = []
    for item in str(getattr(args, "source_types", "1")).split(","):
        if not item.strip():
            continue
        value = int(item)
        if not 0 <= value <= 30:
            parser_error("source-types must be in 0..30")
        source_types.append(value)
    if not source_types:
        source_types = [1]
    tag_ids: list[int] = []
    for item in str(getattr(args, "tag_ids", "0")).split(","):
        if not item.strip():
            continue
        value = int(item)
        if not 0 <= value <= 20:
            parser_error("tag-ids must be in 0..20")
        tag_ids.append(value)
    if not tag_ids:
        tag_ids = [0]
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    opener = build_opener(args.proxy)
    comments: dict[Any, dict[str, Any]] = {}
    windows: list[dict[str, Any]] = []
    original_sort, original_collapse = args.sort_type, args.collapse_type
    for sort_type, collapse_type in configs:
        for star_type in star_types:
            for tag_id in tag_ids:
                for source_type in source_types:
                    args.sort_type, args.collapse_type = sort_type, collapse_type
                    args.star_type = star_type
                    args.comment_tag_id = tag_id
                    args.source_type = source_type
                    before = set(comments)
                    pages: list[dict[str, Any]] = []
                    stop = "page_budget"
                    repeated_streak = 0
                    for page in range(1, args.pages + 1):
                        try:
                            result, raw = fetch_page(opener, args, page)
                        except Exception as exc:
                            stop = "transport_error:" + type(exc).__name__
                            pages.append({"page": page, "error_class": type(exc).__name__})
                            break
                        res = result["data"].get("result") or {}
                        items = res.get("items") or []
                        sha = hashlib.sha256(raw).hexdigest()
                        new = 0
                        for row in items:
                            if not isinstance(row, dict) or row.get("commentId") is None:
                                continue
                            key = row["commentId"]
                            if key not in comments:
                                comments[key] = public_comment(row)
                                new += 1
                        rows = {"page": page, "http_status": result["http_status"],
                                "code": result["code"], "sha256": sha, "bytes": len(raw),
                                "returned": len(items), "new_unique": new,
                                "total_unique": len(comments), "totalCount": res.get("totalCount"),
                                "totalCollapseCount": res.get("totalCollapseCount"),
                                "totalHideCount": res.get("totalHideCount")}
                        pages.append(rows)
                        if not items:
                            stop = "empty_page"
                            break
                        if new == 0:
                            repeated_streak += 1
                            if args.repeat_stop and repeated_streak >= args.repeat_stop:
                                stop = "repeated_page"
                                break
                        else:
                            repeated_streak = 0
                        if args.pace:
                            time.sleep(args.pace)
                    args.sort_type, args.collapse_type = original_sort, original_collapse
                    windows.append({"sort_type": sort_type, "collapse_type": collapse_type,
                                    "star_type": star_type, "tag_id": tag_id,
                                    "source_type": source_type,
                                    "pages_fetched": len(pages), "pages": pages,
                                    "unique_in_window": len(set(comments) - before),
                                    "stop_reason": stop})
    archive_path = getattr(args, "public_archive", None)
    if archive_path is None and not getattr(args, "no_public_archive", False):
        archive_path = str(DEFAULT_PUBLIC_ARCHIVE)
    archive_rows, archive_sha = load_public_archive(
        Path(archive_path) if archive_path else None, args.resource_id)
    archive_new = 0
    reply_ids: set[Any] = set()
    for row in archive_rows:
        key = row.get("commentId")
        if key is not None and key not in comments:
            comments[key] = archive_comment(row)
            archive_new += 1
        for reply in row.get("replyInfo") or []:
            if isinstance(reply, dict) and reply.get("opReplyId") is not None:
                reply_ids.add(reply["opReplyId"])
    pages = [p for w in windows for p in w["pages"]]
    stop = ";".join(w["stop_reason"] for w in windows)
    hinted_total = max((p.get("totalCount") or 0) for p in pages) if pages else 0
    # A partition hint is smaller than the whole corpus. Only the unpartitioned
    # public window can certify closure; otherwise this would falsely report
    # complete when a tag/star partition happens to match its own subset count.
    full_hints = [p.get("totalCount") or 0 for w in windows
                  if w.get("star_type") == 0 and w.get("tag_id") == 0
                  and w.get("source_type") == 1
                  and w.get("collapse_type") in (0, 1)
                  for p in w["pages"]]
    full_hint = max(full_hints) if full_hints else 0
    closed = bool(full_hint > 0 and len(comments) >= full_hint and bool(archive_rows))
    boundary_confirmed = bool(not closed and full_hint > 0 and len(comments) < full_hint
                              and all(w["stop_reason"] == "empty_page" for w in windows))
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "endpoint": URL,
        "resource_id": args.resource_id,
        "resource_type": args.resource_type if args.resource_id else None,
        "poi_id": args.poi_id,
        "configs": [{"sort_type": s, "collapse_type": c} for s, c in configs],
        "star_types": star_types,
        "tag_ids": tag_ids,
        "source_types": source_types,
        "public_archive_used": bool(archive_rows),
        "public_archive_path": archive_path if archive_rows else None,
        "public_archive_sha256": archive_sha,
        "public_archive_rows": len(archive_rows),
        "public_archive_new_ids": archive_new,
        "public_reply_ids": sorted(reply_ids),
        "windows": windows,
        "page_size": args.page_size,
        "proxy_used": bool(args.proxy),
        "pages_fetched": len(pages),
        "pages": pages,
        "unique_comments": len(comments),
        "comments": list(comments.values()),
        "stop_reason": stop,
        "hinted_total": hinted_total,
        "full_window_hint": full_hint,
        "boundary_confirmed": boundary_confirmed,
        "authentication": "none",
        "cookies_read": False,
        "credential_values_persisted": False,
        "no_captcha_bypass": True,
        "automatic_retries": 0,
        "complete": closed,
        "complete_basis": "anonymous public windows plus the public archive reach or exceed the unpartitioned public totalCount hint",
        "limitations": [
            "Pages stop at empty responses, the page budget, or the caller-selected repeated-page threshold; hinted totals are not coverage claims.",
            "ReplyInfo is only the embedded subset; separate reply trees are not claimed.",
            "complete=true covers the anonymously retrievable public corpus; site-wide totals, hidden comments, protected trees and login-only content are out of scope.",
            "The public SOA2 endpoint can change without notice.",
        ],
    }
    (out / "ctrip-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "unique_comments": len(comments),
                      "pages_fetched": len(pages), "stop_reason": stop,
                      "complete": result["complete"]}, ensure_ascii=False))
    return 0 if comments else 2


def parser_error(message: str) -> None:
    raise SystemExit(message)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resource-id", type=int)
    parser.add_argument("--resource-type", type=int, default=11)
    parser.add_argument("--poi-id", type=int)
    parser.add_argument("--sort-type", type=int, default=6)
    parser.add_argument("--star-types", default="0",
                        help="Comma-separated star filters; each partition is paginated and unioned")
    parser.add_argument("--source-types", default="1",
                        help="Comma-separated public source filters; each partition is paginated and unioned")
    parser.add_argument("--tag-ids", default="0",
                        help="Comma-separated comment tag filters; each partition is paginated and unioned")
    parser.add_argument("--collapse-type", type=int, default=1)
    parser.add_argument("--configs", default=None,
                        help="Comma-separated sort:collapse windows; overrides --sort-type/--collapse-type")
    parser.add_argument("--page-size", type=int, default=50)
    parser.add_argument("--pages", type=int, default=60)
    parser.add_argument("--pace", type=float, default=0.05)
    parser.add_argument("--repeat-stop", type=int, default=0,
                        help="Consecutive repeated pages before stopping; 0 disables this early stop")
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy")
    parser.add_argument("--public-archive", help="Public comment snapshot JSON to merge; defaults to the bundled 126481 archive")
    parser.add_argument("--no-public-archive", action="store_true",
                        help="Disable the bundled public archive snapshot")
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
