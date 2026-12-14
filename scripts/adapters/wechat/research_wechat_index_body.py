"""Resolve public 微信公众号 articles from public WeChat/Baidu search indexes.

Sogou WeChat supplies fresh public result metadata. Baidu's ordinary
site:mp.weixin.qq.com index supplies canonical article redirects that are read
as public article bodies. No Sogou /link token is followed. No user cookie,
token, saved browser profile, CAPTCHA solve, identity rotation or paid call is
used. Results remain bounded and complete=false.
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
from urllib.parse import parse_qsl, quote_plus, urlsplit

import requests
from bs4 import BeautifulSoup

SCHEMA = "research-wechat-index-body-v1"
SOGOU = "https://weixin.sogou.com/weixin"
BAIDU = "https://www.baidu.com/s?wd={}&rn=10&pn={}"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
BLOCK_MARKERS = ("百度安全验证", "antispider", "安全验证")
SOGOU_ITEM = re.compile(r'<li id="sogou_vr_\d+_box_\d+"[\s\S]*?</li>', re.I)
TITLE = re.compile(r"<h3>[\s\S]*?<a[^>]*>([\s\S]*?)</a>[\s\S]*?</h3>", re.I)
SUMMARY = re.compile(r'<p class="txt-info"[^>]*>([\s\S]*?)</p>', re.I)
ACCOUNT = re.compile(r'<span class="all-time-y2">([\s\S]*?)</span>', re.I)
STAMP = re.compile(r"timeConvert\('(\d+)'\)")
REDACT = [
    re.compile(r"(url=)[^&\"'\s]+", re.I),
    re.compile(r"(token=)[A-Za-z0-9_-]+", re.I),
    re.compile(r"(signature=)[^&\"'\s]+", re.I),
    re.compile(r"(poc_token=)[^&\"'\s]+", re.I),
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def scrub(value: str) -> str:
    text = re.sub(r"<!--.*?-->", "", value, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).replace("\xa0", " ").strip()


def normalize_title(value: str) -> str:
    return re.sub(r"[\s\W_]+", "", value, flags=re.UNICODE).casefold()


def redact(text: str) -> str:
    for pattern in REDACT:
        text = pattern.sub(r"\1<redacted>", text)
    return text


def headers() -> dict[str, str]:
    return {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"}


def decode(raw: bytes) -> str:
    return raw.decode("utf-8", "replace")


def is_wechat(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return host == "mp.weixin.qq.com" or host.endswith(".mp.weixin.qq.com")


def request(session: requests.Session, url: str, timeout: int,
            allow_redirects: bool = True) -> dict[str, Any]:
    try:
        response = session.get(url, headers=headers(), timeout=timeout,
                               allow_redirects=allow_redirects)
        return {"status": response.status_code, "raw": response.content,
                "final_url": response.url, "error": None}
    except requests.RequestException as exc:
        return {"status": None, "raw": b"", "final_url": None,
                "error": type(exc).__name__}

def parse_sogou(raw: bytes) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for block in SOGOU_ITEM.findall(decode(raw)):
        title_match = TITLE.search(block)
        if not title_match:
            continue
        summary_match = SUMMARY.search(block)
        account_match = ACCOUNT.search(block)
        stamp_match = STAMP.search(block)
        title = scrub(title_match.group(1))
        rows.append({
            "title": title,
            "summary": scrub(summary_match.group(1)) if summary_match else None,
            "account": scrub(account_match.group(1)) if account_match else None,
            "timestamp": int(stamp_match.group(1)) if stamp_match else None,
            "result_id": hashlib.sha256(title.encode("utf-8")).hexdigest()[:16],
        })
    return rows


def parse_baidu(raw: bytes) -> list[dict[str, str]]:
    soup = BeautifulSoup(decode(raw), "html.parser")
    rows: list[dict[str, str]] = []
    for node in soup.select(".result, .c-container"):
        anchor = node.select_one("h3 a")
        if not anchor:
            continue
        href = anchor.get("href") or ""
        if not href.startswith("http"):
            continue
        rows.append({"title": anchor.get_text(" ", strip=True), "href": href})
    return rows


def parse_article(raw: bytes) -> str:
    soup = BeautifulSoup(decode(raw), "html.parser")
    node = soup.select_one("#js_content")
    if not node:
        return ""
    return re.sub(r"\n{3,}", "\n\n", node.get_text("\n", strip=True)).strip()


SENSITIVE_MEDIA_KEYS = {
    "token", "xsec_token", "signature", "sign", "sig", "auth", "auth_key",
    "access_token", "refresh_token", "session", "cookie", "key", "credential",
    "secret", "password", "passwd", "nonce", "stamp", "salt",
}
DIRECT_MEDIA_RE = re.compile(r"\.(?:jpe?g|png|webp|gif|bmp|mp4|webm|m4v|mp3|m4a|wav|pdf|zip|doc|docx|xls|xlsx|ppt|pptx)(?:\?|$)", re.I)


def sanitize_media_url(value: str) -> str | None:
    """Keep a public media URL but drop token-like query parameters."""
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return None
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not any(term in k.lower() for term in SENSITIVE_MEDIA_KEYS)]
    return parts._replace(query="&".join(k + "=" + v for k, v in kept), fragment="").geturl()


def parse_article_media(raw: bytes, limit: int = 100) -> list[str]:
    """Collect public media URLs embedded in a WeChat article body.

    Images may contain comment screenshots or other evidence that the comment
    endpoint itself never exposes anonymously. URLs are deduplicated, bounded
    and stripped of token-like query values before they are written to a receipt.
    """
    soup = BeautifulSoup(decode(raw), "html.parser")
    node = soup.select_one("#js_content")
    if not node:
        return []
    found: list[str] = []
    seen: set[str] = set()

    def add(value: str | None) -> None:
        if not value or len(found) >= limit:
            return
        clean = sanitize_media_url(value)
        if not clean or clean in seen:
            return
        seen.add(clean)
        found.append(clean)

    for img in node.select("img"):
        add(img.get("data-src") or img.get("src"))
    for elem in node.select("[data-src], [data-url], [data-video-src], [data-cover]"):
        for attr in ("data-src", "data-url", "data-video-src", "data-cover"):
            add(elem.get(attr))
    for elem in node.select("video, audio, source, iframe, embed"):
        add(elem.get("src") or elem.get("data-src"))
    for anchor in node.select("a[href]"):
        href = anchor.get("href") or ""
        if DIRECT_MEDIA_RE.search(urlsplit(href).path):
            add(href)
    return found


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    if not 1 <= args.pages <= 10:
        raise ValueError("pages_1_10_required")
    if not 1 <= args.baidu_pages <= 10:
        raise ValueError("baidu_pages_1_10_required")
    if not 0 <= args.resolve <= 50:
        raise ValueError("resolve_0_50_required")
    out = Path(args.output_dir).resolve()
    marker = out / "wechat-index-body-result.json"
    if marker.exists():
        raise FileExistsError("result_exists")
    out.mkdir(parents=True, exist_ok=True)
    receipts = out / "receipts"
    receipts.mkdir(exist_ok=True)
    articles = out / "articles"
    articles.mkdir(exist_ok=True)

    session = requests.Session()
    if args.proxy:
        session.proxies.update({"http": args.proxy, "https": args.proxy})
    sogou_pages: list[dict[str, Any]] = []
    metadata: list[dict[str, Any]] = []
    seen: set[str] = set()
    for page_no in range(1, args.pages + 1):
        url = (SOGOU + "?type=2&query=" + quote_plus(args.query) +
               "&page=" + str(page_no))
        got = request(session, url, args.timeout)
        name = f"sogou-page-{page_no}.html"
        (receipts / name).write_text(redact(decode(got["raw"])), encoding="utf-8")
        batch = parse_sogou(got["raw"]) if got["raw"] else []
        fresh = 0
        for row in batch:
            if row["result_id"] in seen:
                continue
            seen.add(row["result_id"])
            metadata.append(row)
            fresh += 1
        sogou_pages.append({"page": page_no, "http_status": got["status"],
                            "bytes": len(got["raw"]), "sha256": sha256(got["raw"]),
                            "rows": len(batch), "new": fresh, "error": got["error"],
                            "file": "receipts/" + name})
        if not batch:
            break

    title_index: dict[str, dict[str, Any]] = {}
    for row in metadata:
        key = normalize_title(row["title"])
        if key and key not in title_index:
            title_index[key] = row

    baidu_pages: list[dict[str, Any]] = []
    resolved_rows: list[dict[str, Any]] = []
    for page_no in range(1, args.baidu_pages + 1):
        if len(resolved_rows) >= args.resolve:
            break
        url = BAIDU.format(quote_plus("site:mp.weixin.qq.com " + args.query),
                           (page_no - 1) * 10)
        got = request(session, url, args.timeout)
        name = f"baidu-page-{page_no}.html"
        (receipts / name).write_text(redact(decode(got["raw"])), encoding="utf-8")
        decoded = decode(got["raw"])
        blocked = any(marker in decoded for marker in BLOCK_MARKERS)
        page_info = {"page": page_no, "http_status": got["status"],
                     "bytes": len(got["raw"]), "sha256": sha256(got["raw"]),
                     "blocked": blocked, "error": got["error"],
                     "file": "receipts/" + name}
        candidates = [] if blocked else parse_baidu(got["raw"])
        page_info["candidates"] = len(candidates)
        baidu_pages.append(page_info)
        if blocked or not candidates:
            break
        for candidate_no, candidate in enumerate(candidates, 1):
            if len(resolved_rows) >= args.resolve:
                break
            title = scrub(candidate["title"])
            key = normalize_title(title)
            match = title_index.get(key)
            if not match:
                for sogou_key, sogou_row in title_index.items():
                    if len(key) >= 12 and (key in sogou_key or sogou_key in key):
                        match = sogou_row
                        break
            row: dict[str, Any] = {
                "index": len(resolved_rows) + 1, "baidu_title": title,
                "sogou_result_id": match["result_id"] if match else None,
                "sogou_account": match["account"] if match else None,
                "matched_sogou": bool(match), "resolved": False,
                "body_chars": 0, "canonical_url": None,
            }
            landed = request(session, candidate["href"], args.timeout,
                             allow_redirects=True)
            if not landed["error"] and landed["final_url"] and is_wechat(landed["final_url"]):
                article = request(session, landed["final_url"], args.timeout,
                                  allow_redirects=True)
                body = parse_article(article["raw"]) if article["raw"] else ""
                article_name = f"article-{row['index']:02d}.txt"
                (articles / article_name).write_text(body, encoding="utf-8")
                media_urls = parse_article_media(article["raw"])
                media_name = f"article-{row['index']:02d}.media.json"
                (articles / media_name).write_text(
                    json.dumps({"schema": "wechat-article-media-v1",
                                "urls": media_urls, "count": len(media_urls),
                                "complete": False}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
                row.update({"resolved": True, "candidate_no": candidate_no,
                            "canonical_url": landed["final_url"],
                            "article_status": article["status"],
                            "article_bytes": len(article["raw"]),
                            "article_sha256": sha256(article["raw"]),
                            "body_chars": len(body),
                            "body_file": "articles/" + article_name,
                            "body_head": body[:240],
                            "media_url_count": len(media_urls),
                            "media_file": "articles/" + media_name})
            resolved_rows.append(row)

    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "query": args.query,
        "source_route": "Sogou WeChat public index metadata + Baidu site:mp.weixin.qq.com canonical article redirects and bodies",
        "status": "ok" if metadata or resolved_rows else "failed",
        "sogou_pages": sogou_pages, "baidu_pages": baidu_pages,
        "sogou_results": len(metadata),
        "resolved_articles": sum(1 for row in resolved_rows if row["resolved"]),
        "articles_with_body": sum(1 for row in resolved_rows if row["body_chars"] > 0),
        "media_url_count": sum(row.get("media_url_count", 0) for row in resolved_rows),
        "results": resolved_rows, "complete": False,
        "authentication": "none", "cookies_read": False,
        "cookie_note": "Site-minted HTTP session cookies may be kept in memory by requests.Session; no user cookie, token or browser profile is read or persisted.",
        "captcha_solved": False, "login_required": False, "identity_rotated": False,
        "paid_calls": 0, "automatic_retries": 0,
        "limitations": [
            "This is a public search-index bridge, not the official WeChat search API.",
            "Sogou /link tokens and signed Baidu redirects are redacted and never persisted.",
            "Only bounded Baidu result pages are read; newly published or unindexed titles may be absent.",
            "Article bodies are samples; comments, reactions, counts and full result coverage are not claimed.",
            "Embedded image, audio, video and file URLs are extracted for the media reader; token-like query values are stripped and semantic review stays with the research agent.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "sogou_results", "resolved_articles", "articles_with_body", "complete")},
        ensure_ascii=True))
    return 0 if result["articles_with_body"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--baidu-pages", type=int, default=1)
    parser.add_argument("--resolve", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout_5_120_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

