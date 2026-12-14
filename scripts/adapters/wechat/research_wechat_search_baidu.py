"""Anonymous 微信公众号 search fallback through the public Baidu site: index.

When Sogou WeChat returns an anti-bot page, this adapter reads ordinary public
search HTML with site:mp.weixin.qq.com, resolves the search redirect to the
canonical mp.weixin.qq.com article URL, and optionally reads the public article
body. No login, cookie, browser profile or token is used. Raw HTML is saved
with SHA-256; results are bounded and always complete=false.
"""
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
from urllib.parse import quote_plus, urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")
BAIDU = "https://www.baidu.com/s?wd={}&rn=10&pn={}"
WECHAT_HOST = "mp.weixin.qq.com"
BLOCK_MARKERS = ("百度安全验证", "antispider", "安全验证")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def is_wechat(url):
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return False
    return host == WECHAT_HOST or host.endswith("." + WECHAT_HOST)


def summary_of(node):
    box = node.select_one(".cos-row [class*=summary-bottom], .c-abstract, .c-span-last")
    if box:
        return re.sub(r"\s+", " ", box.get_text(" ", strip=True)).strip()
    text = re.sub(r"\s+", " ", node.get_text(" ", strip=True))
    return text[:400]


def parse_page(raw):
    soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "html.parser")
    rows = []
    for node in soup.select(".result, .c-container"):
        anchor = node.select_one("h3 a")
        if not anchor:
            continue
        href = anchor.get("href") or ""
        if not href:
            continue
        rows.append({
            "title": re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)),
            "search_url": href,
            "snippet": summary_of(node),
        })
    return rows


def article_body(raw):
    soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "html.parser")
    node = soup.select_one("#js_content")
    if not node:
        return ""
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def run(args):
    if not args.query.strip():
        raise ValueError("query_required")
    if not (1 <= args.pages <= 10):
        raise ValueError("pages_out_of_range")
    out = Path(args.output_dir).resolve()
    marker = out / "wechat-search-baidu-result.json"
    if marker.exists():
        raise FileExistsError("result_exists")
    out.mkdir(parents=True, exist_ok=True)
    receipts_dir = out / "receipts"
    receipts_dir.mkdir(exist_ok=True)
    session = requests.Session()
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    results = []
    receipts = []
    blocked_pages = []
    for page in range(1, args.pages + 1):
        url = BAIDU.format(quote_plus("site:" + WECHAT_HOST + " " + args.query.strip()), (page - 1) * 10)
        response = session.get(url, headers=headers, timeout=args.timeout)
        response.encoding = "utf-8"
        raw = response.content
        name = "search-page-%02d.html" % page
        (receipts_dir / name).write_bytes(raw)
        receipts.append({"kind": "search", "page": page, "file": "receipts/" + name,
                         "status": response.status_code, "bytes": len(raw), "sha256": digest(raw),
                         "url": "https://www.baidu.com/s?wd=<redacted>&pn=" + str((page - 1) * 10)})
        if response.status_code != 200:
            continue
        decoded = raw.decode("utf-8", errors="replace")
        if any(marker in decoded for marker in BLOCK_MARKERS):
            receipts[-1]["kind"] = "blocked"
            receipts[-1]["status"] = "verification_page"
            blocked_pages.append(page)
            break
        for index, row in enumerate(parse_page(raw), 1):
            item = {"page": page, "index": index, "title": row["title"],
                    "snippet": row["snippet"], "search_url": row["search_url"],
                    "canonical_url": None, "body_chars": 0, "resolved": False}
            if args.resolve and row["search_url"].startswith(("http://", "https://")):
                try:
                    target = session.get(row["search_url"], headers=headers, timeout=args.timeout,
                                         allow_redirects=True)
                    final = target.url
                    if is_wechat(final):
                        art_name = "article-%02d-%02d.html" % (page, index)
                        target.encoding = "utf-8"
                        art_raw = target.content
                        (receipts_dir / art_name).write_bytes(art_raw)
                        receipts.append({"kind": "article", "page": page, "index": index,
                                         "file": "receipts/" + art_name, "status": target.status_code,
                                         "bytes": len(art_raw), "sha256": digest(art_raw),
                                         "url": final})
                        item["canonical_url"] = final
                        item["body_chars"] = len(article_body(art_raw))
                        item["resolved"] = True
                except requests.RequestException as exc:
                    item["resolve_error"] = type(exc).__name__
            results.append(item)

    seen = set()
    unique = []
    for row in results:
        key = row.get("canonical_url") or row.get("search_url")
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)

    payload = {
        "schema": 1,
        "platform": "wechat",
        "route": "public Baidu site:mp.weixin.qq.com index",
        "query": args.query.strip(),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "pages_requested": args.pages,
        "status": "ok" if unique else "blocked",
        "blocked_pages": blocked_pages,
        "results_returned": len(unique),
        "resolved_articles": sum(1 for row in unique if row.get("resolved")),
        "articles_with_body": sum(1 for row in unique if row.get("body_chars", 0) > 0),
        "complete": False,
        "cookies_read": False,
        "captcha_solved": False,
        "login_required": False,
        "receipts": receipts,
        "results": unique,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("status", "results_returned", "resolved_articles", "articles_with_body", "complete")}, ensure_ascii=False))
    return 0 if unique else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", required=True, help="公众号搜索关键词")
    parser.add_argument("--pages", type=int, default=3, help="1..10 个结果页")
    parser.add_argument("--resolve", type=int, default=5, help="解析前 N 条重定向并读正文，0 关闭")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    try:
        return run(args)
    except Exception as exc:
        print(json.dumps({"status": "error", "error_type": type(exc).__name__, "error": str(exc)[:400]}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
