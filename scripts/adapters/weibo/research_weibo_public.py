"""Read the public Weibo hot-search endpoint without account credentials."""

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
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


SCHEMA = "research-weibo-public-v1"
ENDPOINT = "https://weibo.com/ajax/side/hotSearch"
HEADERS = {
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://weibo.com/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Safari/537.36"
    ),
}


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalized_item(row, index):
    word = str(row.get("word") or row.get("note") or "").strip()
    query = str(row.get("word_scheme") or word)
    return {
        "rank": row.get("rank") or index,
        "word": word or None,
        "note": row.get("note"),
        "category": row.get("category"),
        "hot_value": row.get("num"),
        "label": row.get("label_name"),
        "mid": str(row.get("mid")) if row.get("mid") is not None else None,
        "url": (
            "https://s.weibo.com/weibo?" + urlencode({"q": query})
            if query else None
        ),
        "public_flags": {
            key: row.get(key)
            for key in ("is_ad", "is_new", "is_hot", "is_recommend")
            if key in row
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=("hot-search",), default="hot-search")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    if not 5 <= args.timeout <= 120:
        parser.error("--timeout must be between 5 and 120")
    output = Path(args.output_dir).resolve()
    marker = output / "weibo-public-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)

    request = Request(
        ENDPOINT + "?" + urlencode({"rnd": datetime.datetime.now().timestamp()}),
        headers=HEADERS,
    )
    try:
        with urlopen(request, timeout=args.timeout) as response:
            raw = response.read()
            http_status = response.status
            content_type = response.headers.get("Content-Type")
    except HTTPError as exc:
        raw = exc.read()
        http_status = exc.code
        content_type = exc.headers.get("Content-Type")
    except (URLError, TimeoutError, OSError) as exc:
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "action": args.action,
            "error": {"code": "UPSTREAM_ERROR", "message": str(exc)},
            "automatic_retries": False,
        }
        marker.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result, ensure_ascii=True))
        return 2

    raw_path = output / "weibo-hot-search-raw.json"
    raw_path.write_bytes(raw)
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        value = None
    if http_status != 200 or not isinstance(value, dict) or value.get("ok") != 1:
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "action": args.action,
            "http_status": http_status,
            "content_type": content_type,
            "error": {
                "code": (
                    "NEED_LOGIN"
                    if b"visitor" in raw.lower() or b"login" in raw.lower()
                    else "INVALID_UPSTREAM_RESPONSE"
                ),
                "message": (
                    value.get("message")
                    if isinstance(value, dict) else "non-JSON response"
                ),
            },
            "files": [{
                "relative_path": raw_path.name,
                "bytes": raw_path.stat().st_size,
                "sha256": file_sha256(raw_path),
            }],
            "automatic_retries": False,
        }
    else:
        data = value.get("data") or {}
        rows = data.get("realtime") or []
        items = [
            normalized_item(row, index)
            for index, row in enumerate(rows[:args.limit], 1)
            if isinstance(row, dict)
        ]
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "ok" if items else "no_gain",
            "action": args.action,
            "http_status": http_status,
            "content_type": content_type,
            "items": items,
            "error": None,
            "tool": {
                "name": "weibo-public-hot-search",
                "read_only": True,
            },
            "files": [{
                "relative_path": raw_path.name,
                "bytes": raw_path.stat().st_size,
                "sha256": file_sha256(raw_path),
            }],
            "automatic_retries": False,
            "limitations": [
                "This endpoint returns hot-search discovery metadata, not post bodies or comment trees.",
                "A selected topic still requires a separate public post/thread read.",
                "Ranking is a service-provided snapshot and may change.",
            ],
        }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["status"] in {"ok", "no_gain"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
