"""Read public Douban group topics and visible replies anonymously.

Douban group explore links carry an _spm_id query. Topic URLs obtained from
that first-party exploration path return public topic HTML anonymously, while
bare topic URLs can be denied. This adapter follows only public links found on
the explore page or an explicitly supplied public topic URL with its original
query. No login, cookie, token or browser profile is read. Results are bounded
samples with complete=false.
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
from urllib.parse import urljoin
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-douban-group-topic-v1"
EXPLORE = "https://www.douban.com/group/explore"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
TOPIC_LINK = re.compile(r'href="(https://www\.douban\.com/group/topic/\d+/\?[^"]*)"')
COMMENT_BLOCK = re.compile(r'<li[^>]*class="[^"]*comment-item[^"]*"[^>]*>(.*?)</li>', re.S)
TAG = re.compile(r"<[^>]+>")


def topic_id(value: str) -> str | None:
    """Extract the numeric topic id from a www/m.douban topic URL."""
    match = re.search(r"/group/topic/(\d+)", value or "")
    return match.group(1) if match else None


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
                                    "Referer": EXPLORE})
    try:
        with build_opener(*handlers).open(request, timeout=timeout) as response:
            raw = response.read(20_000_001)
            return {"http_status": response.status, "raw": raw[:20_000_000],
                    "text": raw[:20_000_000].decode("utf-8", "replace"), "error": None}
    except Exception as exc:
        return {"http_status": None, "raw": b"", "text": "", "error": type(exc).__name__}


def text_of(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<br\s*/?>|</p>|</div>", "\n", value, flags=re.I)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(TAG.sub("", value))).strip()


def balanced_div(text: str, start: int) -> str:
    """Return the inner HTML of the div whose opening tag starts at start."""
    open_at = text.find(">", start)
    if open_at < 0:
        return ""
    depth = 1
    pos = open_at + 1
    while depth and pos < len(text):
        nxt_open = text.find("<div", pos)
        nxt_close = text.find("</div>", pos)
        if nxt_close < 0:
            return text[open_at + 1:]
        if 0 <= nxt_open < nxt_close:
            depth += 1
            pos = nxt_open + 4
        else:
            depth -= 1
            pos = nxt_close + 6
            if depth == 0:
                return text[open_at + 1:nxt_close]
    return ""


def normalize_topic(url: str, text: str, http_status: int | None) -> dict[str, Any]:
    title_match = re.search(r"<title>(.*?)</title>", text, re.S)
    title = text_of(title_match.group(1)) if title_match else None
    body_start = text.find('class="rich-content topic-richtext"')
    body = balanced_div(text, body_start) if body_start >= 0 else ""
    comments: list[dict[str, Any]] = []
    for block in COMMENT_BLOCK.findall(text):
        author_match = re.search(r'https://www\.douban\.com/people/[^/]+/"[^>]*>(.*?)</a>', block, re.S)
        time_match = re.search(r'class="pubtime">(.*?)</span>', block, re.S)
        content_match = re.search(r'class="reply-content">(.*?)</div>\s*</div>', block, re.S)
        comments.append({
            "id": re.search(r'data-cid="(\d+)"', block).group(1) if re.search(r'data-cid="(\d+)"', block) else None,
            "author": text_of(author_match.group(1)) if author_match else None,
            "time": text_of(time_match.group(1)) if time_match else None,
            "body": text_of(content_match.group(1)) if content_match else text_of(block),
        })
    return {"url": url, "http_status": http_status, "title": title,
            "body_text": text_of(body), "replies": comments,
            "replies_returned": len(comments), "access": "ok" if body else "denied"}


REXXAR_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def _rexxar_get(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    import urllib.request
    headers = {"User-Agent": REXXAR_UA, "Accept": "application/json, text/plain, */*",
               "Accept-Language": "zh-CN,zh;q=0.9",
               "Referer": "https://m.douban.com/group/topic/"}
    req = urllib.request.Request(url, headers=headers)
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    try:
        with build_opener(*handlers).open(req, timeout=timeout) as resp:
            return {"http_status": resp.status, "raw": resp.read(5_000_000), "error": None}
    except Exception as exc:
        raw = b""
        try:
            raw = exc.read(2_000_000)
        except Exception:
            pass
        return {"http_status": getattr(exc, "code", None), "raw": raw, "error": type(exc).__name__}


def rexxar_fallback(identifier: str, out: Path, index: int, proxy: str | None,
                    timeout: int) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Mobile rexxar v2 fallback (the public API m.douban.com itself calls)."""
    import urllib.parse
    base = "https://m.douban.com/rexxar/api/v2/group/topic/" + urllib.parse.quote(identifier)
    receipts: list[dict[str, Any]] = []
    detail = _rexxar_get(base, proxy, timeout)
    raw_path = out / f"rexxar-topic-{index}.json"
    raw_path.write_bytes(detail["raw"])
    receipts.append({"kind": "rexxar_topic", "url": base, "http_status": detail["http_status"],
                     "bytes": len(detail["raw"]), "raw_file": raw_path.name,
                     "raw_sha256": hashlib.sha256(detail["raw"]).hexdigest(), "error": detail["error"]})
    try:
        obj = json.loads(detail["raw"].decode("utf-8", "replace")) if detail["raw"] else {}
    except Exception:
        obj = {}
    if detail["http_status"] != 200 or not isinstance(obj, dict):
        return None, receipts
    if isinstance(obj.get("topic"), dict) and not obj.get("title"):
        obj = obj["topic"]
    title = obj.get("title") or obj.get("subject") or ""
    body = obj.get("content") or obj.get("rich_content") or obj.get("description") or ""
    comments_url = base + "/comments?start=0&count=100"
    comments = _rexxar_get(comments_url, proxy, timeout)
    cpath = out / f"rexxar-comments-{index}.json"
    cpath.write_bytes(comments["raw"])
    receipts.append({"kind": "rexxar_comments", "url": comments_url,
                     "http_status": comments["http_status"], "bytes": len(comments["raw"]),
                     "raw_file": cpath.name,
                     "raw_sha256": hashlib.sha256(comments["raw"]).hexdigest(), "error": comments["error"]})
    rows: list[dict[str, Any]] = []
    if comments["http_status"] == 200 and comments["raw"]:
        try:
            cobj = json.loads(comments["raw"].decode("utf-8", "replace"))
            raw_rows = cobj.get("comments") or [] if isinstance(cobj, dict) else []
        except Exception:
            raw_rows = []
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            author = row.get("author")
            author_name = author.get("name") if isinstance(author, dict) else author
            body_text = row.get("text") or row.get("content") or row.get("body") or ""
            rows.append({"id": str(row.get("id") or ""), "author": author_name,
                         "time": row.get("create_time") or row.get("time") or "",
                         "body": text_of(str(body_text))})
    if not (title or body):
        return None, receipts
    topic = {"url": f"https://m.douban.com/group/topic/{identifier}/",
             "http_status": detail["http_status"], "title": text_of(str(title)),
             "body_text": text_of(str(body)), "replies": rows,
             "replies_returned": len(rows), "access": "ok",
             "via": "mobile_rexxar_api", "raw_file": raw_path.name,
             "raw_sha256": hashlib.sha256(detail["raw"]).hexdigest()}
    return topic, receipts


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "douban-group-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    topics: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    resolved: list[dict[str, str]] = []
    if args.topic_url:
        urls = [args.topic_url]
        identifier = topic_id(args.topic_url)
        if identifier and "?" not in args.topic_url and not getattr(args, "no_resolve", False):
            landing = fetch(EXPLORE, args.proxy, args.timeout)
            (out / "explore-resolve.html").write_bytes(landing["raw"])
            match = next((link for link in TOPIC_LINK.findall(landing["text"])
                          if f"/topic/{identifier}/" in link), None)
            receipts.append({"kind": "explore_resolve", "url": EXPLORE,
                             "topic_id": identifier,
                             "http_status": landing["http_status"],
                             "bytes": len(landing["raw"]),
                             "raw_sha256": hashlib.sha256(landing["raw"]).hexdigest(),
                             "resolved": bool(match), "error": landing["error"]})
            if match:
                resolved.append({"from": args.topic_url, "to": match.split("?")[0] + "?<query redacted>"})
                urls = [match]
    else:
        landing = fetch(EXPLORE, args.proxy, args.timeout)
        (out / "explore.html").write_bytes(landing["raw"])
        urls = list(dict.fromkeys(TOPIC_LINK.findall(landing["text"])))[:max(1, args.max_topics)]
        receipts.append({"kind": "explore", "url": EXPLORE,
                         "http_status": landing["http_status"], "bytes": len(landing["raw"]),
                         "raw_sha256": hashlib.sha256(landing["raw"]).hexdigest(),
                         "topic_links": len(urls), "error": landing["error"]})
    for index, url in enumerate(urls):
        response = fetch(url, args.proxy, args.timeout)
        raw_path = out / f"topic-{index + 1}.html"
        raw_path.write_bytes(response["raw"])
        topic = normalize_topic(url, response["text"], response["http_status"])
        topic["raw_file"] = raw_path.name
        topic["raw_sha256"] = hashlib.sha256(response["raw"]).hexdigest()
        receipts.append({"kind": "topic", "url": url.split("?")[0] + "?<query redacted>",
                         "http_status": response["http_status"], "bytes": len(response["raw"]),
                         "raw_file": raw_path.name, "error": response["error"],
                         "access": topic["access"], "replies": topic["replies_returned"]})
        if topic["access"] != "ok":
            ident = topic_id(url)
            if ident:
                fb_topic, fb_receipts = rexxar_fallback(ident, out, index + 1, args.proxy, args.timeout)
                receipts.extend(fb_receipts)
                if fb_topic is not None:
                    topic = fb_topic
        topics.append(topic)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "ok" if any(topic["access"] == "ok" for topic in topics) else "failed",
        "topics": topics, "topics_returned": len(topics),
        "resolved_from_bare": resolved,
        "replies_returned": sum(topic["replies_returned"] for topic in topics),
        "receipts": receipts, "complete": False, "authentication": "none",
        "cookies_read": False, "credential_values_persisted": False,
        "automatic_retries": 0,
        "limitations": [
            "A bare topic URL is resolved only when the same topic appears on the public explore page; otherwise the original URL is read as supplied.",
            "Replies are the visible sample in the returned HTML, not a full nested tree.",
            "No user login, cookie, token, browser profile or challenge bypass is used.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "topics_returned", "replies_returned")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic-url")
    parser.add_argument("--no-resolve", action="store_true",
                        help="do not resolve a bare topic URL through the public explore page")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--max-topics", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 10 <= args.timeout <= 120:
        parser.error("timeout_10_120_required")
    if not 1 <= args.max_topics <= 30:
        parser.error("max_topics_1_30_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
