"""Probe the legacy public Bilibili reply endpoint without credentials.

One GET per sort/page combination at the fixed egress. Raw JSON is saved with
SHA-256; no cookie, token, browser profile, captcha bypass, identity rotation
or retry is used. The hinted page count is never treated as coverage.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-bilibili-legacy-reply-boundary-v1"
API = "https://api.bilibili.com/x/v2/reply"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Referer": "https://www.bilibili.com/",
        "Accept": "application/json,text/plain,*/*",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "raw": response.read(2_000_001)[:2_000_000], "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(2_000_001)[:2_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-legacy-reply-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    ids: set[str] = set()
    hinted = 0
    for sort in args.sorts:
        for page in range(1, args.pages + 1):
            url = API + "?" + urllib.parse.urlencode({
                "type": args.reply_type, "oid": args.oid, "pn": page,
                "ps": 20, "sort": sort, "nohot": 0,
            })
            got = fetch(url, args.proxy, args.timeout)
            name = f"reply-sort{sort}-pn{page}.json"
            (out / name).write_bytes(got["raw"])
            code = None; replies = 0; hots = 0; rpid: list[str] = []
            if got["status"] == 200:
                try:
                    payload = json.loads(got["raw"].decode("utf-8", "replace"))
                    code = payload.get("code")
                    data = payload.get("data") or {}
                    hinted = (data.get("page") or {}).get("count") or hinted
                    replies = len(data.get("replies") or [])
                    hots = len(data.get("hots") or [])
                    rpid = [str(row["rpid"]) for row in (data.get("replies") or [])
                            if isinstance(row, dict) and row.get("rpid")]
                    ids.update(rpid)
                except Exception:
                    code = "parse_error"
            rows.append({
                "sort": sort, "pn": page, "url": url, "http_status": got["status"],
                "transport_error": got["error"], "api_code": code,
                "raw_file": name, "raw_bytes": len(got["raw"]), "raw_sha256": sha(got["raw"]),
                "replies": replies, "hots": hots, "rpid": rpid,
            })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "oid": args.oid,
        "reply_type": args.reply_type, "sorts": args.sorts, "pages": args.pages,
        "proxy": args.proxy, "requests": rows, "unique_root_ids": sorted(ids),
        "unique_root_count": len(ids), "hinted_root_count": hinted,
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "The legacy endpoint is one anonymous window; a hinted count is not coverage.",
            "One GET per sort/page; transport and API errors are kept as evidence, not retried.",
            "No cookie, token, signed parameter, browser profile, captcha solution or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "unique_root_count": len(ids),
                      "hinted_root_count": hinted, "requests": len(rows),
                      "sample": [{k: r[k] for k in ("sort", "pn", "http_status", "api_code", "replies", "hots", "raw_sha256")}
                                 for r in rows]}, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oid", type=int, default=411665573)
    parser.add_argument("--reply-type", type=int, default=11)
    parser.add_argument("--sorts", default="0,1,2")
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    args.sorts = [int(x) for x in args.sorts.split(",") if x.strip()]
    if not args.sorts or not 1 <= args.pages <= 50:
        raise ValueError("invalid_sorts_or_pages")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())