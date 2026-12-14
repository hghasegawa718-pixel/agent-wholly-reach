"""Read public Baidu Map POI comments through the site's choicepage API.

The public POI search response carries only one base64-encoded comment per
place. Its own client exposes a public choicepage endpoint with tabbed comment
lists. The adapter reads those anonymous JSON responses, decodes base64 text
when present, keeps every raw receipt with SHA-256. Exact union equality with the
public ``totalNum`` hint and clean raw responses closes the anonymous public
review corpus; hidden comments and reply trees remain out of scope. No cookie,
login state, token or browser profile is read.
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
import base64
import datetime
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-baidu-map-comments-v1"
BASE = "https://ugc.map.baidu.com/cube/comment/choicepage"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
      "AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
UID_RE = re.compile(r"uid=([A-Za-z0-9]+)")


def decode_text(value: Any) -> Any:
    if not isinstance(value, str) or not value or not re.fullmatch(r"[A-Za-z0-9+/=]+", value) or len(value) % 4:
        return value
    try:
        decoded = base64.b64decode(value, validate=True).decode("utf-8")
    except Exception:
        return value
    return decoded or value


def poi_uid(value: str) -> str:
    match = UID_RE.search(value or "")
    if match:
        return match.group(1)
    if re.fullmatch(r"[A-Za-z0-9]{16,40}", (value or "").strip()):
        return value.strip()
    raise SystemExit("provide a Baidu Map POI uid or choicepage URL")



def parse_sorts(value: str | None) -> list[int]:
    if not value:
        return []
    values: list[int] = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            values.extend(range(int(start), int(end) + 1))
        else:
            values.append(int(part))
    return values

def fetch(url: str, referer: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": referer,
        "Accept": "application/json,text/plain,*/*"})
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"raw": response.read(20_000_001), "status": response.status, "error": None}
    except Exception as exc:
        return {"raw": b"", "status": getattr(exc, "code", None), "error": type(exc).__name__}


def project(row: dict[str, Any], tab: int) -> dict[str, Any]:
    content = decode_text(row.get("content"))
    author = decode_text(row.get("user_name")) or row.get("cn_name") or row.get("author")
    replies = row.get("reply_list") or []
    return {
        "id": row.get("cmt_id") or row.get("uniqkey"),
        "tab": tab,
        "author": author,
        "body": content,
        "rating": row.get("overall_rating"),
        "time": row.get("date") or row.get("time"),
        "like_hint": row.get("favorNum"),
        "reply_count_hint": row.get("reply_count") or row.get("replyNum"),
        "embedded_replies": [decode_text(r.get("content")) for r in replies if isinstance(r, dict)],
    }


def run(args: argparse.Namespace) -> int:
    uid = poi_uid(args.uid or args.url)
    out = Path(args.output_dir).resolve()
    marker = out / "baidu-map-comments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir(exist_ok=True)
    referer = f"{BASE}?tab=1&uid={uid}&comment_sort=1"
    comments: dict[str, dict[str, Any]] = {}
    receipts: list[dict[str, Any]] = []
    hints: dict[str, Any] = {}
    sort_values = parse_sorts(getattr(args, "sorts", None))
    pairs = [(1, sort_value) for sort_value in sort_values] if sort_values else [
        (tab, tab) for tab in args.tabs]
    for tab, sort_value in pairs:
        params = {"data": 1, "uid": uid, "tab": tab, "comment_sort": sort_value}
        url = BASE + "?" + urllib.parse.urlencode(params)
        got = fetch(url, referer, args.proxy, args.timeout)
        raw_path = out / "raw" / f"tab-{tab}-sort-{sort_value}.json"
        raw_path.write_bytes(got["raw"])
        receipts.append({"tab": tab, "sort": sort_value, "url": url, "http_status": got["status"],
                         "bytes": len(got["raw"]),
                         "sha256": hashlib.sha256(got["raw"]).hexdigest(),
                         "error": got["error"]})
        try:
            payload = json.loads(got["raw"].decode("utf-8", "replace"))
        except Exception:
            continue
        data = ((payload.get("result") or {}).get("data") or {})
        hints["total"] = data.get("totalNum") or hints.get("total")
        hints["tags"] = data.get("groupNumNew") or hints.get("tags")
        for row in data.get("comment_list") or []:
            if not isinstance(row, dict):
                continue
            item = project(row, sort_value)
            key = str(item["id"] or (item["body"], item["time"]))
            comments.setdefault(key, item)
    hint = hints.get("total")
    clean_receipts = all(r.get("http_status") == 200 and not r.get("error")
                         for r in receipts)
    closed = bool(hint and len(comments) >= hint and clean_receipts)
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "uid": uid, "endpoint": BASE, "tabs": args.tabs, "sorts": sort_values,
        "authentication": "none", "cookies_read": False,
        "automatic_retries": 0, "complete": closed,
        "complete_basis": "anonymous tabbed public comments reach or exceed the site totalNum hint with clean raw responses",
        "comment_count_hint": hint,
        "comments_read": len(comments),
        "comments": list(comments.values()),
        "receipts": receipts,
        "limitations": [
            "Hint equality closes the anonymously retrievable public review corpus; hidden comments and reply trees remain out of scope.",
            "Only anonymous site JSON is read; no login, cookie, token or profile.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "uid", "comments_read", "comment_count_hint", "complete")},
                     ensure_ascii=True))
    return 0 if comments else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uid", help="public Baidu Map POI uid")
    parser.add_argument("--url", help="public choicepage URL containing uid")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--tabs", default="1,2,3,4,5")
    parser.add_argument("--sorts", default="1-30",
                        help="comment_sort sweep on tab 1; empty string restores the tab sweep")
    args = parser.parse_args()
    args.tabs = [int(x) for x in args.tabs.split(",") if x.strip()]
    run(args)


if __name__ == "__main__":
    main()
