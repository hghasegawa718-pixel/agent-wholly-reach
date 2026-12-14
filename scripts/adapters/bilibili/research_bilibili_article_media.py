"""Read a public B站 article (专栏) with its full text and original media.

A normal anonymous site visit first establishes the site-issued visitor
identifiers (buvid3/b_nut) in an in-memory cookie jar. The article view endpoint
then returns the article and its OPUS paragraph tree. Text nodes, picture
paragraphs, banner URLs and summary image URLs are retained verbatim, and every
original image is downloaded with SHA-256. Images are returned as model-ready
visual_review paths so the research model reads the pixels directly; OCR is
supplementary. This uses only site-issued anonymous visitor state, never a
user login, user Cookie/token value or browser profile. Results are bounded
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
import json
import re
import sys
import urllib.parse
import urllib.request
import http.cookiejar
import html
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_media_full_read as mfr  # noqa: E402

SCHEMA = "research-bilibili-article-media-v1"
HOME = "https://www.bilibili.com/"
VIEW = "https://api.bilibili.com/x/article/view?"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def article_id(value: str) -> str | None:
    m = re.search(r"(?:cv(\d+)|/read/(?:mobile\?id=|)(\d+)|[?&]id=(\d+))", value or "")
    if m:
        for group in m.groups():
            if group:
                return group
    return value.strip() if value.strip().isdigit() else None


def op(request: urllib.request.Request, jar_opener: urllib.request.OpenerDirector,
       timeout: int) -> bytes:
    with jar_opener.open(request, timeout=timeout) as response:
        return response.read()


def paragraph_text(paragraphs: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for para in paragraphs:
        if para.get("para_type") != 1:
            continue
        nodes = (((para.get("text") or {}).get("nodes")) or [])
        words = "".join(str((n.get("word") or {}).get("words") or "")
                        for n in nodes if n.get("node_type") == 1)
        if words:
            lines.append(words)
    return "\n".join(lines)


def collect_urls(data: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(url: Any, source: str) -> None:
        if not isinstance(url, str):
            return
        url = html.unescape(url.strip())
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("http://i0.hdslb.com") or url.startswith("http://i1.hdslb.com"):
            url = "https://" + url[len("http://"):]
        if not url.startswith(("http://", "https://")) or url in seen:
            return
        seen.add(url)
        out.append({"url": url, "source": source})

    for key in ("image_urls", "origin_image_urls"):
        for url in data.get(key) or []:
            add(url, key)
    banner = data.get("banner_url")
    if isinstance(banner, str):
        add(banner, "banner_url")
    opus = data.get("opus") or {}
    paragraphs = (opus.get("content") or {}).get("paragraphs") or []
    for index, para in enumerate(paragraphs):
        kind = para.get("para_type")
        if kind == 2:
            for pic in ((para.get("pic") or {}).get("pics") or []):
                add(pic.get("url"), f"paragraph[{index}].pic")
        if kind == 4:
            for node in ((para.get("line") or {}).get("nodes") or []):
                add((node.get("picture") or {}).get("url"), f"paragraph[{index}].line")
    for match in re.finditer(r'<(?:img|source)[^>]+(?:data-src|src)="([^"]+)"',
                             data.get("content") or "", re.I):
        add(match.group(1), "content.html")
    return out


def run(args: argparse.Namespace) -> int:
    ident = article_id(args.article_id or args.url or "")
    if not ident:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "invalid_article_id"}))
        return 2
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-article-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    jar = http.cookiejar.CookieJar()
    handlers: list[Any] = [urllib.request.HTTPCookieProcessor(jar)]
    if args.proxy:
        handlers.append(urllib.request.ProxyHandler({"http": args.proxy,
                                                     "https": args.proxy}))
    opener = urllib.request.build_opener(*handlers)
    home_req = urllib.request.Request(HOME, headers={"User-Agent": UA})
    raw_home = op(home_req, opener, args.timeout)
    (out / "homepage.bin").write_bytes(raw_home)
    visitor = [{"name": c.name, "domain": c.domain} for c in jar]
    view_url = VIEW + urllib.parse.urlencode({"id": ident})
    view_req = urllib.request.Request(view_url, headers={
        "User-Agent": UA, "Referer": HOME,
        "Accept": "application/json, text/plain, */*"})
    raw_view = op(view_req, opener, args.timeout)
    (out / "article-view.bin").write_bytes(raw_view)
    payload = json.loads(raw_view.decode("utf-8", "replace"))
    if payload.get("code") != 0:
        result = {"schema": SCHEMA, "status": "failed", "article_id": ident,
                  "code": payload.get("code"), "message": payload.get("message"),
                  "visitor_cookie_names": [c["name"] for c in visitor],
                  "detail_sha256": sha(raw_view), "complete": False,
                  "authentication": "anonymous_site_visitor"}
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "ok": False, "code": payload.get("code")}))
        return 3
    data = payload.get("data") or {}
    urls = collect_urls(data)
    rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    image_dir = out / "images"
    if urls:
        image_dir.mkdir(exist_ok=True)
    for index, row in enumerate(urls, 1):
        name = re.sub(r"[^0-9A-Za-z._-]", "_",
                      urllib.parse.urlsplit(row["url"]).path.rsplit("/", 1)[-1])[:80] or "image"
        target = image_dir / f"media-{index:02d}-{name}"
        try:
            req = urllib.request.Request(row["url"], headers=mfr.http_headers(row["url"]))
            raw = (urllib.request.build_opener(
                urllib.request.ProxyHandler({"http": args.proxy, "https": args.proxy})
            ) if args.proxy else opener).open(req, timeout=min(args.timeout, 60)).read(20_000_001)[:20_000_000]
            target.write_bytes(raw)
            rows.append({"file": target.name, "absolute_path": str(target.resolve()),
                         "bytes": len(raw), "sha256": sha(raw), "url": row["url"],
                         "source": row["source"]})
        except Exception as exc:
            errors.append({"url": row["url"], "source": row["source"],
                           "error": type(exc).__name__})
    opus = data.get("opus") or {}
    opus_paras = (opus.get("content") or {}).get("paragraphs") or []
    body = paragraph_text(opus_paras) or html.unescape(
        re.sub(r"<[^>]+>", "", data.get("content") or ""))
    summary = html.unescape(str(data.get("summary") or ""))
    text = (summary + "\n\n" + body).strip() if summary and summary not in body else body
    text_file = out / "article-text.txt"
    text_file.write_text(text, encoding="utf-8")
    visual = mfr.visual_review(out, [Path(r["absolute_path"]) for r in rows])
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "article_id": ident,
        "view_url": view_url, "title": data.get("title"),
        "author": ((data.get("author") or {}).get("name")),
        "summary": data.get("summary"), "words_hint": data.get("words"),
        "dyn_id_str": data.get("dyn_id_str"), "opus_id": opus.get("opus_id"),
        "body_text_sha256": sha(text.encode("utf-8")),
        "body_text_file": text_file.name, "body_text": text,
        "visitor_cookie_names": [c["name"] for c in visitor],
        "homepage_sha256": sha(raw_home), "detail_sha256": sha(raw_view),
        "images": rows, "errors": errors, "visual_review": visual,
        "semantic_review_required": True, "complete": False,
        "authentication": "anonymous_site_visitor",
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "limitations": [
            "Only site-issued anonymous visitor identifiers are held in memory; no user login state is used.",
            "The model must call view_image on every visual_review image; OCR is supplementary.",
            "Article content is a bounded public window and no complete-tree claim is made.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "ok": True, "article_id": ident,
                      "title": result["title"], "images": len(rows),
                      "visual_review_images": len(visual["images"]),
                      "errors": len(errors), "complete": False}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--article-id", default=None)
    parser.add_argument("--url", default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=60)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
