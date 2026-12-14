"""Read public SMZDM article pages with their visible comments and replies.

The first-party article HTML returned to anonymous visitors includes SSR
comment nodes. This adapter reads that public page only, keeps the raw HTML,
and extracts root comments plus visible replies. No login, cookie, token or
browser profile is read. Every result is a bounded sample (complete=false).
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
from pathlib import Path
from typing import Any
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-smzdm-article-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
ARTICLE = re.compile(r"^https://www\.smzdm\.com/p/(\d+)/?")
ARTICLE_NODE = re.compile(r'<article class="comment-(item|reply-item)" data-comment-id="(\d+)"')
TAG = re.compile(r"<[^>]+>")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def text_of(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\n{3,}", "\n\n", html.unescape(TAG.sub("", value))).strip()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
                                    "Referer": "https://www.smzdm.com/"})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(30_000_001)
            return {"http_status": response.status, "raw": raw[:30_000_000],
                    "text": raw[:30_000_000].decode("utf-8", "replace"), "error": None}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "text": "", "error": type(exc).__name__}


def normalize(url: str, text: str, http_status: int | None) -> dict[str, Any]:
    title_match = re.search(r"<title>(.*?)</title>", text, re.S)
    h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', text, re.S)
    nodes = list(ARTICLE_NODE.finditer(text))
    comments: list[dict[str, Any]] = []
    current_root: str | None = None
    for index, match in enumerate(nodes):
        start = match.start()
        end = nodes[index + 1].start() if index + 1 < len(nodes) else len(text)
        block = text[start:end]
        kind, comment_id = match.group(1), match.group(2)
        author_match = re.search(r'class="[^"]*(?:nickname|author-name)[^"]*"[^>]*>(.*?)</a>', block, re.S)
        body_match = re.search(r'class="comment-content__text"[^>]*>(.*?)</p>', block, re.S)
        time_match = re.search(r'<time[^>]*>(.*?)</time>', block, re.S)
        is_root = kind == "item"
        if is_root:
            current_root = comment_id
        comments.append({
            "id": comment_id,
            "kind": "root" if is_root else "reply",
            "parent_id": None if is_root else current_root,
            "author": text_of(author_match.group(1)) if author_match else None,
            "body": text_of(body_match.group(1)) if body_match else "",
            "time": text_of(time_match.group(1)) if time_match else None,
        })
    return {
        "url": url, "http_status": http_status,
        "title": text_of(h1_match.group(1) if h1_match else (title_match.group(1) if title_match else "")),
        "comments": comments, "comments_returned": len(comments),
        "roots_returned": sum(row["kind"] == "root" for row in comments),
        "replies_returned": sum(row["kind"] == "reply" for row in comments),
        "access": "ok" if title_match and nodes else "denied",
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    if args.article_id:
        url = f"https://www.smzdm.com/p/{args.article_id}/"
    else:
        match = ARTICLE.match((args.url or "").strip())
        if not match:
            raise ValueError("public_smzdm_article_url_required")
        url = f"https://www.smzdm.com/p/{match.group(1)}/"
    out = Path(args.output_dir).resolve()
    marker = out / "smzdm-article-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    response = fetch(url, args.proxy, args.timeout)
    raw_path = out / "article.html"
    raw_path.write_bytes(response["raw"])
    article = normalize(url, response["text"], response["http_status"])
    article["raw_file"] = raw_path.name
    article["raw_sha256"] = hashlib.sha256(response["raw"]).hexdigest()
    article["error"] = response["error"]
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "articles": [article],
        "status": "ok" if article["access"] == "ok" else "failed",
        "comments_returned": article["comments_returned"],
        "complete": False, "authentication": "none", "cookies_read": False,
        "credential_values_persisted": False, "automatic_retries": 0,
        "limitations": [
            "Comments are the SSR sample on the first public page, not the full discussion or nested tree.",
            "Reply parent IDs are inferred from the rendered order because the page does not expose a parent field.",
            "No user login, cookie, token, browser profile or challenge bypass is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "comments_returned")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url")
    parser.add_argument("--article-id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 10 <= args.timeout <= 120:
        parser.error("timeout_10_120_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
