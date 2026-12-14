"""Read a public Douban group topic's full comment tree through anonymous rexxar.

The public mobile rexxar comment endpoints return paginated root comments and,
for each root, paginated replies. No login, cookie, token, browser profile,
CAPTCHA bypass, identity rotation or automatic retry is used. API-declared
totals are recorded but never treated as proof of a complete platform tree.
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

import argparse, datetime, hashlib, json, re, time, urllib.parse
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-douban-rexxar-tree-v1"
UA = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/146.0 Mobile Safari/537.36")
BASE = "https://m.douban.com/rexxar/api/v2/group/topic"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(value: bytes | str) -> str:
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def topic_id(value: str) -> str:
    match = re.search(r"/group/topic/(\d+)", value or "")
    candidate = match.group(1) if match else (value or "").strip()
    if not candidate.isdigit():
        raise ValueError("douban_topic_id_required")
    return candidate


def get_json(url: str, referer: str, timeout: int, proxy: str | None) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={
        "User-Agent": UA, "Accept": "application/json",
        "Accept-Language": "zh-CN,zh;q=0.9", "Referer": referer,
    })
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            status = response.status
    except HTTPError as exc:
        raw = exc.read() or b""
        status = exc.code
    except (URLError, TimeoutError, OSError):
        raw, status = b"", None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {}
    return {"json": payload if isinstance(payload, dict) else {},
            "http_status": status, "raw_sha256": sha(raw), "raw_bytes": len(raw)}


def save(out: Path, name: str, response: dict[str, Any]) -> dict[str, Any]:
    raw = json.dumps(response["json"], ensure_ascii=False, sort_keys=True).encode("utf-8")
    (out / name).write_bytes(raw)
    return {"file": name, "http_status": response["http_status"],
            "raw_bytes": len(raw), "raw_sha256": sha(raw)}


def comment_row(row: dict[str, Any], parent: str | None) -> dict[str, Any]:
    author = row.get("author") if isinstance(row.get("author"), dict) else {}
    return {
        "id": str(row.get("id")) if row.get("id") is not None else None,
        "parent_comment_id": parent,
        "text": str(row.get("text") or ""),
        "author_name": author.get("name"),
        "author_id": author.get("id"),
        "create_time": row.get("create_time"),
        "vote_count": row.get("vote_count"),
        "ip_location": row.get("ip_location"),
        "is_folded": row.get("is_folded"),
        "is_deleted": row.get("is_deleted"),
        "photos": [p.get("url") or p.get("uri") for p in (row.get("photos") or [])
                   if isinstance(p, dict)],
        "uri": row.get("uri"),
        "replies_hinted": row.get("total_replies"),
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_credential_free_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "douban-rexxar-tree-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    tid = topic_id(args.topic)
    referer = f"https://www.douban.com/group/topic/{tid}/"
    detail = get_json(f"{BASE}/{tid}/", referer, args.timeout, args.proxy)
    detail_receipt = save(out, "topic-detail.json", detail)
    roots: dict[str, dict[str, Any]] = {}
    root_receipts: list[dict[str, Any]] = []
    hinted_roots: int | None = None
    for page in range(1, args.max_root_pages + 1):
        if page > 1 and args.pause_seconds:
            time.sleep(args.pause_seconds)
        query = urllib.parse.urlencode({
            "start": (page - 1) * args.count, "count": args.count,
            "resp_type": "c_dict", "topic_id": tid,
            "order_by": "time_asc", "nested": 1,
        })
        response = get_json(f"{BASE}/{tid}/comments?{query}", referer, args.timeout, args.proxy)
        receipt = save(out, f"roots-{page:03d}.json", response)
        rows = response["json"].get("comments") or []
        hinted_roots = response["json"].get("total", hinted_roots)
        for row in rows:
            if isinstance(row, dict) and row.get("id") is not None:
                cid = str(row["id"])
                roots.setdefault(cid, comment_row(row, None))
                for preview in (row.get("replies") or []):
                    if isinstance(preview, dict) and preview.get("id") is not None:
                        rid = str(preview["id"])
                        roots.setdefault(rid, comment_row(preview, cid))
        receipt["replies_on_page"] = len(rows)
        receipt["unique_so_far"] = len(roots)
        root_receipts.append(receipt)
        start = (page - 1) * args.count + len(rows)
        if not rows or (hinted_roots is not None and start >= hinted_roots):
            break
    reply_receipts: list[dict[str, Any]] = []
    targets = [cid for cid, row in roots.items()
               if (row.get("replies_hinted") or 0) > 0]
    for index, cid in enumerate(targets, 1):
        if args.pause_seconds:
            time.sleep(args.pause_seconds)
        rows_for_reply: dict[str, dict[str, Any]] = {}
        for page in range(1, args.max_reply_pages + 1):
            query = urllib.parse.urlencode({"start": (page - 1) * args.count,
                                            "count": args.count})
            response = get_json(f"{BASE}/{tid}/comment/{cid}/replies?{query}",
                                referer, args.timeout, args.proxy)
            receipt = save(out, f"replies-{index:03d}-{page:03d}.json", response)
            rows = response["json"].get("replies") or []
            for row in rows:
                if isinstance(row, dict) and row.get("id") is not None:
                    rows_for_reply[str(row["id"])] = comment_row(row, cid)
            receipt["parent_comment_id"] = cid
            receipt["replies_on_page"] = len(rows)
            reply_receipts.append(receipt)
            start = (page - 1) * args.count + len(rows)
            total = response["json"].get("total")
            if not rows or (total is not None and start >= total):
                break
        roots.update(rows_for_reply)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "topic_id": tid,
        "topic_referer": referer, "api_root_total": hinted_roots,
        "unique_comment_nodes": len(roots),
        "explicit_reply_fetches": len(targets),
        "detail": detail_receipt, "root_pages": root_receipts,
        "reply_pages": reply_receipts,
        "comments": [roots[key] for key in sorted(roots, key=lambda x: int(x))],
        "complete": False,
        "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "API-declared totals are hints; hidden, deleted and private comments are not inferred.",
            "Root previews and explicit reply pages are de-duplicated by comment id.",
            "No login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or retry is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "api_root_total": hinted_roots,
                      "unique_comment_nodes": len(roots),
                      "explicit_reply_fetches": len(targets),
                      "complete": False}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", required=True, help="public Douban group topic URL or numeric id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--max-root-pages", type=int, default=20)
    parser.add_argument("--max-reply-pages", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--pause-seconds", type=float, default=0.1)
    parser.add_argument("--proxy", default=None)
    args = parser.parse_args(argv)
    if not 1 <= args.count <= 100 or not 0 <= args.pause_seconds <= 5:
        raise ValueError("invalid_count_or_pause")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
