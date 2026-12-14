#!/usr/bin/env python3
"""Official Sitemap, RSS/Atom & Bounded Primary Link-Hop Engine (deep-research-loop 3.0.0).

Subcommands:
- sitemap: reads robots.txt Sitemap directives + /sitemap.xml, handles sitemap index recursion
  and gzip (.xml.gz), filters URLs by regex, outputs matching official URLs + lastmod dates.
- rss: parses RSS 2.0 and Atom feeds into structured items (title, link, published, summary).
- link-hop: fetches seed page, extracts & classifies outbound links (pdf_attachment,
  dataset_or_code, doi_or_paper, gov_or_edu, same_domain, external), and optionally fetches
  up to --fetch-top highest-priority primary links with polite delay + SHA-256 receipts.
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
from collections import Counter, deque
from datetime import datetime, timezone
import gzip
import hashlib
from html.parser import HTMLParser
import http.client
import json
from pathlib import Path
import re
import ssl
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener
import xml.etree.ElementTree as ET
import zlib


DEFAULT_USER_AGENT = "deep-research-loop/3.0.0 (+https://github.com/deep-research-loop; read-only research)"


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalize_ws(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_.")
    return cleaned[:100] or "response"


def build_http_opener(proxy: str | None = None):
    handlers: list[Any] = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    handlers.append(HTTPSHandler(context=ctx))
    return build_opener(*handlers)


def _decode_compressed(raw_bytes: bytes, encoding: str) -> bytes:
    enc = (encoding or "").lower()
    if "gzip" in enc:
        try:
            return gzip.decompress(raw_bytes)
        except OSError:
            return raw_bytes
    if "deflate" in enc:
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                return zlib.decompress(raw_bytes, wbits)
            except zlib.error:
                continue
    return raw_bytes


def _walled_body(status: int, body: bytes) -> dict[str, Any] | None:
    """Return a failure record when a 2xx body is really a challenge page.

    Uses the shim's judgement so deep_crawl and the fetch ladder cannot disagree, but
    accepts only a *signature* wall here: for XML feeds a blank-shell check is useless
    (a three-URL sitemap is legitimately short), so only the wall fingerprints count.
    The size gate keeps a long real document that merely mentions such a word.
    """
    from research_fetch_shim import inspect_body

    reason, walls, visible = inspect_body(status, body)
    if not walls or reason in (None, "thin_body") or visible >= 600:
        return None
    return {"ok": False, "url": None, "final_url": None, "status": int(status),
            "content_type": "", "raw_path": "", "error": f"wall:{reason}",
            "walled": walls, "visible_chars": visible, "data": b""}


def _archive_rescue(url: str, *, output_dir: Path, raw_name: str, proxy: str | None,
                    timeout: int, headers: dict[str, str],
                    failure: dict[str, Any], force: bool = False) -> dict[str, Any]:
    """Last resort for a walled official document: re-fetch it through the shared chain.

    Sitemap and feed bodies are XML the parsers below must still be able to read, so
    this rung only accepts byte-preserving transports (Reader returns markdown, which
    would be rejected by ``ET.fromstring`` anyway). A 404/410 is a genuinely absent
    document, not a wall, and is never retried against an archive. ``.gz`` bodies are
    never rescued: every rung decodes as UTF-8 text, which would corrupt the gzip.
    """
    from research_fetch_shim import WALL_STATUSES, fallback_brief, get_text

    status = int(failure.get("status") or 0)
    failure["fallback"] = None
    if url.split("?", 1)[0].lower().endswith(".gz"):
        failure["fallback_skipped"] = "gzip_body_not_text_transportable"
        return failure
    if status and status not in WALL_STATUSES and not force:
        failure["fallback_skipped"] = f"http_{status}_is_not_a_wall"
        return failure
    got = get_text(url, timeout=timeout, want="html", headers=headers, proxy=proxy,
                   allow_jina=False, allow_wayback=True)
    brief = fallback_brief(got)
    failure["fallback"] = brief
    if not got.get("ok"):
        return failure
    body = got.get("raw") or (got.get("text") or "").encode("utf-8")
    if not body:
        failure["fallback_rejected"] = "empty_fallback_body"
        return failure
    raw_path = output_dir / "raw" / _safe_filename(raw_name)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_bytes(body)
    return {
        "ok": True,
        "url": url,
        "final_url": got.get("final_url") or url,
        "status": 200,
        "content_type": "application/octet-stream; transport=fallback",
        "bytes": len(body),
        "sha256": _sha256_bytes(body),
        "raw_path": str(raw_path),
        "fetched_at": _utc_now(),
        "error": None,
        "data": body,
        "transport": got.get("via"),
        "fallback": brief,
        "fallback_of_status": failure.get("status"),
    }


def fetch_url(
    url: str,
    *,
    output_dir: Path,
    raw_name: str,
    proxy: str | None = None,
    timeout: int = 30,
    headers: dict[str, str] | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    req_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
    }
    if headers:
        req_headers.update(headers)
    opener = build_http_opener(proxy)
    last_result: dict[str, Any] | None = None
    for attempt in range(max(0, int(retries)) + 1):
        fetched_at = _utc_now()
        req = Request(url, headers=req_headers)
        try:
            with opener.open(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode() or 200
                final_url = resp.geturl() if hasattr(resp, "geturl") else url
                content_type = resp.headers.get("Content-Type", "") if getattr(resp, "headers", None) else ""
                enc = resp.headers.get("Content-Encoding", "") if getattr(resp, "headers", None) else ""
                raw_bytes = resp.read()
                if not url.lower().endswith(".gz"):
                    raw_bytes = _decode_compressed(raw_bytes, enc)
            raw_path = raw_dir / _safe_filename(raw_name)
            raw_path.write_bytes(raw_bytes)
            walled = _walled_body(status, raw_bytes)
            if walled is not None:
                # A 200 that is a security-check shell is not a document. Say so, and
                # give the archive one chance, instead of letting the parser fail silently.
                walled.update(url=url, final_url=final_url,
                              raw_path=str(raw_path), bytes=len(raw_bytes),
                              sha256=_sha256_bytes(raw_bytes), data=raw_bytes,
                              fetched_at=fetched_at)
                return _archive_rescue(url, output_dir=output_dir, raw_name=raw_name,
                                       proxy=proxy, timeout=timeout, headers=req_headers,
                                       failure=walled, force=True)
            return {
                "ok": True,
                "url": url,
                "final_url": final_url,
                "status": int(status),
                "content_type": content_type,
                "bytes": len(raw_bytes),
                "sha256": _sha256_bytes(raw_bytes),
                "raw_path": str(raw_path),
                "fetched_at": fetched_at,
                "error": None,
                "data": raw_bytes,
            }
        except HTTPError as exc:
            body = b""
            try:
                enc = exc.headers.get("Content-Encoding", "") if getattr(exc, "headers", None) else ""
                body = _decode_compressed(exc.read(), enc)
            except Exception:
                pass
            raw_path = raw_dir / _safe_filename(raw_name)
            if body:
                raw_path.write_bytes(body)
            last_result = {
                "ok": False,
                "url": url,
                "final_url": url,
                "status": int(exc.code),
                "content_type": "",
                "bytes": len(body),
                "sha256": _sha256_bytes(body) if body else "",
                "raw_path": str(raw_path) if body else "",
                "fetched_at": fetched_at,
                "error": f"HTTP {exc.code}: {exc.reason}",
                "data": body,
            }
            if int(exc.code) in (502, 503, 504) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return _archive_rescue(url, output_dir=output_dir, raw_name=raw_name,
                                   proxy=proxy, timeout=timeout, headers=req_headers,
                                   failure=last_result)
        except (URLError, ssl.SSLError, TimeoutError, ConnectionError, http.client.HTTPException, OSError) as exc:
            last_result = {
                "ok": False,
                "url": url,
                "final_url": url,
                "status": 0,
                "content_type": "",
                "bytes": 0,
                "sha256": "",
                "raw_path": "",
                "fetched_at": fetched_at,
                "error": str(exc),
                "data": b"",
            }
            if attempt < retries:
                time.sleep(1.2 * (attempt + 1))
                continue
            return _archive_rescue(url, output_dir=output_dir, raw_name=raw_name,
                                   proxy=proxy, timeout=timeout, headers=req_headers,
                                   failure=last_result)
    return last_result or {"ok": False, "url": url, "status": 0, "error": "fetch failed", "data": b""}


def _receipt_entry(res: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in res.items() if k != "data"}


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    return tag.lower()


def _strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    return _normalize_ws(re.sub(r"<[^>]+>", " ", raw))


# ---------------------------------------------------------------------------
# 1. Sitemap Discovery & Recursive Parser
# ---------------------------------------------------------------------------
def _normalize_site(site: str) -> str:
    site = site.strip()
    if not site.startswith(("http://", "https://")):
        site = "https://" + site
    parsed = urlparse(site)
    return f"{parsed.scheme}://{parsed.netloc}"


def run_sitemap(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    origin = _normalize_site(args.site)
    pattern_re = re.compile(args.pattern, re.IGNORECASE) if args.pattern else None

    receipts: list[dict[str, Any]] = []
    queue: deque[str] = deque()
    seen_sitemaps: set[str] = set()

    # Step 1: Check robots.txt
    robots_url = f"{origin}/robots.txt"
    robots_res = fetch_url(
        robots_url,
        output_dir=output_dir,
        raw_name="robots.txt",
        proxy=args.proxy,
        timeout=args.timeout,
    )
    receipts.append(_receipt_entry(robots_res))
    if robots_res["ok"]:
        robots_text = robots_res["data"].decode("utf-8", errors="replace")
        for line in robots_text.splitlines():
            m = re.match(r"^\s*Sitemap:\s*(\S+)", line, re.IGNORECASE)
            if m:
                sm_url = m.group(1).strip()
                if sm_url not in seen_sitemaps:
                    queue.append(sm_url)

    # If caller supplied a subpath (e.g. https://docs.astral.sh/uv/), also check subpath/sitemap.xml.
    raw_site = args.site.strip()
    if not raw_site.startswith(("http://", "https://")):
        raw_site = "https://" + raw_site
    parsed_site = urlparse(raw_site)
    subpath = (parsed_site.path or "").strip("/")
    if subpath:
        sub_sm = f"{origin}/{subpath}/sitemap.xml"
        if sub_sm not in queue:
            queue.append(sub_sm)

    default_sm = f"{origin}/sitemap.xml"
    if default_sm not in queue:
        queue.append(default_sm)
    index_sm = f"{origin}/sitemap_index.xml"
    if index_sm not in queue:
        queue.append(index_sm)

    matched_urls: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    sitemaps_fetched = 0
    sitemaps_valid = 0
    total_urls_scanned = 0

    while queue and sitemaps_fetched < args.max_sitemaps and len(matched_urls) < args.max_urls:
        sm_url = queue.popleft()
        if sm_url in seen_sitemaps:
            continue
        seen_sitemaps.add(sm_url)

        if sitemaps_fetched > 0 and args.delay > 0:
            time.sleep(args.delay)
        sitemaps_fetched += 1
        ext = ".xml.gz" if sm_url.lower().endswith(".gz") else ".xml"
        sm_res = fetch_url(
            sm_url,
            output_dir=output_dir,
            raw_name=f"sitemap_{sitemaps_fetched:03d}{ext}",
            proxy=args.proxy,
            timeout=args.timeout,
        )
        receipts.append(_receipt_entry(sm_res))
        if not sm_res["ok"]:
            continue

        raw_data = sm_res["data"]
        if raw_data[:2] == b"\x1f\x8b" or sm_url.lower().endswith(".gz"):
            try:
                raw_data = gzip.decompress(raw_data)
            except OSError:
                continue

        try:
            root = ET.fromstring(raw_data)
        except ET.ParseError:
            continue

        root_tag = _local_tag(root.tag)
        if root_tag in ("sitemapindex", "urlset"):
            sitemaps_valid += 1
        if root_tag == "sitemapindex":
            for child in root:
                if _local_tag(child.tag) != "sitemap":
                    continue
                loc = ""
                for sub in child:
                    if _local_tag(sub.tag) == "loc" and sub.text:
                        loc = sub.text.strip()
                        break
                if loc and loc not in seen_sitemaps:
                    queue.append(loc)
        elif root_tag == "urlset":
            for child in root:
                if _local_tag(child.tag) != "url":
                    continue
                loc = ""
                lastmod = ""
                changefreq = ""
                priority = ""
                for sub in child:
                    t = _local_tag(sub.tag)
                    val = (sub.text or "").strip()
                    if t == "loc":
                        loc = val
                    elif t == "lastmod":
                        lastmod = val
                    elif t == "changefreq":
                        changefreq = val
                    elif t == "priority":
                        priority = val
                if not loc or loc in seen_urls:
                    continue
                seen_urls.add(loc)
                total_urls_scanned += 1
                if pattern_re is None or pattern_re.search(loc):
                    matched_urls.append(
                        {
                            "url": loc,
                            "lastmod": lastmod,
                            "changefreq": changefreq,
                            "priority": priority,
                            "source_sitemap": sm_url,
                        }
                    )
                    if len(matched_urls) >= args.max_urls:
                        break

    _write_json(output_dir / "receipts.json", receipts)
    ok = any(r.get("ok") for r in receipts)
    result_obj = {
        "command": "sitemap",
        "ok": ok,
        "site": origin,
        "pattern": args.pattern,
        "sitemaps_fetched": sitemaps_fetched,
        "total_urls_scanned": total_urls_scanned,
        "matched_count": len(matched_urls),
        "urls": matched_urls,
        "receipts": receipts,
    }
    md_lines = [
        f"# Official Sitemap Discovery (`{origin}`)",
        "",
        f"- Pattern: `{args.pattern or '*'}` | Sitemaps Fetched: **{sitemaps_fetched}** | "
        f"Scanned: **{total_urls_scanned}** | Matched: **{len(matched_urls)}**",
        "",
    ]
    for idx, u in enumerate(matched_urls[:100], 1):
        lm = f" (lastmod: `{u['lastmod']}`)" if u["lastmod"] else ""
        md_lines.append(f"{idx}. {u['url']}{lm}")

    _write_json(output_dir / "sitemap-urls.json", result_obj)
    _write_text(output_dir / "sitemap-summary.md", "\n".join(md_lines) + "\n")
    return {
        "command": "sitemap",
        "ok": ok,
        "site": origin,
        "sitemaps_fetched": sitemaps_fetched,
        "sitemaps_valid": sitemaps_valid,
        "sitemap_found": sitemaps_valid > 0,
        "total_urls_scanned": total_urls_scanned,
        "matched_count": len(matched_urls),
        "output_json": str(output_dir / "sitemap-urls.json"),
        "output_md": str(output_dir / "sitemap-summary.md"),
        "receipt_count": len(receipts),
    }


# ---------------------------------------------------------------------------
# 2. RSS 2.0 / Atom Feed Parser
# ---------------------------------------------------------------------------
def _parse_feed_xml(xml_bytes: bytes) -> tuple[str, str, list[dict[str, str]]]:
    root = ET.fromstring(xml_bytes)
    root_tag = _local_tag(root.tag)
    items: list[dict[str, str]] = []
    feed_title = ""

    if root_tag == "rss" or root_tag == "rdf":
        feed_type = "rss"
        channel = next((c for c in root if _local_tag(c.tag) == "channel"), root)
        for child in channel:
            t = _local_tag(child.tag)
            if t == "title" and child.text:
                feed_title = _normalize_ws(child.text)
            elif t == "item":
                rec = {"title": "", "link": "", "published": "", "summary": "", "author": "", "id": ""}
                for sub in child:
                    st = _local_tag(sub.tag)
                    val = (sub.text or "").strip()
                    if st == "title":
                        rec["title"] = _normalize_ws(val)
                    elif st == "link":
                        rec["link"] = val
                    elif st in ("pubdate", "date") and not rec["published"]:
                        rec["published"] = val
                    elif st in ("description", "encoded") and not rec["summary"]:
                        rec["summary"] = _strip_html(val)[:500]
                    elif st in ("author", "creator") and not rec["author"]:
                        rec["author"] = _normalize_ws(val)
                    elif st == "guid":
                        rec["id"] = val
                items.append(rec)
        return feed_type, feed_title, items

    if root_tag == "feed":
        feed_type = "atom"
        for child in root:
            t = _local_tag(child.tag)
            if t == "title" and child.text:
                feed_title = _normalize_ws(child.text)
            elif t == "entry":
                rec = {"title": "", "link": "", "published": "", "summary": "", "author": "", "id": ""}
                fallback_link = ""
                for sub in child:
                    st = _local_tag(sub.tag)
                    val = (sub.text or "").strip()
                    if st == "title":
                        rec["title"] = _normalize_ws(val)
                    elif st == "link":
                        href = sub.attrib.get("href", "").strip() or val
                        rel = sub.attrib.get("rel", "alternate").lower()
                        if href:
                            if rel == "alternate" and not rec["link"]:
                                rec["link"] = href
                            elif not fallback_link:
                                fallback_link = href
                    elif st == "published":
                        rec["published"] = val
                    elif st == "updated" and not rec["published"]:
                        rec["published"] = val
                    elif st in ("summary", "content") and not rec["summary"]:
                        rec["summary"] = _strip_html(val)[:500]
                    elif st == "author":
                        name_el = next((a for a in sub if _local_tag(a.tag) == "name"), None)
                        if name_el is not None and name_el.text:
                            rec["author"] = _normalize_ws(name_el.text)
                    elif st == "id":
                        rec["id"] = val
                if not rec["link"]:
                    rec["link"] = fallback_link
                items.append(rec)
        return feed_type, feed_title, items

    return "unknown", "", []


def run_rss(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    query_re = re.compile(args.query, re.IGNORECASE) if args.query else None

    res = fetch_url(
        args.url,
        output_dir=output_dir,
        raw_name="feed.xml",
        proxy=args.proxy,
        timeout=args.timeout,
        headers={"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"},
    )
    receipts = [_receipt_entry(res)]
    _write_json(output_dir / "receipts.json", receipts)

    if not res["ok"]:
        summary = {
            "command": "rss",
            "ok": False,
            "url": args.url,
            "error": res["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "rss-items.json", summary)
        return summary

    try:
        feed_type, feed_title, all_items = _parse_feed_xml(res["data"])
    except ET.ParseError as exc:
        summary = {
            "command": "rss",
            "ok": False,
            "url": args.url,
            "error": f"Feed XML parse error: {exc}",
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "rss-items.json", summary)
        return summary

    filtered = []
    for item in all_items:
        haystack = f"{item['title']} {item['summary']} {item['link']}"
        if query_re is None or query_re.search(haystack):
            filtered.append(item)
            if len(filtered) >= args.limit:
                break

    result_obj = {
        "command": "rss",
        "ok": True,
        "url": args.url,
        "feed_type": feed_type,
        "feed_title": feed_title,
        "query": args.query,
        "total_items": len(all_items),
        "returned_count": len(filtered),
        "items": filtered,
        "receipts": receipts,
    }
    md_lines = [
        f"# Feed Summary: {feed_title or args.url}",
        "",
        f"- Type: `{feed_type}` | Total Items: **{len(all_items)}** | Returned: **{len(filtered)}**",
        "",
    ]
    for idx, it in enumerate(filtered, 1):
        md_lines.append(f"{idx}. [{it['title'] or it['link']}]({it['link']}) ({it['published']})")
        if it["summary"]:
            md_lines.append(f"   - {it['summary'][:220]}")

    _write_json(output_dir / "rss-items.json", result_obj)
    _write_text(output_dir / "rss-summary.md", "\n".join(md_lines) + "\n")
    return {
        "command": "rss",
        "ok": True,
        "url": args.url,
        "feed_type": feed_type,
        "feed_title": feed_title,
        "total_items": len(all_items),
        "returned_count": len(filtered),
        "output_json": str(output_dir / "rss-items.json"),
        "output_md": str(output_dir / "rss-summary.md"),
        "sha256": res["sha256"],
    }


# ---------------------------------------------------------------------------
# 3. Bounded Primary Link-Hop Engine
# ---------------------------------------------------------------------------
class _LinkExtractor(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.links: list[dict[str, str]] = []
        self._in_a = False
        self._cur_href = ""
        self._cur_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._in_a = True
                self._cur_href = href
                self._cur_text = []

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._cur_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            resolved = urljoin(self.base_url, self._cur_href)
            resolved, _ = urldefrag(resolved)
            if resolved.startswith(("http://", "https://")):
                self.links.append(
                    {
                        "url": resolved,
                        "anchor_text": _normalize_ws("".join(self._cur_text))[:200],
                    }
                )
            self._in_a = False
            self._cur_href = ""
            self._cur_text = []


DATASET_CODE_DOMAINS = (
    "github.com",
    "gitlab.com",
    "huggingface.co",
    "zenodo.org",
    "kaggle.com",
    "figshare.com",
    "osf.io",
)
PAPER_DOMAINS = (
    "doi.org",
    "dx.doi.org",
    "arxiv.org",
    "pubmed.ncbi.nlm.nih.gov",
    "ncbi.nlm.nih.gov",
    "nature.com",
    "science.org",
    "sciencedirect.com",
    "springer.com",
    "ieee.org",
    "acm.org",
    "ssrn.com",
    "biorxiv.org",
    "medrxiv.org",
)
GOV_EDU_SUFFIXES = (".gov", ".gov.cn", ".gov.uk", ".edu", ".edu.cn", ".ac.uk", ".mil", ".int")
PRIORITY_BY_CLASS = {
    "pdf_attachment": 100,
    "doi_or_paper": 90,
    "dataset_or_code": 85,
    "gov_or_edu": 80,
    "same_domain": 50,
    "external": 20,
}


def classify_link(url: str, seed_netloc: str) -> tuple[str, int]:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    low = url.lower()

    if path.endswith(".pdf") or ".pdf?" in low:
        return "pdf_attachment", PRIORITY_BY_CLASS["pdf_attachment"]
    if any(host == d or host.endswith("." + d) for d in PAPER_DOMAINS) or re.search(r"/10\.\d{4,9}/", url):
        return "doi_or_paper", PRIORITY_BY_CLASS["doi_or_paper"]
    if path.endswith((".csv", ".tsv", ".xls", ".xlsx", ".json", ".parquet", ".zip")) or any(
        host == d or host.endswith("." + d) for d in DATASET_CODE_DOMAINS
    ):
        return "dataset_or_code", PRIORITY_BY_CLASS["dataset_or_code"]
    if any(host.endswith(suf) for suf in GOV_EDU_SUFFIXES):
        return "gov_or_edu", PRIORITY_BY_CLASS["gov_or_edu"]
    if host == seed_netloc.lower():
        return "same_domain", PRIORITY_BY_CLASS["same_domain"]
    return "external", PRIORITY_BY_CLASS["external"]


def run_link_hop(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []

    seed_res = fetch_url(
        args.url,
        output_dir=output_dir,
        raw_name="seed_page.html",
        proxy=args.proxy,
        timeout=args.timeout,
    )
    receipts.append(_receipt_entry(seed_res))

    if not seed_res["ok"]:
        _write_json(output_dir / "receipts.json", receipts)
        summary = {
            "command": "link-hop",
            "ok": False,
            "url": args.url,
            "error": seed_res["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "link-hop.json", summary)
        return summary

    seed_final = seed_res["final_url"] or args.url
    seed_netloc = urlparse(seed_final).netloc.lower()
    parser = _LinkExtractor(seed_final)
    parser.feed(seed_res["data"].decode("utf-8", errors="replace"))

    dedup: dict[str, dict[str, Any]] = {}
    class_counts: Counter[str] = Counter()
    for item in parser.links:
        u = item["url"]
        if u == seed_final or u in dedup:
            continue
        link_class, priority = classify_link(u, seed_netloc)
        is_same_domain = urlparse(u).netloc.lower() == seed_netloc
        class_counts[link_class] += 1
        dedup[u] = {
            "url": u,
            "anchor_text": item["anchor_text"],
            "link_class": link_class,
            "priority": priority,
            "same_domain": is_same_domain,
        }

    all_links = sorted(dedup.values(), key=lambda x: (-x["priority"], x["url"]))

    if args.filter == "pdf":
        filtered = [x for x in all_links if x["link_class"] == "pdf_attachment"]
    elif args.filter == "primary":
        filtered = [
            x
            for x in all_links
            if x["link_class"] in ("pdf_attachment", "doi_or_paper", "dataset_or_code", "gov_or_edu")
        ]
    elif args.filter == "same-domain":
        filtered = [x for x in all_links if x["same_domain"]]
    else:
        filtered = all_links

    fetched_hops: list[dict[str, Any]] = []
    fetch_limit = max(0, args.fetch_top)
    for idx, target in enumerate(filtered[:fetch_limit], 1):
        if args.delay > 0:
            time.sleep(args.delay)
        ext = Path(urlparse(target["url"]).path).suffix or ".bin"
        if len(ext) > 10:
            ext = ".bin"
        hop_res = fetch_url(
            target["url"],
            output_dir=output_dir,
            raw_name=f"hop_{idx:03d}{ext}",
            proxy=args.proxy,
            timeout=args.timeout,
        )
        receipt = _receipt_entry(hop_res)
        receipts.append(receipt)
        fetched_hops.append(
            {
                "rank": idx,
                "url": target["url"],
                "link_class": target["link_class"],
                "priority": target["priority"],
                "ok": hop_res["ok"],
                "status": hop_res["status"],
                "bytes": hop_res["bytes"],
                "sha256": hop_res["sha256"],
                "raw_path": hop_res["raw_path"],
                "error": hop_res["error"],
            }
        )

    _write_json(output_dir / "receipts.json", receipts)
    result_obj = {
        "command": "link-hop",
        "ok": True,
        "seed_url": seed_final,
        "filter": args.filter,
        "total_links": len(all_links),
        "filtered_count": len(filtered),
        "class_counts": dict(class_counts),
        "links": filtered,
        "fetched_hops": fetched_hops,
        "receipts": receipts,
    }
    md_lines = [
        f"# Bounded Primary Link-Hop Summary (`{seed_final}`)",
        "",
        f"- Filter: `{args.filter}` | Total Outbound: **{len(all_links)}** | "
        f"Filtered: **{len(filtered)}** | Hops Fetched: **{len(fetched_hops)}**",
        f"- Classes: `{dict(class_counts)}`",
        "",
        "## Fetched Primary Hops",
    ]
    for h in fetched_hops:
        md_lines.append(
            f"- #{h['rank']} `{h['link_class']}` [{h['url']}]({h['url']}) — "
            f"ok={h['ok']}, status={h['status']}, bytes={h['bytes']}, sha256=`{h['sha256'][:12]}`"
        )
    md_lines.append("")
    md_lines.append("## Top Filtered Links")
    for idx, lk in enumerate(filtered[:30], 1):
        md_lines.append(f"{idx}. `{lk['link_class']}` (p={lk['priority']}) [{lk['anchor_text'] or lk['url']}]({lk['url']})")

    _write_json(output_dir / "link-hop.json", result_obj)
    _write_text(output_dir / "link-hop-summary.md", "\n".join(md_lines) + "\n")
    return {
        "command": "link-hop",
        "ok": True,
        "seed_url": seed_final,
        "filter": args.filter,
        "total_links": len(all_links),
        "filtered_count": len(filtered),
        "fetched_count": len(fetched_hops),
        "class_counts": dict(class_counts),
        "output_json": str(output_dir / "link-hop.json"),
        "output_md": str(output_dir / "link-hop-summary.md"),
        "receipt_count": len(receipts),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Official sitemap discovery, RSS/Atom feed reader, and bounded primary link-hop engine."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_sm = sub.add_parser("sitemap", help="Discover and parse official sitemaps (including index & .xml.gz).")
    p_sm.add_argument("--site", required=True)
    p_sm.add_argument("--output-dir", required=True)
    p_sm.add_argument("--pattern", default=None)
    p_sm.add_argument("--max-urls", type=int, default=200)
    p_sm.add_argument("--max-sitemaps", type=int, default=10)
    p_sm.add_argument("--proxy", default=None)
    p_sm.add_argument("--timeout", type=int, default=30)
    p_sm.add_argument("--delay", type=float, default=0.5)
    p_sm.set_defaults(func=run_sitemap)

    p_rss = sub.add_parser("rss", help="Parse RSS 2.0 or Atom feed.")
    p_rss.add_argument("--url", required=True)
    p_rss.add_argument("--output-dir", required=True)
    p_rss.add_argument("--query", default=None)
    p_rss.add_argument("--limit", type=int, default=50)
    p_rss.add_argument("--proxy", default=None)
    p_rss.add_argument("--timeout", type=int, default=30)
    p_rss.set_defaults(func=run_rss)

    p_hop = sub.add_parser("link-hop", help="Extract, classify, and optionally fetch primary outbound links.")
    p_hop.add_argument("--url", required=True)
    p_hop.add_argument("--output-dir", required=True)
    p_hop.add_argument("--filter", choices=["all", "pdf", "primary", "same-domain"], default="primary")
    p_hop.add_argument("--fetch-top", type=int, default=5)
    p_hop.add_argument("--proxy", default=None)
    p_hop.add_argument("--timeout", type=int, default=30)
    p_hop.add_argument("--delay", type=float, default=1.0)
    p_hop.set_defaults(func=run_link_hop)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    summary = args.func(args)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
