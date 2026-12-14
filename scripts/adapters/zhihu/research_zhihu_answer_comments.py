"""Read public Zhihu answer comments anonymously from the legacy first-party API.

The /api/v4/answers/<id>/comments route succeeds without a login when a normal
page Referer and XHR header are present; the newer comment_v5 root_comment
route returned 403 in the same run. Child replies come from the singular
/comment_v5/comment/<id>/child_comment route. Only projected comment fields
are written; raw response bytes (which can carry site-issued session values in
error redirects) are hashed but never persisted. No Cookie, token, profile,
CAPTCHA bypass or identity/IP rotation is used.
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

SCHEMA = "research-zhihu-answer-comments-v1"
DEFAULT_URL = "https://www.zhihu.com/answer/2050463219832164626"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"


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


def answer_id(value: str) -> str:
    match = re.search(r"(?:answer/|answer_)(\d+)", value)
    candidate = match.group(1) if match else value.strip()
    if not candidate.isdigit():
        raise ValueError("answer_id_or_url_required")
    return candidate


def fetch(url: str, referer: str, timeout: int, proxy: str | None) -> dict:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)
    request = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/html;q=0.9",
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
    except (URLError, TimeoutError, OSError) as exc:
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
    referer = f"https://www.zhihu.com/answer/{aid}"
    requests_log: list[dict] = []
    comments: list[dict] = []
    root_total = None
    child_total = 0
    all_paging_end = True

    url = (
        f"https://www.zhihu.com/api/v4/answers/{aid}/comments"
        "?offset=0&limit=20&order_by=score"
    )
    tardis_fallback_used = False
    for page in range(max_pages):
        row = fetch(url, referer, timeout, proxy)
        payload = row.get("payload")
        # The legacy param set can come back 403/empty; the Tardis client's param set
        # (order=normal&status=open) is the historically-working anonymous variant. Try it
        # once, on page 0 only, before conceding. Folded in from research_zhihu_comments.
        if page == 0 and (not isinstance(payload, dict) or not payload.get("data")):
            url = (f"https://www.zhihu.com/api/v4/answers/{aid}/comments"
                   "?order=normal&limit=20&offset=0&status=open")
            row = fetch(url, referer, timeout, proxy)
            payload = row.get("payload")
            tardis_fallback_used = True
        requests_log.append({k: v for k, v in row.items() if k != "payload"})
        if not isinstance(payload, dict):
            all_paging_end = False
            break
        root_total = payload.get("common_counts")
        for node in payload.get("data", []):
            comments.append(project(node, None))
        paging = payload.get("paging") or {}
        if paging.get("is_end", True):
            break
        url = paging.get("next") or ""
        if not url.startswith("https://www.zhihu.com/api/v4/"):
            all_paging_end = False
            break
    else:
        all_paging_end = False

    roots = [c["id"] for c in comments]
    for root_id in roots:
        url = (
            f"https://www.zhihu.com/api/v4/comment_v5/comment/{quote(root_id)}"
            "/child_comment?order_by=ts&limit=20&offset=0"
        )
        for _ in range(max_pages):
            row = fetch(url, referer, timeout, proxy)
            requests_log.append({k: v for k, v in row.items() if k != "payload"})
            payload = row["payload"]
            if not isinstance(payload, dict):
                all_paging_end = False
                break
            child_total += (payload.get("counts") or {}).get("total_counts", 0)
            for node in payload.get("data", []):
                comments.append(project(node, root_id))
            paging = payload.get("paging") or {}
            if paging.get("is_end", True):
                break
            url = paging.get("next") or ""
            if not url.startswith("https://www.zhihu.com/api/v4/"):
                all_paging_end = False
                break
        else:
            all_paging_end = False

    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "answer_url": referer,
        "proxy": proxy,
        "tardis_fallback_used": tardis_fallback_used,
        "available": bool(comments),
        "complete": False,
        "root_hint": root_total,
        "roots_read": len(roots),
        "child_hints": child_total,
        "children_read": len(comments) - len(roots),
        "all_paging_end": all_paging_end,
        "requests": len(requests_log),
        "limitations": [
            "Projection drops site-issued session, URL-token and redirect fields; raw bytes are hashed but not written.",
            "Only public visible Zhihu answer comments are read; hidden, deleted or review-pending states are not covered.",
            "complete=false even when hinted totals match, because platform visibility can change between requests.",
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
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        proxy = parse_proxy(args.proxy)
        aid = answer_id(args.url)
        if args.max_pages < 1:
            raise ValueError("max_pages_must_be_positive")
        result = collect(aid, Path(args.output_dir), args.timeout, proxy, args.max_pages)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT", "detail": str(exc)}}))
        return 2
    print(json.dumps({
        "ok": True, "schema": SCHEMA, "available": result["available"],
        "complete": result["complete"], "root_hint": result["root_hint"],
        "roots_read": result["roots_read"], "child_hints": result["child_hints"],
        "children_read": result["children_read"], "all_paging_end": result["all_paging_end"],
        "output_dir": args.output_dir,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
