#!/usr/bin/env python3
"""Multi-Lingual & Multi-Domain Global Breadth Connectors (deep-research-loop 3.0.0).

Free, keyless official APIs for global evidence acquisition:
- gdelt: GDELT v2 DOC API (100+ languages worldwide news & timeline volume)
- arxiv: arXiv Atom API (CS/math/physics/quant preprints)
- pubmed: NCBI E-utilities esearch + esummary (biomedical/clinical literature)
- hn: Hacker News Algolia API (engineering & practitioner discussions)
- wiki-multilang: MediaWiki langlinks + extracts + extlinks (cross-lingual primary source mining)

Stdlib-only (Python 3.10+), UTF-8 safe on Windows, saves raw bytes + SHA-256 receipts,
emits one JSON summary line on stdout.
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
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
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


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_.")
    return cleaned[:100] or "response"


def build_http_opener(proxy: str | None = None):
    """Build a urllib opener honoring an optional HTTP/HTTPS proxy and OpenSSL 3 EOF resilience."""
    handlers: list[Any] = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    handlers.append(HTTPSHandler(context=ctx))
    return build_opener(*handlers)


def _decode_compressed(raw_bytes: bytes, encoding: str) -> bytes:
    enc = (encoding or "").lower()
    if "gzip" in enc or raw_bytes[:2] == b"\x1f\x8b":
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
    """Fetch URL with gzip + transient TLS/network retry, persist raw bytes, return receipt."""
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
    curl_enabled = os.environ.get("DRL_CURL_CFFI", "").lower() in ("1", "true", "yes")
    impersonate = os.environ.get("DRL_IMPERSONATE", "chrome")
    for attempt in range(max(0, int(retries)) + 1):
        fetched_at = _utc_now()
        # Optional TLS-fingerprint tier (env-gated, curl_cffi MIT).  Same return
        # dict shape as the urllib path; falls through on any transport error.
        if curl_enabled and url.startswith(("http://", "https://")):
            try:
                from curl_cffi import requests as _creq  # type: ignore[import-not-found]
                kw: dict[str, Any] = {"impersonate": impersonate, "timeout": timeout,
                                      "headers": req_headers}
                if proxy:
                    kw["proxies"] = {"http": proxy, "https": proxy}
                resp = _creq.get(url, **kw)
                status = int(resp.status_code)
                raw_bytes = _decode_compressed(resp.content, resp.headers.get("content-encoding", ""))
                raw_path = raw_dir / _safe_filename(raw_name)
                raw_path.write_bytes(raw_bytes)
                return {
                    "ok": status < 400,
                    "url": url, "final_url": str(getattr(resp, "url", url) or url),
                    "status": status, "content_type": resp.headers.get("content-type", ""),
                    "bytes": len(raw_bytes), "sha256": _sha256_bytes(raw_bytes),
                    "raw_path": str(raw_path), "fetched_at": fetched_at,
                    "error": None if status < 400 else f"HTTP {status}",
                    "data": raw_bytes, "transport": "curl_cffi:" + impersonate,
                }
            except Exception:
                pass  # fall through to stdlib urllib
        req = Request(url, headers=req_headers)
        try:
            with opener.open(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None) or resp.getcode() or 200
                final_url = resp.geturl() if hasattr(resp, "geturl") else url
                content_type = resp.headers.get("Content-Type", "") if getattr(resp, "headers", None) else ""
                enc = resp.headers.get("Content-Encoding", "") if getattr(resp, "headers", None) else ""
                raw_bytes = _decode_compressed(resp.read(), enc)
            raw_path = raw_dir / _safe_filename(raw_name)
            raw_path.write_bytes(raw_bytes)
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
            retry_after = ""
            try:
                enc = exc.headers.get("Content-Encoding", "") if getattr(exc, "headers", None) else ""
                retry_after = exc.headers.get("Retry-After", "") if getattr(exc, "headers", None) else ""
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
                "retry_after": retry_after,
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
            return last_result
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
            return last_result
    return last_result or {"ok": False, "url": url, "status": 0, "error": "fetch failed", "data": b""}


def _receipt_entry(fetch_result: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in fetch_result.items() if k != "data"}


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _normalize_ws(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


# ---------------------------------------------------------------------------
# 1. GDELT v2 DOC API
# ---------------------------------------------------------------------------
def _normalize_gdelt_query(raw: str) -> str:
    """GDELT v2 rejects bare <3-char ASCII keywords (e.g. AI, US, EU, 5G, EV).

    Auto-quote plain multi-word phrases containing a short ASCII token unless the
    caller already supplied explicit GDELT syntax (quotes, parens, boolean ops,
    or field qualifiers like domain:/sourcelang:).
    """
    q = (raw or "").strip()
    if not q:
        return q
    if any(ch in q for ch in ('"', "(", ")", ":")):
        return q
    tokens = q.split()
    if len(tokens) < 2:
        return q
    if any(tok in ("OR", "AND", "NOT") for tok in tokens):
        return q
    has_short_ascii = any(tok.isascii() and len(re.sub(r"[^A-Za-z0-9]", "", tok)) < 3 for tok in tokens)
    return f'"{q}"' if has_short_ascii else q


def _gdelt_egress_pool() -> list[str]:
    """Return proxy URLs tagged for GDELT from the AWR proxy pool.

    Lets a clean egress registered once (via `egress_manager refresh` or
    `awr proxy add ... --region GDELT`) be picked up automatically by the GDELT
    connector on 429, without passing --proxy on every call.  Never raises.
    """
    out: list[str] = []
    try:
        import os
        import json as _json
        ov = os.environ.get("AWR_PROXY_FILE")
        if ov:
            pf = Path(ov).expanduser()
        elif os.environ.get("APPDATA"):
            pf = Path(os.environ["APPDATA"]) / "agent-wholly-reach" / "proxies.json"
        else:
            pf = Path.home() / ".config" / "agent-wholly-reach" / "proxies.json"
        if pf.is_file():
            data = _json.loads(pf.read_text(encoding="utf-8"))
            for item in data.get("proxies", []):
                if not isinstance(item, dict):
                    continue
                region = str(item.get("region", "")).upper()
                url = str(item.get("url", "")).strip()
                if region == "GDELT" and url and "://" in url:
                    out.append(url)
    except Exception:
        pass
    return out


def run_gdelt(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    effective_query = _normalize_gdelt_query(args.query)
    params = {
        "query": effective_query,
        "mode": args.mode,
        "format": "json",
        "timespan": args.timespan,
    }
    if args.mode == "artlist":
        params["maxrecords"] = str(max(1, min(args.max_records, 250)))

    url = f"https://api.gdeltproject.org/api/v2/doc/doc?{urlencode(params)}"
    res = fetch_url(
        url,
        output_dir=output_dir,
        raw_name=f"gdelt_{args.mode}.json",
        proxy=args.proxy,
        timeout=min(args.timeout, 20),
        headers={"Accept": "application/json"},
        retries=1,
    )
    # GDELT v2 enforces a strict 1 req / 5s global cooldown; honor Retry-After with up to 2 polite retries on 429.
    for wait_default in (5.5, 8.5):
        if res["ok"] or res.get("status") != 429:
            break
        wait_s = wait_default
        ra = str(res.get("retry_after") or "").strip()
        if ra.isdigit():
            wait_s = max(5.5, min(float(ra), 15.0))
        time.sleep(wait_s)
        res = fetch_url(
            url,
            output_dir=output_dir,
            raw_name=f"gdelt_{args.mode}.json",
            proxy=args.proxy,
            timeout=min(args.timeout, 20),
            headers={"Accept": "application/json"},
            retries=1,
        )
    # The 429 is IP/segment-bound: some egress IPs are throttled while others
    # are fine (measured 2026-12-01).  If still rate-limited and no explicit
    # proxy was given, retry through any clean egress registered for GDELT.
    egress_used = ""
    if not res["ok"] and res.get("status") == 429 and not args.proxy:
        for alt in _gdelt_egress_pool():
            # Short timeout: a stale/dead egress must not stall every GDELT
            # call for 20s.  egress_manager only registers GDELT-200-verified
            # exits, so a healthy pool entry normally answers in ~1-3s.
            alt_res = fetch_url(
                url,
                output_dir=output_dir,
                raw_name=f"gdelt_{args.mode}.json",
                proxy=alt,
                timeout=min(args.timeout, 8),
                headers={"Accept": "application/json"},
                retries=0,
            )
            if alt_res.get("ok"):
                res = alt_res
                egress_used = alt
                break
    receipts = [_receipt_entry(res)]
    _write_json(output_dir / "receipts.json", receipts)

    if not res["ok"]:
        summary = {
            "source": "gdelt",
            "ok": False,
            "query": args.query,
            "effective_query": effective_query,
            "mode": args.mode,
            "error": res["error"],
            "stop_reason": "RATE_LIMITED" if res.get("status") == 429 else None,
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "gdelt.json", summary)
        return summary

    raw_text = res["data"].decode("utf-8", errors="replace").strip()
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        preview = _normalize_ws(raw_text)[:200]
        err_msg = f"GDELT non-JSON response: {preview}" if preview else f"Invalid JSON from GDELT: {exc}"
        summary = {
            "source": "gdelt",
            "ok": False,
            "query": args.query,
            "effective_query": effective_query,
            "mode": args.mode,
            "error": err_msg,
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "gdelt.json", summary)
        return summary

    if args.mode == "artlist":
        raw_articles = payload.get("articles") or []
        articles = []
        lang_counts: Counter[str] = Counter()
        country_counts: Counter[str] = Counter()
        domain_counts: Counter[str] = Counter()
        for item in raw_articles:
            lang = _normalize_ws(item.get("language")) or "unknown"
            country = _normalize_ws(item.get("sourcecountry")) or "unknown"
            domain = _normalize_ws(item.get("domain")) or urlparse(item.get("url", "")).netloc
            lang_counts[lang] += 1
            country_counts[country] += 1
            if domain:
                domain_counts[domain] += 1
            articles.append(
                {
                    "title": _normalize_ws(item.get("title")),
                    "url": item.get("url", ""),
                    "domain": domain,
                    "language": lang,
                    "sourcecountry": country,
                    "seendate": item.get("seendate", ""),
                    "socialimage": item.get("socialimage", ""),
                }
            )
        result_obj = {
            "source": "gdelt",
            "ok": True,
            "query": args.query,
            "mode": args.mode,
            "timespan": args.timespan,
            "article_count": len(articles),
            "languages": dict(lang_counts.most_common()),
            "source_countries": dict(country_counts.most_common()),
            "top_domains": dict(domain_counts.most_common(20)),
            "articles": articles,
            "egress_used": egress_used or None,
            "receipts": receipts,
        }
        md_lines = [
            f"# GDELT Global News Summary (`{args.query}`)",
            "",
            f"- Mode: `{args.mode}` | Timespan: `{args.timespan}` | Articles: **{len(articles)}**",
            f"- Languages ({len(lang_counts)}): "
            + ", ".join(f"{k} ({v})" for k, v in lang_counts.most_common(12)),
            f"- Source Countries ({len(country_counts)}): "
            + ", ".join(f"{k} ({v})" for k, v in country_counts.most_common(12)),
            "",
            "## Articles",
        ]
        for idx, art in enumerate(articles, 1):
            md_lines.append(
                f"{idx}. [{art['title'] or art['url']}]({art['url']}) "
                f"(`{art['domain']}`, {art['language']}, {art['sourcecountry']}, {art['seendate']})"
            )
        _write_json(output_dir / "gdelt.json", result_obj)
        _write_text(output_dir / "gdelt-summary.md", "\n".join(md_lines) + "\n")
        return {
            "source": "gdelt",
            "ok": True,
            "query": args.query,
            "mode": args.mode,
            "article_count": len(articles),
            "language_count": len(lang_counts),
            "country_count": len(country_counts),
            "top_languages": dict(lang_counts.most_common(5)),
            "top_countries": dict(country_counts.most_common(5)),
            "output_json": str(output_dir / "gdelt.json"),
            "output_md": str(output_dir / "gdelt-summary.md"),
            "sha256": res["sha256"],
        }

    # timelinevol mode
    timeline_raw = payload.get("timeline") or []
    points = []
    for series in timeline_raw:
        series_name = series.get("series", "Volume Intensity")
        for pt in series.get("data") or []:
            points.append(
                {
                    "series": series_name,
                    "date": pt.get("date", ""),
                    "value": float(pt.get("value", 0.0)),
                }
            )
    peak = max(points, key=lambda x: x["value"]) if points else None
    avg_val = round(sum(p["value"] for p in points) / len(points), 6) if points else 0.0
    result_obj = {
        "source": "gdelt",
        "ok": True,
        "query": args.query,
        "mode": args.mode,
        "timespan": args.timespan,
        "point_count": len(points),
        "avg_value": avg_val,
        "peak": peak,
        "points": points,
        "receipts": receipts,
    }
    md_lines = [
        f"# GDELT Volume Timeline (`{args.query}`)",
        "",
        f"- Mode: `{args.mode}` | Timespan: `{args.timespan}` | Points: **{len(points)}**",
        f"- Average Volume: `{avg_val}` | Peak: `{peak}`",
    ]
    _write_json(output_dir / "gdelt.json", result_obj)
    _write_text(output_dir / "gdelt-summary.md", "\n".join(md_lines) + "\n")
    return {
        "source": "gdelt",
        "ok": True,
        "query": args.query,
        "mode": args.mode,
        "point_count": len(points),
        "avg_value": avg_val,
        "peak": peak,
        "output_json": str(output_dir / "gdelt.json"),
        "output_md": str(output_dir / "gdelt-summary.md"),
        "sha256": res["sha256"],
    }


# ---------------------------------------------------------------------------
# 2. arXiv Atom API
# ---------------------------------------------------------------------------
def _format_arxiv_query(query: str) -> str:
    if re.search(r"\b(all|ti|au|abs|co|jr|cat|rn|id):", query):
        return query
    return f"all:{query}"


def run_arxiv(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sort_by = "relevance" if args.sort == "relevance" else "submittedDate"
    params = {
        "search_query": _format_arxiv_query(args.query),
        "start": "0",
        "max_results": str(max(1, min(args.max_results, 200))),
        "sortBy": sort_by,
        "sortOrder": "descending",
    }
    url = f"https://export.arxiv.org/api/query?{urlencode(params)}"
    res = fetch_url(
        url,
        output_dir=output_dir,
        raw_name="arxiv_feed.xml",
        proxy=args.proxy,
        timeout=args.timeout,
        headers={"Accept": "application/atom+xml, application/xml"},
    )
    receipts = [_receipt_entry(res)]
    _write_json(output_dir / "receipts.json", receipts)

    if not res["ok"]:
        summary = {
            "source": "arxiv",
            "ok": False,
            "query": args.query,
            "error": res["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "arxiv.json", summary)
        return summary

    try:
        root = ET.fromstring(res["data"])
    except ET.ParseError as exc:
        summary = {
            "source": "arxiv",
            "ok": False,
            "query": args.query,
            "error": f"XML parse error: {exc}",
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "arxiv.json", summary)
        return summary

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
        "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
    }
    total_el = root.find("opensearch:totalResults", ns)
    total_results = int(total_el.text) if total_el is not None and (total_el.text or "").isdigit() else None

    papers = []
    for entry in root.findall("atom:entry", ns):
        entry_id = _normalize_ws(entry.findtext("atom:id", default="", namespaces=ns))
        m_id = re.search(r"/abs/([^/?#]+)$", entry_id)
        arxiv_id = m_id.group(1) if m_id else entry_id
        title = _normalize_ws(entry.findtext("atom:title", default="", namespaces=ns))
        abstract = _normalize_ws(entry.findtext("atom:summary", default="", namespaces=ns))
        published = _normalize_ws(entry.findtext("atom:published", default="", namespaces=ns))
        updated = _normalize_ws(entry.findtext("atom:updated", default="", namespaces=ns))
        authors = [
            _normalize_ws(a.findtext("atom:name", default="", namespaces=ns))
            for a in entry.findall("atom:author", ns)
        ]
        authors = [a for a in authors if a]

        prim_el = entry.find("arxiv:primary_category", ns)
        primary_category = prim_el.attrib.get("term", "") if prim_el is not None else ""
        categories = [c.attrib.get("term", "") for c in entry.findall("atom:category", ns) if c.attrib.get("term")]
        if not primary_category and categories:
            primary_category = categories[0]

        pdf_url = ""
        doi = _normalize_ws(entry.findtext("arxiv:doi", default="", namespaces=ns))
        for link in entry.findall("atom:link", ns):
            href = link.attrib.get("href", "")
            ltitle = link.attrib.get("title", "")
            ltype = link.attrib.get("type", "")
            if ltitle == "pdf" or ltype == "application/pdf":
                pdf_url = href
            elif ltitle == "doi" and not doi:
                doi = href.replace("http://dx.doi.org/", "").replace("https://doi.org/", "")
        if not pdf_url and arxiv_id and "/" not in arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"

        papers.append(
            {
                "arxiv_id": arxiv_id,
                "url": entry_id,
                "title": title,
                "authors": authors,
                "published": published,
                "updated": updated,
                "primary_category": primary_category,
                "categories": categories,
                "pdf_url": pdf_url,
                "doi": doi,
                "abstract": abstract,
            }
        )

    # No relevance filtering here. Judging whether a paper is on-topic is the calling
    # agent's job: a token-overlap gate scored "The Chokepoint Economy: How Lithography
    # Equipment Became Strategic" at 0 hits and "Securing the Compute Frontier" at 0, i.e.
    # it silently removed exactly the differently-worded papers a reader recognises as
    # relevant. The tool returns everything it fetched and says only what the query was.
    result_obj = {
        "source": "arxiv",
        "ok": True,
        "query": args.query,
        "sort": sort_by,
        "total_results": total_results,
        "returned_count": len(papers),
        "papers": papers,
        "receipts": receipts,
    }
    md_lines = [
        f"# arXiv Literature Summary (`{args.query}`)",
        "",
        f"- Sort: `{sort_by}` | Returned: **{len(papers)}** (Total matched: `{total_results}`)",
        "",
    ]
    for idx, p in enumerate(papers, 1):
        author_str = ", ".join(p["authors"][:5]) + (" et al." if len(p["authors"]) > 5 else "")
        md_lines.append(f"## {idx}. {p['title']}")
        md_lines.append(
            f"- arXiv: `{p['arxiv_id']}` | Category: `{p['primary_category']}` | "
            f"Published: `{p['published'][:10]}` | Updated: `{p['updated'][:10]}`"
        )
        md_lines.append(f"- Authors: {author_str}")
        md_lines.append(f"- PDF: {p['pdf_url']}" + (f" | DOI: `{p['doi']}`" if p["doi"] else ""))
        md_lines.append(f"- Abstract: {p['abstract'][:400]}{'...' if len(p['abstract']) > 400 else ''}")
        md_lines.append("")

    _write_json(output_dir / "arxiv.json", result_obj)
    _write_text(output_dir / "arxiv-summary.md", "\n".join(md_lines))
    return {
        "source": "arxiv",
        "ok": True,
        "query": args.query,
        "sort": sort_by,
        "total_results": total_results,
        "returned_count": len(papers),
        "output_json": str(output_dir / "arxiv.json"),
        "output_md": str(output_dir / "arxiv-summary.md"),
        "sha256": res["sha256"],
    }


# ---------------------------------------------------------------------------
# 3. PubMed NCBI E-utilities
# ---------------------------------------------------------------------------
def run_pubmed(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []

    esearch_params = {
        "db": "pubmed",
        "term": args.query,
        "retmax": str(max(1, min(args.max_results, 200))),
        "retmode": "json",
    }
    esearch_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{urlencode(esearch_params)}"
    s_res = fetch_url(
        esearch_url,
        output_dir=output_dir,
        raw_name="pubmed_esearch.json",
        proxy=args.proxy,
        timeout=args.timeout,
        headers={"Accept": "application/json"},
    )
    receipts.append(_receipt_entry(s_res))

    if not s_res["ok"]:
        _write_json(output_dir / "receipts.json", receipts)
        summary = {
            "source": "pubmed",
            "ok": False,
            "query": args.query,
            "error": s_res["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "pubmed.json", summary)
        return summary

    try:
        esearch_data = json.loads(s_res["data"].decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        _write_json(output_dir / "receipts.json", receipts)
        summary = {
            "source": "pubmed",
            "ok": False,
            "query": args.query,
            "error": f"Invalid esearch JSON: {exc}",
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "pubmed.json", summary)
        return summary

    esearch_res = esearch_data.get("esearchresult") or {}
    idlist: list[str] = list(esearch_res.get("idlist") or [])
    total_count = int(esearch_res.get("count", 0)) if str(esearch_res.get("count", "")).isdigit() else len(idlist)

    articles: list[dict[str, Any]] = []
    if idlist:
        if args.delay > 0:
            time.sleep(args.delay)
        esummary_params = {
            "db": "pubmed",
            "id": ",".join(idlist),
            "retmode": "json",
        }
        esummary_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?{urlencode(esummary_params)}"
        sum_res = fetch_url(
            esummary_url,
            output_dir=output_dir,
            raw_name="pubmed_esummary.json",
            proxy=args.proxy,
            timeout=args.timeout,
            headers={"Accept": "application/json"},
        )
        receipts.append(_receipt_entry(sum_res))
        if not sum_res["ok"]:
            _write_json(output_dir / "receipts.json", receipts)
            summary = {
                "source": "pubmed",
                "ok": False,
                "query": args.query,
                "error": sum_res["error"],
                "output_dir": str(output_dir),
                "receipts_path": str(output_dir / "receipts.json"),
            }
            _write_json(output_dir / "pubmed.json", summary)
            return summary

        esummary_data = json.loads(sum_res["data"].decode("utf-8", errors="replace"))
        result_map = esummary_data.get("result") or {}
        for pmid in idlist:
            rec = result_map.get(str(pmid))
            if not isinstance(rec, dict):
                continue
            authors = [a.get("name", "") for a in (rec.get("authors") or []) if isinstance(a, dict) and a.get("name")]
            doi = ""
            for aid in rec.get("articleids") or []:
                if isinstance(aid, dict) and aid.get("idtype") == "doi":
                    doi = aid.get("value", "")
                    break
            if not doi:
                eloc = rec.get("elocationid", "")
                m_doi = re.search(r"10\.\d{4,9}/\S+", eloc)
                if m_doi:
                    doi = m_doi.group(0).rstrip(".")
            articles.append(
                {
                    "pmid": str(pmid),
                    "title": _normalize_ws(rec.get("title")),
                    "journal": _normalize_ws(rec.get("fulljournalname") or rec.get("source")),
                    "pubdate": _normalize_ws(rec.get("pubdate")),
                    "authors": authors,
                    "doi": doi,
                    "pubmed_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                }
            )

    _write_json(output_dir / "receipts.json", receipts)
    result_obj = {
        "source": "pubmed",
        "ok": True,
        "query": args.query,
        "total_count": total_count,
        "returned_count": len(articles),
        "articles": articles,
        "receipts": receipts,
    }
    md_lines = [
        f"# PubMed Literature Summary (`{args.query}`)",
        "",
        f"- Total Matched: **{total_count}** | Returned: **{len(articles)}**",
        "",
    ]
    for idx, a in enumerate(articles, 1):
        author_str = ", ".join(a["authors"][:5]) + (" et al." if len(a["authors"]) > 5 else "")
        md_lines.append(f"{idx}. **{a['title']}** — *{a['journal']}* ({a['pubdate']})")
        md_lines.append(
            f"   - PMID: `{a['pmid']}` | Authors: {author_str}"
            + (f" | DOI: `{a['doi']}`" if a["doi"] else "")
            + f" | [PubMed]({a['pubmed_url']})"
        )

    _write_json(output_dir / "pubmed.json", result_obj)
    _write_text(output_dir / "pubmed-summary.md", "\n".join(md_lines) + "\n")
    return {
        "source": "pubmed",
        "ok": True,
        "query": args.query,
        "total_count": total_count,
        "returned_count": len(articles),
        "output_json": str(output_dir / "pubmed.json"),
        "output_md": str(output_dir / "pubmed-summary.md"),
        "receipt_count": len(receipts),
    }


# ---------------------------------------------------------------------------
# 4. Hacker News Algolia API
# ---------------------------------------------------------------------------
def run_hn(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    params = {
        "query": args.query,
        "tags": args.tags,
        "hitsPerPage": str(max(1, min(args.max_results, 100))),
    }
    url = f"https://hn.algolia.com/api/v1/search?{urlencode(params)}"
    res = fetch_url(
        url,
        output_dir=output_dir,
        raw_name=f"hn_{args.tags}.json",
        proxy=args.proxy,
        timeout=args.timeout,
        headers={"Accept": "application/json"},
    )
    receipts = [_receipt_entry(res)]
    _write_json(output_dir / "receipts.json", receipts)

    if not res["ok"]:
        summary = {
            "source": "hn",
            "ok": False,
            "query": args.query,
            "tags": args.tags,
            "error": res["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "hn.json", summary)
        return summary

    payload = json.loads(res["data"].decode("utf-8", errors="replace"))
    hits = []
    for h in payload.get("hits") or []:
        oid = str(h.get("objectID") or "")
        title = _normalize_ws(h.get("title") or h.get("story_title"))
        item_url = h.get("url") or h.get("story_url") or ""
        comment_preview = _normalize_ws(re.sub(r"<[^>]+>", " ", h.get("comment_text") or ""))[:300]
        hits.append(
            {
                "object_id": oid,
                "title": title,
                "url": item_url,
                "hn_url": f"https://news.ycombinator.com/item?id={oid}" if oid else "",
                "author": h.get("author", ""),
                "points": h.get("points"),
                "num_comments": h.get("num_comments"),
                "created_at": h.get("created_at", ""),
                "comment_preview": comment_preview,
            }
        )

    result_obj = {
        "source": "hn",
        "ok": True,
        "query": args.query,
        "tags": args.tags,
        "nb_hits": payload.get("nbHits", len(hits)),
        "returned_count": len(hits),
        "hits": hits,
        "receipts": receipts,
    }
    md_lines = [
        f"# Hacker News Discussions (`{args.query}`)",
        "",
        f"- Tags: `{args.tags}` | Total Hits: **{result_obj['nb_hits']}** | Returned: **{len(hits)}**",
        "",
    ]
    for idx, h in enumerate(hits, 1):
        pts = h["points"] if h["points"] is not None else "-"
        cmts = h["num_comments"] if h["num_comments"] is not None else "-"
        link_md = f"[{h['title'] or h['object_id']}]({h['url'] or h['hn_url']})"
        md_lines.append(
            f"{idx}. {link_md} — `{pts}` pts, `{cmts}` comments, by `{h['author']}` ({h['created_at'][:10]}) "
            f"[HN]({h['hn_url']})"
        )
        if h["comment_preview"]:
            md_lines.append(f"   > {h['comment_preview']}")

    _write_json(output_dir / "hn.json", result_obj)
    _write_text(output_dir / "hn-summary.md", "\n".join(md_lines) + "\n")
    return {
        "source": "hn",
        "ok": True,
        "query": args.query,
        "tags": args.tags,
        "nb_hits": result_obj["nb_hits"],
        "returned_count": len(hits),
        "output_json": str(output_dir / "hn.json"),
        "output_md": str(output_dir / "hn-summary.md"),
        "sha256": res["sha256"],
    }


# ---------------------------------------------------------------------------
# 5. Wikipedia Multi-Language Reference Miner
# ---------------------------------------------------------------------------
def _detect_seed_lang(title: str, langs: list[str], explicit_seed: str | None) -> str:
    if explicit_seed and explicit_seed != "auto":
        return explicit_seed
    if re.search(r"[\u4e00-\u9fff]", title) and "zh" in langs:
        return "zh"
    if re.search(r"[\u3040-\u30ff]", title) and "ja" in langs:
        return "ja"
    if "en" in langs:
        return "en"
    return langs[0]


def _extract_wiki_extlinks(page: dict[str, Any]) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for item in page.get("extlinks") or []:
        u = item.get("*") or item.get("url") or ""
        u = u.strip()
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith(("http://", "https://")) and u not in seen:
            seen.add(u)
            urls.append(u)
    return urls


def run_wiki_multilang(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    langs = [x.strip().lower() for x in args.langs.split(",") if x.strip()]
    if not langs:
        langs = ["en"]
    seed_lang = _detect_seed_lang(args.title, langs, args.source_lang)
    if seed_lang not in langs:
        langs = [seed_lang] + langs

    receipts: list[dict[str, Any]] = []

    # Step 1: Query langlinks on seed language edition
    ll_params = {
        "action": "query",
        "prop": "langlinks",
        "lllimit": "500",
        "titles": args.title,
        "redirects": "1",
        "format": "json",
    }
    ll_url = f"https://{seed_lang}.wikipedia.org/w/api.php?{urlencode(ll_params)}"
    ll_res = fetch_url(
        ll_url,
        output_dir=output_dir,
        raw_name=f"wiki_{seed_lang}_langlinks.json",
        proxy=args.proxy,
        timeout=args.timeout,
        headers={"Accept": "application/json"},
    )
    receipts.append(_receipt_entry(ll_res))

    title_by_lang: dict[str, str] = {seed_lang: args.title}
    if ll_res["ok"]:
        try:
            ll_json = json.loads(ll_res["data"].decode("utf-8", errors="replace"))
            pages = (ll_json.get("query") or {}).get("pages") or {}
            for page in pages.values():
                if not isinstance(page, dict) or page.get("missing") is not None:
                    continue
                if page.get("title"):
                    title_by_lang[seed_lang] = page["title"]
                for ll in page.get("langlinks") or []:
                    code = (ll.get("lang") or "").lower()
                    ltitle = ll.get("*") or ll.get("title") or ""
                    if code in langs and ltitle:
                        title_by_lang[code] = ltitle
        except json.JSONDecodeError:
            pass

    # Step 2: Fetch extracts + extlinks concurrently across distinct Wikipedia language subdomains
    editions: dict[str, dict[str, Any]] = {}
    url_to_langs: dict[str, set[str]] = {}
    domain_to_langs: dict[str, set[str]] = {}

    def _fetch_edition(lang: str) -> tuple[str, dict[str, Any] | None]:
        page_title = title_by_lang.get(lang)
        if not page_title:
            return lang, None
        ex_params = {
            "action": "query",
            "prop": "extracts|extlinks",
            "exintro": "1",
            "explaintext": "1",
            "ellimit": "500",
            "titles": page_title,
            "redirects": "1",
            "format": "json",
        }
        ex_url = f"https://{lang}.wikipedia.org/w/api.php?{urlencode(ex_params)}"
        ex_res = fetch_url(
            ex_url,
            output_dir=output_dir,
            raw_name=f"wiki_{lang}_page.json",
            proxy=args.proxy,
            timeout=args.timeout,
            headers={"Accept": "application/json"},
        )
        return lang, ex_res

    fetched_map: dict[str, dict[str, Any] | None] = {}
    if len(langs) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(langs))) as pool:
            for lang, ex_res in pool.map(_fetch_edition, langs):
                fetched_map[lang] = ex_res
    else:
        for lang in langs:
            _, ex_res = _fetch_edition(lang)
            fetched_map[lang] = ex_res

    for lang in langs:
        page_title = title_by_lang.get(lang)
        ex_res = fetched_map.get(lang)
        if not page_title or ex_res is None:
            editions[lang] = {"available": False, "title": "", "url": "", "extract": "", "extlinks": []}
            continue
        receipts.append(_receipt_entry(ex_res))
        if not ex_res["ok"]:
            editions[lang] = {
                "available": False,
                "title": page_title,
                "url": f"https://{lang}.wikipedia.org/wiki/{quote(page_title.replace(' ', '_'))}",
                "error": ex_res["error"],
                "extract": "",
                "extlinks": [],
            }
            continue

        ex_json = json.loads(ex_res["data"].decode("utf-8", errors="replace"))
        pages = (ex_json.get("query") or {}).get("pages") or {}
        page_obj = next((p for p in pages.values() if isinstance(p, dict)), {})
        if page_obj.get("missing") is not None:
            editions[lang] = {"available": False, "title": page_title, "url": "", "extract": "", "extlinks": []}
            continue

        resolved_title = page_obj.get("title") or page_title
        extlinks = _extract_wiki_extlinks(page_obj)
        domains = Counter(urlparse(u).netloc.lower() for u in extlinks if urlparse(u).netloc)
        for u in extlinks:
            url_to_langs.setdefault(u, set()).add(lang)
            dom = urlparse(u).netloc.lower()
            if dom:
                domain_to_langs.setdefault(dom, set()).add(lang)

        editions[lang] = {
            "available": True,
            "title": resolved_title,
            "url": f"https://{lang}.wikipedia.org/wiki/{quote(resolved_title.replace(' ', '_'))}",
            "extract": _normalize_ws(page_obj.get("extract")),
            "extlink_count": len(extlinks),
            "extlinks": extlinks,
            "top_domains": dict(domains.most_common(15)),
        }

    shared_extlinks = sorted(u for u, lset in url_to_langs.items() if len(lset) >= 2)
    unique_extlinks_by_lang = {
        lang: sorted(u for u, lset in url_to_langs.items() if lset == {lang})
        for lang in langs
    }
    unique_domains_by_lang = {
        lang: sorted(d for d, lset in domain_to_langs.items() if lset == {lang})
        for lang in langs
    }

    _write_json(output_dir / "receipts.json", receipts)
    result_obj = {
        "source": "wiki-multilang",
        "ok": any(e.get("available") for e in editions.values()),
        "seed_title": args.title,
        "seed_lang": seed_lang,
        "langs": langs,
        "editions": editions,
        "comparison": {
            "total_unique_extlinks": len(url_to_langs),
            "shared_extlink_count": len(shared_extlinks),
            "shared_extlinks": shared_extlinks,
            "unique_extlinks_by_lang": unique_extlinks_by_lang,
            "unique_domains_by_lang": unique_domains_by_lang,
        },
        "receipts": receipts,
    }

    md_lines = [
        f"# Cross-Lingual Wikipedia Reference Comparison (`{args.title}`)",
        "",
        f"- Seed Language: `{seed_lang}` | Requested Editions: `{', '.join(langs)}`",
        f"- Total Unique External References: **{len(url_to_langs)}** | Shared across >=2 editions: **{len(shared_extlinks)}**",
        "",
        "## Editions Overview",
    ]
    for lang in langs:
        ed = editions[lang]
        if not ed.get("available"):
            md_lines.append(f"- `{lang}`: not available")
            continue
        uniq_cnt = len(unique_extlinks_by_lang.get(lang, []))
        md_lines.append(
            f"- `{lang}`: [{ed['title']}]({ed['url']}) — "
            f"{ed['extlink_count']} extlinks (**{uniq_cnt}** unique to `{lang}`)"
        )
        if ed.get("extract"):
            md_lines.append(f"  - Intro: {ed['extract'][:240]}{'...' if len(ed['extract']) > 240 else ''}")
    md_lines.append("")
    md_lines.append("## Region/Language-Specific Primary References (Unique per Edition)")
    for lang in langs:
        uniq = unique_extlinks_by_lang.get(lang, [])
        if not uniq:
            continue
        md_lines.append(f"### Unique to `{lang}` ({len(uniq)})")
        for u in uniq[:15]:
            md_lines.append(f"- {u}")

    _write_json(output_dir / "wiki-multilang.json", result_obj)
    _write_text(output_dir / "wiki-multilang-summary.md", "\n".join(md_lines) + "\n")
    return {
        "source": "wiki-multilang",
        "ok": result_obj["ok"],
        "seed_title": args.title,
        "seed_lang": seed_lang,
        "editions_found": [l for l, e in editions.items() if e.get("available")],
        "total_unique_extlinks": len(url_to_langs),
        "shared_extlink_count": len(shared_extlinks),
        "unique_extlink_counts": {l: len(unique_extlinks_by_lang[l]) for l in langs},
        "output_json": str(output_dir / "wiki-multilang.json"),
        "output_md": str(output_dir / "wiki-multilang-summary.md"),
        "receipt_count": len(receipts),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Global breadth connectors (GDELT, arXiv, PubMed, Hacker News, cross-lingual Wikipedia)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_gdelt = sub.add_parser("gdelt", help="Query GDELT v2 DOC API (100+ languages).")
    p_gdelt.add_argument("--query", required=True)
    p_gdelt.add_argument("--output-dir", default=None, help="optional: also write the receipt here")
    p_gdelt.add_argument("--mode", choices=["artlist", "timelinevol"], default="artlist")
    p_gdelt.add_argument("--max-records", "--limit", dest="max_records", type=int, default=50)
    p_gdelt.add_argument("--timespan", default="3m")
    p_gdelt.add_argument("--proxy", default=None)
    p_gdelt.add_argument("--timeout", type=int, default=30)
    p_gdelt.set_defaults(func=run_gdelt)

    p_arxiv = sub.add_parser(
        "arxiv",
        help="Query arXiv Atom API.",
        epilog=(
            "Returns every paper the API listed, unfiltered. Judging topical relevance is "
            "the caller's job -- a token-overlap gate used to drop papers that word things "
            "differently ('The Chokepoint Economy: How Lithography Equipment Became "
            "Strategic' scored 0 hits, 'Securing the Compute Frontier' scored 0)."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_arxiv.add_argument("--query", required=True)
    p_arxiv.add_argument("--output-dir", default=None, help="optional: also write the receipt here")
    p_arxiv.add_argument("--max-results", "--limit", dest="max_results", type=int, default=20)
    p_arxiv.add_argument("--sort", choices=["relevance", "submittedDate"], default="relevance")
    p_arxiv.add_argument("--strict-relevance", action="store_true",
                         help="no-op, kept for compatibility (relevance is the caller's call)")
    p_arxiv.add_argument("--proxy", default=None)
    p_arxiv.add_argument("--timeout", type=int, default=30)
    p_arxiv.set_defaults(func=run_arxiv)

    p_pubmed = sub.add_parser("pubmed", help="Query NCBI PubMed E-utilities.")
    p_pubmed.add_argument("--query", required=True)
    p_pubmed.add_argument("--output-dir", default=None, help="optional: also write the receipt here")
    p_pubmed.add_argument("--max-results", "--limit", dest="max_results", type=int, default=20)
    p_pubmed.add_argument("--proxy", default=None)
    p_pubmed.add_argument("--timeout", type=int, default=30)
    p_pubmed.add_argument("--delay", type=float, default=0.4)
    p_pubmed.set_defaults(func=run_pubmed)

    p_hn = sub.add_parser("hn", help="Query Hacker News Algolia API.")
    p_hn.add_argument("--query", required=True)
    p_hn.add_argument("--output-dir", default=None, help="optional: also write the receipt here")
    p_hn.add_argument("--max-results", "--limit", dest="max_results", type=int, default=25)
    p_hn.add_argument("--tags", choices=["story", "comment"], default="story")
    p_hn.add_argument("--proxy", default=None)
    p_hn.add_argument("--timeout", type=int, default=30)
    p_hn.set_defaults(func=run_hn)

    p_wiki = sub.add_parser("wiki-multilang", help="Compare cross-lingual Wikipedia editions & external references.")
    p_wiki.add_argument("--title", "--query", dest="title", required=True)
    p_wiki.add_argument("--langs", default="zh,en,ja,de")
    p_wiki.add_argument("--source-lang", default="auto")
    p_wiki.add_argument("--output-dir", default=None, help="optional: also write the receipt here")
    p_wiki.add_argument("--proxy", default=None)
    p_wiki.add_argument("--timeout", type=int, default=30)
    p_wiki.add_argument("--delay", type=float, default=0.4)
    p_wiki.set_defaults(func=run_wiki_multilang)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    # --output-dir is optional: the result is already on stdout, so a quick query should
    # not be forced to create a directory just to read the JSON.
    if not getattr(args, "output_dir", None):
        import tempfile as _tempfile
        args.output_dir = _tempfile.mkdtemp(prefix="breadth-")
    summary = args.func(args)
    # The receipt is written to output_json, but a piping caller wants the rows in the
    # envelope too -- otherwise "query and read" needs a second step and a temp path.
    if not summary.get("items") and summary.get("output_json"):
        try:
            from pathlib import Path as _Path
            payload = json.loads(_Path(summary["output_json"]).read_text(encoding="utf-8"))
            rows = (payload.get("items") or payload.get("results") or payload.get("entries")
                    or payload.get("papers") or payload.get("posts") or payload.get("stories")
                    or [])
            if isinstance(rows, list):
                summary["items"] = rows[:25]
                summary["items_embedded"] = True
        except (OSError, ValueError):
            pass
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
