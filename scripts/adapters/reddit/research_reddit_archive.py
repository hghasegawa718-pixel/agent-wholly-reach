"""Read a Reddit post's public comment tree from Arctic Shift.

Arctic Shift is a credential-free public archive of Reddit comments. This
adapter reads one bounded archive snapshot, flattens the nested tree, and keeps
the original response as evidence. It never reads cookies, login state or a
browser profile, and never claims that an archive snapshot is a complete live
tree.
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
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener, urlopen

SCHEMA = "research-reddit-archive-v1"
API = "https://arctic-shift.photon-reddit.com/api/comments/tree"
HEADERS = {
    "User-Agent": "deep-research-loop-reddit-archive/1.0 (public read-only research)",
    "Accept": "application/json",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def post_id(value: str) -> str:
    text = str(value or "").strip()
    parts = [part for part in urlsplit(text).path.split("/") if part] if "://" in text else [text]
    if "://" in text:
        parsed = urlsplit(text)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
            "www.reddit.com", "reddit.com", "old.reddit.com", "redd.it"
        }:
            raise ValueError("reddit_url_required")
    if "comments" in parts:
        index = parts.index("comments")
        if index + 1 >= len(parts):
            raise ValueError("post_id_missing")
        candidate = parts[index + 1]
    elif parts:
        candidate = parts[0]
    else:
        raise ValueError("post_id_missing")
    if not candidate.isalnum() or not 4 <= len(candidate) <= 20:
        raise ValueError("invalid_post_id")
    return candidate


def children(replies) -> list:
    if isinstance(replies, dict):
        data = replies.get("data")
        if isinstance(data, dict):
            rows = data.get("children")
            return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
        return []
    if isinstance(replies, list):
        return [row for row in replies if isinstance(row, dict)]
    return []


def flatten(rows, parent_depth=0):
    comments = []
    for row in rows:
        data = row.get("data") if isinstance(row.get("kind"), str) or "data" in row else row
        if not isinstance(data, dict):
            continue
        body = data.get("body")
        if not isinstance(body, str):
            continue
        depth = parent_depth
        comments.append({
            "id": data.get("id"),
            "name": data.get("name"),
            "parent_id": data.get("parent_id"),
            "link_id": data.get("link_id"),
            "author": data.get("author"),
            "body": body[:12000],
            "created_utc": data.get("created_utc"),
            "score": data.get("score"),
            "permalink": data.get("permalink"),
            "subreddit": data.get("subreddit"),
            "depth": depth,
        })
        nested = children(data.get("replies"))
        comments.extend(flatten(nested, depth + 1))
    return comments


def fetch(api_url: str, timeout: int, proxy: str | None = None):
    request = Request(api_url, headers=HEADERS)
    try:
        opener = build_opener(ProxyHandler({"http": proxy, "https": proxy})) if proxy else None
        with (opener.open(request, timeout=timeout) if opener
              else urlopen(request, timeout=timeout)) as response:
            raw = response.read(30_000_001)
            return response.status, raw[:30_000_000], None
    except HTTPError as exc:
        return exc.code, exc.read(4096), "http_" + str(exc.code)
    except (URLError, TimeoutError, OSError) as exc:
        return None, b"", type(exc).__name__


def write_result(output: Path, result: dict):
    marker = output / "reddit-archive-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA,
        "status": result["status"],
        "roots": result.get("roots_returned"),
        "comments": result.get("comments_returned"),
        "max_depth": result.get("max_depth"),
        "error": result.get("error"),
    }, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Reddit post URL or bare post id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--limit", type=int, default=25000,
                        help="Arctic Shift tree limit; deep-tree default since 1.6.145")
    parser.add_argument("--start-breadth", type=int, default=0,
                        help="Arctic Shift breadth expansion parameter (0 omits it)")
    parser.add_argument("--start-depth", type=int, default=0,
                        help="Arctic Shift depth expansion parameter (0 omits it)")
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--proxy", default=None,
                        help="Optional explicit http(s)://host:port proxy, no credentials")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 30000 or not 10 <= args.timeout <= 300:
        parser.error("limit 1-30000 and timeout 10-300 required")
    if not 0 <= args.start_breadth <= 5000 or not 0 <= args.start_depth <= 5000:
        parser.error("start_breadth and start_depth must be 0-5000")
    output = Path(args.output_dir).resolve()
    marker = output / "reddit-archive-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        identifier = post_id(args.url)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    params = {"link_id": "t3_" + identifier, "limit": args.limit}
    if args.start_breadth:
        params["start_breadth"] = args.start_breadth
    if args.start_depth:
        params["start_depth"] = args.start_depth
    api_url = API + "?" + urlencode(params)
    status, raw, error = fetch(api_url, args.timeout, args.proxy)
    raw_path = output / "reddit-archive-raw.json"
    raw_path.write_bytes(raw)
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "failed",
        "post_id": identifier,
        "attempted_url": api_url,
        "http_status": status,
        "api_parameters": params,
        "proxy_used": bool(args.proxy),
        "error": error,
        "roots_returned": 0,
        "comments_returned": 0,
        "nested_rows_returned": 0,
        "max_depth": None,
        "comments": [],
        "complete": False,
        "automatic_retries": 0,
        "cookies_read": False,
        "tool": {"name": "arctic_shift_public_archive", "read_only": True},
        "files": [{"relative_path": raw_path.name, "bytes": len(raw), "sha256": sha256(raw)}],
        "limitations": [
            "Archive ingestion may lag live Reddit; absence here is not proof that a comment never existed.",
            "The response window is bounded by --limit; no claim of a complete live tree is made.",
            "An explicit proxy only selects an egress path; it never supplies identity or credentials.",
            "No login, cookie, token, browser profile or challenge-solving attempt is performed.",
        ],
    }
    if error is None:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            result["error"] = "invalid_json"
        else:
            rows = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                result["error"] = "invalid_archive_payload"
            else:
                comments = flatten(rows)
                result.update({
                    "status": "ok", "error": None,
                    "roots_returned": len(rows),
                    "comments_returned": len(comments),
                    "nested_rows_returned": max(0, len(comments) - len(rows)),
                    "max_depth": max((row["depth"] for row in comments), default=None),
                    "comments": comments,
                })
    return write_result(output, result)


if __name__ == "__main__":
    raise SystemExit(main())
