"""Read public Bilibili articles (专栏) and their visible replies anonymously.

Uses the public article view endpoint and the public reply API with type=12.
No login, cookie, token, browser profile or signature replay is used.
Article text, author metadata and replies are bounded samples; service counters
are hints only and every result remains complete=false.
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
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-bilibili-article-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
ARTICLE_ID = re.compile(r"(?:cv(\d+)|/read/(\d+)|[?&]id=(\d+))")
TAG = re.compile(r"<[^>]+>")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def parse_article_id(value: str) -> str | None:
    for match in ARTICLE_ID.finditer(value or ""):
        for group in match.groups():
            if group:
                return group
    if (value or "").strip().isdigit():
        return value.strip()
    return None


def fetch(url: str, referer: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={"User-Agent": UA, "Referer": referer,
                                    "Accept": "application/json,text/plain,*/*"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(20_000_001)
            return {"http_status": response.status, "raw": raw[:20_000_000], "error": None}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "error": type(exc).__name__}


def html_to_text(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<br\s*/?>|</p>|</div>", "\n", value, flags=re.I)
    text = html.unescape(TAG.sub("", text))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def normalize_article(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    author = data.get("author") if isinstance(data.get("author"), dict) else {}
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    return {
        "id": data.get("id"), "title": data.get("title"), "summary": data.get("summary"),
        "author": author.get("name"), "author_mid": author.get("mid"),
        "publish_time": data.get("publish_time"),
        "words_hint": data.get("words"),
        "stats_hint": {key: stats.get(key) for key in ("view", "reply", "like", "favorite", "coin", "share")
                       if key in stats},
        "body_text": html_to_text(data.get("content")),
        "body_html_bytes": len((data.get("content") or "").encode("utf-8")),
    }


def normalize_replies(payload: dict[str, Any]) -> list[dict[str, Any]]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    rows: list[dict[str, Any]] = []
    for reply in (data.get("replies") or []) + (data.get("top_replies") or []):
        if not isinstance(reply, dict):
            continue
        member = reply.get("member") if isinstance(reply.get("member"), dict) else {}
        content = reply.get("content") if isinstance(reply.get("content"), dict) else {}
        rows.append({
            "rpid": reply.get("rpid"), "author": member.get("uname"),
            "body": content.get("message"), "timestamp": reply.get("ctime"),
            "like_hint": reply.get("like"),
            "parent": reply.get("parent"), "root": reply.get("root"),
        })
    return rows


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    article_id = parse_article_id(args.url or args.article_id or "")
    if not article_id:
        raise ValueError("public_article_url_or_id_required")
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-article-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    referer = f"https://www.bilibili.com/read/cv{article_id}/"
    receipts: list[dict[str, Any]] = []
    article: dict[str, Any] = {}
    replies: list[dict[str, Any]] = []
    seen: set[str] = set()
    cursor = 0
    retries = 0
    for index in range(max(1, args.comment_pages) + 1):
        if index == 0:
            url = "https://api.bilibili.com/x/article/view?" + urlencode({"id": article_id})
            kind = "article"
        else:
            url = "https://api.bilibili.com/x/v2/reply/main?" + urlencode({
                "type": 12, "oid": article_id, "mode": args.sort, "next": cursor, "ps": 20})
            kind = "comments"
        response = fetch(url, referer, args.proxy, args.timeout)
        if kind == "article" and response["error"] is None:
            try:
                early = json.loads(response["raw"].decode("utf-8"))
            except ValueError:
                early = {}
            if str(early.get("code")) in {"-509", "-352", "-412"} and retries < args.max_retries:
                retries += 1
                time.sleep(2 * retries)
                response = fetch(url, referer, args.proxy, args.timeout)
        raw_path = out / f"{kind}-{index}.json"
        raw_path.write_bytes(response["raw"])
        payload: dict[str, Any] = {}
        if response["error"] is None:
            try:
                payload = json.loads(response["raw"].decode("utf-8"))
            except ValueError:
                response["error"] = "invalid_json"
        batch: list[dict[str, Any]] = []
        if kind == "article":
            if payload.get("code") == 0 or str(payload.get("code")) == "0":
                article = normalize_article(payload)
            else:
                response["error"] = "article_api_code"
        else:
            batch = normalize_replies(payload)
            fresh = 0
            for row in batch:
                key = str(row.get("rpid") or "")
                if key and key not in seen:
                    seen.add(key); replies.append(row); fresh += 1
            data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
            cursor_obj = data.get("cursor") if isinstance(data.get("cursor"), dict) else {}
            cursor = int(cursor_obj.get("next") or 0)
            response["is_end"] = bool(cursor_obj.get("is_end"))
        receipts.append({"kind": kind, "url": url, "http_status": response["http_status"],
                         "bytes": len(response["raw"]), "raw_file": raw_path.name,
                         "raw_sha256": hashlib.sha256(response["raw"]).hexdigest(),
                         "api_code": payload.get("code"), "error": response["error"],
                         "rows": len(batch) if kind == "comments" else (1 if article else 0),
                         "cursor": cursor})
        if kind == "comments" and (not batch or response.get("is_end") or not cursor):
            break
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "article_id": article_id,
        "status": "ok" if article else "failed", "article": article,
        "replies": replies, "replies_returned": len(replies),
        "receipts": receipts, "complete": False, "authentication": "none",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": retries,
        "limitations": [
            "Article body and replies are a bounded anonymous public projection.",
            "Counter fields are service hints and do not prove a complete discussion.",
            "No user login, cookie, token, browser profile or challenge solving is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "article_id", "replies_returned")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--article-id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--sort", type=int, default=3)
    parser.add_argument("--comment-pages", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-retries", type=int, default=1)
    args = parser.parse_args(argv)
    if not 10 <= args.timeout <= 120:
        parser.error("timeout_10_120_required")
    if not 0 <= args.max_retries <= 2:
        parser.error("max_retries_0_2_required")
    if not 0 <= args.comment_pages <= 20:
        parser.error("comment_pages_0_20_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
