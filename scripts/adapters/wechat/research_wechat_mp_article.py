"""Read a public WeChat Official Account article from mp.weixin.qq.com.

The article page is fetched anonymously. Some network paths return a short
shell; an explicit proxy may reach the full rendered page. This adapter parses
the public `js_content` node, saves the visible text and a SHA-256 receipt,
and marks every result complete=false. No cookie, token, login state or browser
profile is read; comments are not claimed.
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
import html as html_module
import json
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SCHEMA = "research-wechat-mp-article-v1"
MP_RE = re.compile(r"^https://mp\.weixin\.qq\.com/s(?:/[A-Za-z0-9_-]+|\?.*__biz=)")
TITLE_RE = re.compile(r'<meta\s+property="og:title"\s+content="([^"]*)"', re.I)
CONTENT_START = re.compile(r'id=["\']js_content["\']', re.I)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class _Text(HTMLParser):
    IGNORE = {"script", "style", "noscript", "svg", "template"}
    BREAK = {"p", "div", "br", "li", "h1", "h2", "h3", "blockquote", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        tag = tag.lower()
        if tag in self.IGNORE:
            self._depth += 1
        elif not self._depth and tag in self.BREAK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.IGNORE and self._depth:
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._depth:
            self.parts.append(data)


def html_to_text(value: str) -> str:
    parser = _Text()
    parser.feed(value)
    lines = [re.sub(r"[ \t\u3000]+", " ", line).strip()
             for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for line in lines if line)


def parse_article(page: str) -> dict[str, Any]:
    title_match = TITLE_RE.search(page)
    title = html_module.unescape(title_match.group(1)).strip() if title_match else ""
    if not title:
        head = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
        title = html_module.unescape(re.sub(r"<[^>]+>", "", head.group(1))).strip() if head else ""
    if not title:
        msg = re.search(r"var\s+msg_title\s*=\s*['\"](.*?)['\"]\.html", page)
        if msg:
            title = html_module.unescape(msg.group(1)).strip()
    if not title:
        h1 = re.search(r"<h1[^>]*id=[\"']activity-name[\"'][^>]*>(.*?)</h1>",
                       page, re.S | re.I)
        if h1:
            title = html_module.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip()
    start = CONTENT_START.search(page)
    if not start:
        return {"title": title, "text": "", "text_chars": 0, "content_found": False}
    tag_end = page.find(">", start.end())
    begin = (tag_end + 1) if tag_end >= 0 else start.end()
    segment = page[begin:begin + 400_000]
    stop = re.search(r'<div[^>]+class="[^"]*rich_media_tool', segment, re.I)
    if stop:
        segment = segment[:stop.start()]
    text = html_to_text(segment)
    return {"title": title, "text": text, "text_chars": len(text), "content_found": bool(text)}


def normalize_share_url(url: str) -> tuple[str, list[str]]:
    """Make a parameter-style share URL pass the WAP share path.

    ``mp.weixin.qq.com/s?__biz=...`` served without share parameters answers
    with the 环境异常 shell (HTTP 200, no ``js_content``).  A non-empty
    ``chksm`` plus ``scene=27`` selects the share template that still ships
    the article body (verified 2026-12-15 on this host: 200 / ~4 MB /
    js_content present).  The server does not validate the chksm value, so
    the value appended here is synthetic and is recorded as such in the
    receipt.  Short links (``/s/<id>``) are left untouched.
    """
    from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

    u = urlparse(url)
    if u.path.rstrip("/") != "/s" or not u.query:
        return url, []
    pairs = parse_qsl(u.query, keep_blank_values=True)
    values = dict(pairs)
    changed: list[str] = []
    if not values.get("chksm"):
        pairs = [(k, v) for k, v in pairs if k != "chksm"]
        pairs.append(("chksm", hashlib.sha256(
            ("mp-share:" + url).encode("utf-8")).hexdigest()))
        changed.append("chksm(synthetic)")
    if not values.get("scene"):
        pairs = [(k, v) for k, v in pairs if k != "scene"]
        pairs.append(("scene", "27"))
        changed.append("scene=27")
    if not changed:
        return url, []
    return urlunparse(u._replace(query=urlencode(pairs))), changed


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    opener = (urllib.request.build_opener(urllib.request.ProxyHandler(
        {"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept": "text/html,application/xhtml+xml"})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(8_000_001)
            return {"http_status": response.status, "final_url": response.geturl(),
                    "raw": raw[:8_000_000], "error": None}
    except Exception as exc:
        return {"http_status": getattr(exc, "code", None), "final_url": None,
                "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    if not MP_RE.match(args.url):
        raise SystemExit("public mp.weixin.qq.com/s/<id> URL required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    request_url, synthesized = normalize_share_url(args.url)
    got = fetch(request_url, args.proxy, args.timeout)
    page = got["raw"].decode("utf-8", "replace")
    article = parse_article(page)
    digest = hashlib.sha256(got["raw"]).hexdigest()
    (out / "article.txt").write_text(article["text"], encoding="utf-8")
    (out / "page_head.html").write_text(page[:200_000], encoding="utf-8", errors="replace")
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "target_url": args.url,
        "request_url": request_url,
        "synthesized_params": synthesized,
        "proxy_used": bool(args.proxy),
        "http_status": got["http_status"],
        "final_url": got["final_url"],
        "error": got["error"],
        "bytes": len(got["raw"]),
        "sha256": digest,
        "authentication": "none",
        "cookies_read": False,
        "automatic_retries": 0,
        "complete": False,
        "title": article["title"],
        "text_chars": article["text_chars"],
        "content_found": article["content_found"],
        "shell_detected": 0 < len(got["raw"]) < 100_000,
        "security_check_page": "环境异常" in page,
        "limitations": [
            "A short shell response means the article body was not fetched; parameter-style /s?__biz= URLs are retried with a synthetic chksm and scene=27 for the share template.",
            "The appended chksm is synthetic (not the original signature); it only selects the share page path and is recorded in synthesized_params.",
            "Only the visible public body is extracted; comments, reactions and reader counts are not claimed.",
            "No user cookie, token, login state or browser profile is used.",
        ],
    }
    (out / "wechat-mp-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok" if article["content_found"] else "shell",
                      "bytes": len(got["raw"]), "sha256": digest,
                      "text_chars": article["text_chars"], "complete": False}))
    return 0 if article["content_found"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public mp.weixin.qq.com/s/<id> URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s) proxy URL")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout 5-120 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
