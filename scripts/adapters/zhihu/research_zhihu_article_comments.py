"""Read public Zhihu article comments anonymously from the first-party comment API.

For articles, the comment_v5 root_comment endpoint requires the offset parameter
to be absent or empty on the anonymous first page. A numeric offset=0 returns
HTTP 200 with an empty data array even when counts.total_counts is positive;
both score and ts sorts expose different first-page sets. Child replies come
from the singular comment_v5/comment/<id>/child_comment route. Raw response
bytes are hashed but never written because error and redirect payloads can
carry site-issued session values. No Cookie, token, browser profile, CAPTCHA
bypass or identity/IP rotation is used.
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
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-zhihu-article-comments-v1"
DEFAULT_URL = "https://zhuanlan.zhihu.com/p/2068355085243871946"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_proxy(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value if "://" in value else "http://" + value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or not parsed.port:
        raise ValueError("proxy_must_be_credential_free_host_colon_port")
    if parsed.username or parsed.password:
        raise ValueError("proxy_must_not_contain_credentials")
    return f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"


def article_id(value: str) -> str:
    match = re.search(r"(?:/p/|article_)(\d+)", value)
    candidate = match.group(1) if match else value.strip()
    if not candidate.isdigit():
        raise ValueError("article_id_or_url_required")
    return candidate


def fetch(url: str, referer: str, timeout: int, proxy: str | None) -> dict:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)
    request = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": referer,
        "x-requested-with": "XMLHttpRequest",
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read()
            status = response.status
    except HTTPError as exc:
        raw = exc.read() or b""
        status = exc.code
    except (URLError, TimeoutError, OSError):
        raw = b""
        status = None
    row = {
        "url": url,
        "retrieved_at": utc_now(),
        "http_status": status,
        "raw_bytes": len(raw),
        "raw_sha256": sha256(raw),
        "error": None if status == 200 else f"HTTP {status}" if status else "transport_error",
    }
    try:
        row["payload"] = json.loads(raw.decode("utf-8")) if status == 200 else None
    except (ValueError, UnicodeDecodeError):
        row["payload"] = None
        row["error"] = "invalid_json"
    return row


def project(node: dict, parent_id: str | None) -> dict:
    author = node.get("author") or {}
    reply_to = node.get("reply_comment_id") or node.get("reply_root_comment_id")
    if reply_to in (None, 0, "0", ""):
        reply_to = None
    return {
        "id": str(node.get("id")),
        "parent_id": str(reply_to) if reply_to else parent_id,
        "text": node.get("content", ""),
        "author_name": author.get("name"),
        "created_time": node.get("created_time"),
        "like_count": node.get("like_count", node.get("vote_count")),
        "child_comment_count": node.get("child_comment_count"),
    }


def collect(aid: str, output_dir: Path, timeout: int, proxy: str | None, max_pages: int) -> dict:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output_dir_must_be_absent_or_empty")
    output_dir.mkdir(parents=True, exist_ok=True)
    referer = f"https://zhuanlan.zhihu.com/p/{aid}"
    requests_log: list[dict] = []
    comments: list[dict] = []
    seen: set[str] = set()
    roots: list[str] = []
    root_hint = 0
    child_hint = 0
    complete = True
    paging_observations: list[dict] = []

    def read(url: str) -> dict | None:
        row = fetch(url, referer, timeout, proxy)
        requests_log.append({k: v for k, v in row.items() if k != "payload"})
        payload = row["payload"]
        if not isinstance(payload, dict):
            return None
        return payload

    for order in ("score", "ts"):
        base = (f"https://www.zhihu.com/api/v4/comment_v5/articles/{aid}/root_comment"
                f"?limit=20&order_by={order}")
        payload = read(base)
        if payload is None:
            complete = False
            continue
        root_hint = max(root_hint, (payload.get("counts") or {}).get("total_counts", 0) or 0)
        first = payload.get("data") or []
        for node in first:
            cid = str(node.get("id"))
            if cid not in seen:
                seen.add(cid)
                roots.append(cid)
                comments.append(project(node, None))
        # Numeric offsets are probed once: the anonymous interface returns an
        # empty page there, which is recorded as a window boundary.
        offset_page = read(base + "&offset=10")
        if offset_page is None:
            complete = False
        else:
            offset_data = offset_page.get("data") or []
            paging_observations.append({
                "scope": "root", "order_by": order, "offset": 10,
                "hint": (offset_page.get("counts") or {}).get("total_counts", 0),
                "read": len(offset_data), "is_end": (offset_page.get("paging") or {}).get("is_end"),
            })
            if offset_data:
                for node in offset_data:
                    cid = str(node.get("id"))
                    if cid not in seen:
                        seen.add(cid)
                        roots.append(cid)
                        comments.append(project(node, None))
            else:
                complete = False

    for root_id in roots:
        base = (f"https://www.zhihu.com/api/v4/comment_v5/comment/{quote(root_id)}"
                "/child_comment?order_by=ts&limit=20")
        payload = read(base)
        if payload is None:
            complete = False
            continue
        child_hint += (payload.get("counts") or {}).get("total_counts", 0) or 0
        for node in payload.get("data") or []:
            comments.append(project(node, root_id))
        if (payload.get("paging") or {}).get("is_end") is False:
            more = read(base + "&offset=20")
            if more is None:
                complete = False
            else:
                data = more.get("data") or []
                paging_observations.append({
                    "scope": "child", "root": root_id, "offset": 20,
                    "hint": (more.get("counts") or {}).get("total_counts", 0),
                    "read": len(data), "is_end": (more.get("paging") or {}).get("is_end"),
                })
                for node in data:
                    comments.append(project(node, root_id))
                if data:
                    complete = False

    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "article_url": referer,
        "proxy": proxy,
        "available": bool(comments),
        "complete": False,
        "anonymous_window_complete": complete,
        "root_hint": root_hint,
        "roots_read": len(roots),
        "child_hints": child_hint,
        "children_read": len(comments) - len(roots),
        "requests": len(requests_log),
        "paging_observations": paging_observations,
        "limitations": [
            "The anonymous first page needs offset omitted or empty; numeric offsets expose no further root comments in the tested articles.",
            "score and ts sorts expose distinct first-page root sets; merged output is still a sample, never the full tree.",
            "Projection drops site-issued session, URL-token and redirect fields; raw bytes are hashed but not written.",
            "Hidden, deleted and review-pending comments are outside the public anonymous window.",
            "No login, Cookie, token, browser profile, CAPTCHA bypass or identity/IP rotation is used.",
        ],
    }
    (output_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "comments.json").write_text(
        json.dumps({"schema": SCHEMA, "comments": comments}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    (output_dir / "requests.json").write_text(
        json.dumps({"schema": SCHEMA, "rows": requests_log}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--proxy", help="optional credential-free http(s) host:port")
    parser.add_argument("--max-pages", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        proxy = parse_proxy(args.proxy)
        aid = article_id(args.url)
        if args.max_pages < 1:
            raise ValueError("max_pages_must_be_positive")
        result = collect(aid, Path(args.output_dir), args.timeout, proxy, args.max_pages)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT", "detail": str(exc)}}))
        return 2
    print(json.dumps({
        "ok": True, "schema": SCHEMA, "available": result["available"],
        "complete": result["complete"], "anonymous_window_complete": result["anonymous_window_complete"],
        "root_hint": result["root_hint"], "roots_read": result["roots_read"],
        "child_hints": result["child_hints"], "children_read": result["children_read"],
        "requests": result["requests"], "output_dir": args.output_dir,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
