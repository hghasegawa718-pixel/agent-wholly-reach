"""Read publicly published WeChat 留言回复汇总 digests without login.

Some official accounts publish selected reader messages and the account's
replies as ordinary public articles. Those replies never appear in the
anonymous comment endpoint, but they are public article text. This adapter
reuses the public Sogou index bridge, reads the canonical mp.weixin.qq.com
article bodies and parses numbered 问/答 blocks into structured rows.

No user cookie, token, browser profile, CAPTCHA solve, identity rotation or
paid call. Results are bounded and complete=false.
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
import json
import requests
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_wechat_index_body as wx  # noqa: E402

SCHEMA = "research-wechat-message-digest-v1"
ITEM = re.compile(r"(?m)^\s*(\d{1,3})\s*[、.．]\s*")
QA = re.compile(r"问\s*[:：]\s*(.*?)\s*答\s*[:：]\s*(.*?)(?:\n\s*[—-]{2,}\s*[^\n]*|$)", re.S)


def parse_digest(body: str, limit: int = 500) -> list[dict[str, Any]]:
    """Parse numbered 问/答 blocks from an article body."""
    starts = list(ITEM.finditer(body))
    rows: list[dict[str, Any]] = []
    for idx, match in enumerate(starts):
        end = starts[idx + 1].start() if idx + 1 < len(starts) else len(body)
        block = body[match.end():end].strip()
        qa = QA.search(block)
        if not qa:
            continue
        question = re.sub(r"\s+", " ", qa.group(1)).strip()
        answer = re.sub(r"\s+", " ", qa.group(2)).strip()
        if not question or not answer:
            continue
        rows.append({"item": int(match.group(1)), "question": question[:1200],
                     "answer": answer[:1200]})
        if len(rows) >= limit:
            break
    return rows


QUOTED = re.compile(r"^\s*[\u201c\u201d\"]([^\u201c\u201d\"]{2,500})[\u201c\u201d\"]\s*$")


def parse_quoted_messages(body: str, limit: int = 200) -> list[str]:
    """Collect whole-line quoted reader messages from 留言精选 style articles."""
    found: list[str] = []
    seen: set[str] = set()
    for line in body.splitlines():
        match = QUOTED.match(line)
        if not match:
            continue
        text = re.sub(r"\s+", " ", match.group(1)).strip()
        if len(text) < 3 or text in seen:
            continue
        if text in {"阅读原文", "打开小程序", "点击查看", "分享", "点赞", "在看", "返回"}:
            continue
        seen.add(text)
        found.append(text)
        if len(found) >= limit:
            break
    return found


def from_index(args: argparse.Namespace, out: Path, marker: Path) -> int:
    """Parse digests from existing public WeChat index-body receipts."""
    sources: list[Path]
    if getattr(args, "from_dir", None):
        root = Path(args.from_dir).resolve()
        sources = sorted(root.rglob("wechat-index-body-result.json"))
    else:
        sources = [Path(args.from_index).resolve()]
    articles: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    quotes: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    sogou_total = 0
    first_query = None
    for source in sources:
      idx = json.loads(source.read_text(encoding="utf-8"))
      sogou_total += idx.get("sogou_results", 0)
      if first_query is None:
          first_query = idx.get("query")
      for row in idx.get("results", []):
        body_file = row.get("body_file")
        if not body_file:
            continue
        body_path = source.parent / body_file
        if not body_path.exists():
            continue
        body = body_path.read_text(encoding="utf-8")
        canonical = row.get("canonical_url") or ""
        if canonical and canonical in seen_urls:
            continue
        if canonical:
            seen_urls.add(canonical)
        digest = parse_digest(body)
        quoted = parse_quoted_messages(body)
        if not digest and not quoted:
            continue
        idx_no = len(articles) + 1
        articles.append({"index": idx_no, "title": row.get("baidu_title"),
                         "url": row.get("canonical_url"), "body_chars": len(body),
                         "article_sha256": row.get("article_sha256"),
                         "digest_rows": len(digest), "quoted_rows": len(quoted)})
        for entry in digest:
            entry.update({"article": idx_no, "source_title": row.get("baidu_title"),
                          "source_url": row.get("canonical_url")})
            rows.append(entry)
        for text in quoted:
            quotes.append({"article": idx_no, "text": text,
                           "source_title": row.get("baidu_title"),
                           "source_url": row.get("canonical_url")})
    result = {"schema": SCHEMA, "retrieved_at": wx.utc_now(), "query": first_query,
              "status": "ok" if articles else "failed",
              "source_route": "existing public WeChat index-body receipt; no new network request",
              "sogou_results": sogou_total, "articles_read": len(articles),
              "digest_rows": len(rows), "quoted_rows": len(quotes),
              "articles": articles, "digests": rows, "quoted_messages": quotes,
              "complete": False, "authentication": "none", "cookies_read": False,
              "captcha_solved": False, "login_required": False,
              "identity_rotated": False, "paid_calls": 0, "automatic_retries": 0,
              "limitations": [
                  "Only accounts that publicly compile reader messages into article text are covered.",
                  "Author-published selections are not the original anonymous comment API and never prove a full comment tree.",
                  "Whole-line quoted messages are author-selected snippets, not a comment tree.",
                  "This run reuses prior bounded receipts; coverage is incomplete."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "articles_read": result["articles_read"],
                      "digest_rows": result["digest_rows"],
                      "quoted_rows": result["quoted_rows"], "complete": False},
                     ensure_ascii=True))
    return 0 if (result["digest_rows"] or result["quoted_rows"]) else 2


def run(args: argparse.Namespace) -> int:
    if getattr(args, "from_index", None) or getattr(args, "from_dir", None):
        out = Path(args.output_dir).resolve()
        marker = out / "wechat-message-digest-result.json"
        if marker.exists():
            raise FileExistsError("result_exists")
        out.mkdir(parents=True, exist_ok=True)
        return from_index(args, out, marker)
    if not 1 <= args.resolve <= 50:
        raise ValueError("resolve_1_50_required")
    out = Path(args.output_dir).resolve()
    marker = out / "wechat-message-digest-result.json"
    if marker.exists():
        raise FileExistsError("result_exists")
    out.mkdir(parents=True, exist_ok=True)
    (out / "receipts").mkdir(exist_ok=True)

    session = requests.Session()
    if args.proxy:
        session.proxies.update({"http": args.proxy, "https": args.proxy})
    metadata: list[dict[str, Any]] = []
    for page in range(1, args.pages + 1):
        url = (wx.SOGOU + "?type=2&query=" + quote_plus(args.query) +
               "&page=" + str(page))
        got = wx.request(session, url, args.timeout)
        (out / "receipts" / f"sogou-page-{page}.html").write_text(
            wx.redact(wx.decode(got["raw"])), encoding="utf-8")
        batch = wx.parse_sogou(got["raw"]) if got["raw"] else []
        metadata.extend(batch)
        if not batch:
            break
    title_index = {}
    for row in metadata:
        key = wx.normalize_title(row["title"])
        if key and key not in title_index:
            title_index[key] = row

    articles: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for page in range(1, args.baidu_pages + 1):
        if len(articles) >= args.resolve:
            break
        url = wx.BAIDU.format(quote_plus("site:mp.weixin.qq.com " + args.query),
                              (page - 1) * 10)
        got = wx.request(session, url, args.timeout)
        (out / "receipts" / f"baidu-page-{page}.html").write_text(
            wx.redact(wx.decode(got["raw"])), encoding="utf-8")
        decoded = wx.decode(got["raw"])
        if any(m in decoded for m in wx.BLOCK_MARKERS):
            break
        candidates = wx.parse_baidu(got["raw"])
        if not candidates:
            break
        for candidate in candidates:
            if len(articles) >= args.resolve:
                break
            title = wx.scrub(candidate["title"])
            landed = wx.request(session, candidate["href"], args.timeout,
                                allow_redirects=True)
            if landed["error"] or not landed["final_url"] or not wx.is_wechat(landed["final_url"]):
                continue
            article = wx.request(session, landed["final_url"], args.timeout,
                                 allow_redirects=True)
            body = wx.parse_article(article["raw"]) if article["raw"] else ""
            if not body:
                continue
            digest = parse_digest(body)
            idx = len(articles) + 1
            (out / f"article-{idx:02d}.txt").write_text(body, encoding="utf-8")
            articles.append({"index": idx, "title": title,
                             "url": landed["final_url"], "body_chars": len(body),
                             "article_sha256": wx.sha256(article["raw"]),
                             "digest_rows": len(digest)})
            for row in digest:
                row.update({"article": idx, "source_title": title,
                            "source_url": landed["final_url"]})
                rows.append(row)

    result = {"schema": SCHEMA, "retrieved_at": wx.utc_now(),
              "query": args.query, "status": "ok" if articles else "failed",
              "source_route": "public Sogou WeChat index + Baidu canonical mp.weixin.qq.com article bodies",
              "sogou_results": len(metadata), "articles_read": len(articles),
              "digest_rows": len(rows), "articles": articles, "digests": rows,
              "complete": False, "authentication": "none",
              "cookies_read": False, "captcha_solved": False,
              "login_required": False, "identity_rotated": False,
              "paid_calls": 0, "automatic_retries": 0,
              "limitations": [
                  "Only accounts that publicly compile reader messages into article text are covered.",
                  "These are author-published selections, not the original anonymous comment API; do not treat as a full comment tree.",
                  "Bounded result pages and article count; coverage is incomplete."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "articles_read": result["articles_read"],
                      "digest_rows": result["digest_rows"],
                      "complete": False}, ensure_ascii=True))
    return 0 if result["digest_rows"] else 2


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query", default="公众号 文章 留言 回复汇总")
    p.add_argument("--from-index", help="existing research_wechat_index_body result JSON; skips new network requests")
    p.add_argument("--from-dir", help="directory of prior index-body receipts (searched recursively); skips new network requests")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy")
    p.add_argument("--pages", type=int, default=2)
    p.add_argument("--baidu-pages", type=int, default=3)
    p.add_argument("--resolve", type=int, default=20)
    p.add_argument("--timeout", type=int, default=30)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())

