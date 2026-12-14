#!/usr/bin/env python3
"""Academic Citation Graph Snowballing + Retraction/Correction Checker.

Uses free public official APIs (OpenAlex + Crossref) with stdlib only:
- Resolves a seed paper by DOI, arXiv ID, OpenAlex ID, or title query.
- Checks Crossref for retractions, corrections, errata, and expressions of concern.
- Expands backward (top foundational references by cited_by_count) and forward
  (top citing works by cited_by_count + most recent citing works by publication_date),
  flagging replications, critiques, retractions, errata, meta-analyses, and surveys.
- Saves raw API response bytes + SHA-256 manifest, citation-graph.json, and snowball-report.md.
- Emits one JSON summary line on stdout (ensure_ascii=False).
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
import datetime as dt
import gzip
import hashlib
import http.client
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from typing import Any

USER_AGENT = "DeepResearchLoop/3.0 (mailto:research@example.org)"
OPENALEX_BASE = "https://api.openalex.org"
CROSSREF_BASE = "https://api.crossref.org"

FLAG_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("replication", re.compile(r"\breplicat", re.IGNORECASE)),
    ("reproducibility", re.compile(r"\breproduc", re.IGNORECASE)),
    ("critique", re.compile(r"\bcritiqu", re.IGNORECASE)),
    ("comment_on", re.compile(r"\bcomment\s+on\b", re.IGNORECASE)),
    ("retraction", re.compile(r"\bretract", re.IGNORECASE)),
    ("erratum", re.compile(r"\berrat(?:um|a)\b|\bcorrigend", re.IGNORECASE)),
    ("meta_analysis", re.compile(r"\bmeta-?analysis\b", re.IGNORECASE)),
    ("survey", re.compile(r"\bsurvey\b|\bsystematic\s+review\b", re.IGNORECASE)),
]

RETRACTION_KEYWORDS = ("retract", "withdraw")
CORRECTION_KEYWORDS = ("correct", "errat", "corrigend", "expression-of-concern", "concern", "addendum")


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_opener(proxy: str | None = None) -> urllib.request.OpenerDirector:
    handlers: list[Any] = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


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


class RawFetcher:
    def __init__(self, raw_dir: Path, proxy: str | None = None, timeout: int = 30, retries: int = 2) -> None:
        self.raw_dir = raw_dir
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.opener = build_opener(proxy)
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.receipts: list[dict[str, Any]] = []

    def fetch_json(self, url: str, name: str, extra_headers: dict[str, str] | None = None) -> tuple[int, Any, dict[str, Any]]:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }
        if extra_headers:
            headers.update(extra_headers)
        status = 0
        raw_bytes = b""
        error_msg: str | None = None
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(url, headers=headers, method="GET")
            status = 0
            raw_bytes = b""
            error_msg = None
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    status = getattr(resp, "status", 200)
                    raw_bytes = resp.read()
                    enc = resp.headers.get("Content-Encoding", "") if getattr(resp, "headers", None) else ""
                    raw_bytes = _decode_compressed(raw_bytes, enc)
                break
            except urllib.error.HTTPError as exc:
                status = exc.code
                try:
                    raw_bytes = exc.read()
                    enc = exc.headers.get("Content-Encoding", "") if getattr(exc, "headers", None) else ""
                    raw_bytes = _decode_compressed(raw_bytes, enc)
                except Exception:
                    raw_bytes = b""
                error_msg = f"HTTP {exc.code}: {exc.reason}"
                if status in (429, 502, 503, 504) and attempt < self.retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
            except (urllib.error.URLError, ssl.SSLError, TimeoutError, ConnectionError, http.client.HTTPException, OSError) as exc:
                status = 0
                error_msg = f"{type(exc).__name__}: {exc}"
                if attempt < self.retries:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                break
            except Exception as exc:
                status = 0
                error_msg = f"{type(exc).__name__}: {exc}"
                break

        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "response"
        raw_file = self.raw_dir / f"{safe_name}.json"
        raw_file.write_bytes(raw_bytes)
        receipt = {
            "name": name,
            "url": url,
            "file": str(raw_file),
            "status": status,
            "bytes": len(raw_bytes),
            "sha256": sha256_bytes(raw_bytes),
            "fetched_at": utc_now_iso(),
            "error": error_msg,
        }
        self.receipts.append(receipt)

        parsed: Any = None
        if raw_bytes:
            try:
                parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                parsed = None
        return status, parsed, receipt


def normalize_doi(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    return s.strip() or None


def short_openalex_id(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.search(r"(W\d+)$", raw.strip(), flags=re.IGNORECASE)
    return m.group(1).upper() if m else None


def classify_identifier(identifier: str) -> tuple[str, str]:
    s = identifier.strip()
    if re.match(r"^(?:https?://openalex\.org/)?W\d+$", s, flags=re.IGNORECASE):
        return "openalex", short_openalex_id(s) or s
    if re.match(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?10\.\d{4,9}/\S+$", s, flags=re.IGNORECASE):
        return "doi", normalize_doi(s) or s
    m_arxiv = re.match(r"^(?:arxiv:\s*)?(\d{4}\.\d{4,5}(?:v\d+)?)$", s, flags=re.IGNORECASE)
    if m_arxiv:
        arxiv_id = re.sub(r"v\d+$", "", m_arxiv.group(1), flags=re.IGNORECASE)
        return "arxiv", arxiv_id
    return "title", s


def detect_title_flags(title: str | None) -> list[str]:
    if not title:
        return []
    flags: list[str] = []
    for label, pattern in FLAG_PATTERNS:
        if pattern.search(title):
            flags.append(label)
    return flags


def summarize_openalex_work(work: dict[str, Any]) -> dict[str, Any]:
    oa_id_full = work.get("id") or ""
    oa_id = short_openalex_id(oa_id_full)
    doi = normalize_doi(work.get("doi"))
    primary_loc = work.get("primary_location") or {}
    source = primary_loc.get("source") or {}
    venue = source.get("display_name") or (work.get("host_venue") or {}).get("display_name") or ""
    open_access = work.get("open_access") or {}
    best_oa = work.get("best_oa_location") or {}
    oa_pdf_url = best_oa.get("pdf_url") or primary_loc.get("pdf_url") or open_access.get("oa_url") or None

    authorships = work.get("authorships") or []
    authors = [
        (a.get("author") or {}).get("display_name", "")
        for a in authorships[:10]
        if (a.get("author") or {}).get("display_name")
    ]
    title = work.get("display_name") or work.get("title") or ""
    return {
        "openalex_id": oa_id,
        "openalex_url": oa_id_full,
        "doi": doi,
        "title": title,
        "publication_year": work.get("publication_year"),
        "publication_date": work.get("publication_date"),
        "venue": venue,
        "authors": authors,
        "author_count": len(authorships),
        "cited_by_count": work.get("cited_by_count") or 0,
        "is_retracted": bool(work.get("is_retracted", False)),
        "oa_pdf_url": oa_pdf_url,
        "type": work.get("type") or "",
        "flags": detect_title_flags(title),
    }


def resolve_seed_paper(fetcher: RawFetcher, identifier: str) -> tuple[dict[str, Any] | None, str, list[str]]:
    kind, norm = classify_identifier(identifier)
    warnings: list[str] = []

    if kind == "openalex":
        url = f"{OPENALEX_BASE}/works/{urllib.parse.quote(norm)}"
        status, data, _ = fetcher.fetch_json(url, "seed_openalex")
        if status == 200 and isinstance(data, dict) and data.get("id"):
            return data, kind, warnings
        warnings.append(f"OpenAlex ID lookup failed (HTTP {status})")
        return None, kind, warnings

    if kind == "doi":
        doi_url = f"https://doi.org/{norm}"
        url = f"{OPENALEX_BASE}/works/{urllib.parse.quote(doi_url, safe=':/')}"
        status, data, _ = fetcher.fetch_json(url, "seed_doi")
        if status == 200 and isinstance(data, dict) and data.get("id"):
            return data, kind, warnings
        # A DOI that does not resolve is a *failed* lookup, not a query. This used to fall
        # through to `works?search=<the doi string>` and silently take results[0] -- for
        # 10.1016/j.jinteco.2023.103745 (404 at doi.org, Crossref and OpenAlex) that picked
        # an unrelated 2026 preprint, and the whole snowball was reported against it.
        warnings.append(f"DOI did not resolve (HTTP {status}); refusing to substitute another work")
        return None, kind, warnings

    if kind == "arxiv":
        arxiv_doi = f"10.48550/arXiv.{norm}"
        doi_url = f"https://doi.org/{arxiv_doi}"
        url = f"{OPENALEX_BASE}/works/{urllib.parse.quote(doi_url, safe=':/')}"
        status, data, _ = fetcher.fetch_json(url, "seed_arxiv_doi")
        if status == 200 and isinstance(data, dict) and data.get("id"):
            return data, kind, warnings
        warnings.append(f"OpenAlex arXiv DOI lookup returned HTTP {status}, trying search fallback")

    # Title query or fallback search
    query = norm if kind != "arxiv" else f"arXiv:{norm}"
    url = f"{OPENALEX_BASE}/works?search={urllib.parse.quote(query)}&per-page=5"
    status, data, _ = fetcher.fetch_json(url, "seed_search")
    if status == 200 and isinstance(data, dict):
        results = data.get("results") or []
        if results:
            return results[0], kind, warnings
    warnings.append(f"OpenAlex search failed to resolve seed '{identifier}' (HTTP {status})")
    return None, kind, warnings


def _extract_crossref_date(entry: dict[str, Any]) -> str | None:
    updated = entry.get("updated") or {}
    parts = updated.get("date-parts")
    if isinstance(parts, list) and parts and isinstance(parts[0], list):
        return "-".join(f"{int(p):02d}" for p in parts[0])
    return updated.get("date-time")


def check_crossref_retraction(fetcher: RawFetcher, doi: str | None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "checked": False,
        "doi": doi,
        "is_retracted": False,
        "retraction_notices": [],
        "correction_notices": [],
        "update_to": [],
        "updated_by": [],
        "error": None,
    }
    if not doi:
        return result

    url = f"{CROSSREF_BASE}/works/{urllib.parse.quote(doi, safe='')}"
    status, data, receipt = fetcher.fetch_json(url, "crossref_work")
    if status != 200 or not isinstance(data, dict):
        result["error"] = receipt.get("error") or f"HTTP {status}"
        return result

    result["checked"] = True
    msg = data.get("message") or {}
    update_to = msg.get("update-to") or []
    updated_by = msg.get("updated-by") or []
    result["update_to"] = update_to
    result["updated_by"] = updated_by

    if msg.get("is-retracted") is True:
        result["is_retracted"] = True

    for entry in updated_by:
        if not isinstance(entry, dict):
            continue
        etype = str(entry.get("type") or "").lower()
        label = str(entry.get("label") or "").lower()
        combined = f"{etype} {label}"
        notice = {
            "type": entry.get("type") or "",
            "label": entry.get("label") or "",
            "doi": normalize_doi(entry.get("DOI")),
            "updated_date": _extract_crossref_date(entry),
            "source": entry.get("source") or "",
        }
        if any(k in combined for k in RETRACTION_KEYWORDS):
            result["is_retracted"] = True
            result["retraction_notices"].append(notice)
        elif any(k in combined for k in CORRECTION_KEYWORDS):
            result["correction_notices"].append(notice)

    # Also inspect relation.is-retracted-by if present
    relations = msg.get("relation") or {}
    for rel_key in ("is-retracted-by", "is-updated-by"):
        for item in relations.get(rel_key) or []:
            if not isinstance(item, dict):
                continue
            notice = {
                "type": rel_key,
                "label": item.get("id-type") or rel_key,
                "doi": normalize_doi(item.get("id")),
                "updated_date": None,
                "source": item.get("asserted-by") or "",
            }
            if rel_key == "is-retracted-by":
                result["is_retracted"] = True
                result["retraction_notices"].append(notice)
            else:
                result["correction_notices"].append(notice)

    return result


def fetch_backward_citations(
    fetcher: RawFetcher, referenced_works: list[str], max_backward: int
) -> list[dict[str, Any]]:
    short_ids = [sid for r in referenced_works if (sid := short_openalex_id(r))]
    if not short_ids or max_backward <= 0:
        return []

    # Query up to 100 referenced works in chunks of 50 to rank foundational ones
    collected: list[dict[str, Any]] = []
    target_ids = short_ids[:100]
    chunk_size = 50
    for idx in range(0, len(target_ids), chunk_size):
        chunk = target_ids[idx : idx + chunk_size]
        filter_val = "|".join(chunk)
        url = (
            f"{OPENALEX_BASE}/works?"
            f"filter=openalex:{urllib.parse.quote(filter_val, safe='|')}"
            f"&per-page={len(chunk)}&sort=cited_by_count:desc"
        )
        status, data, _ = fetcher.fetch_json(url, f"backward_chunk_{idx // chunk_size + 1}")
        if status == 200 and isinstance(data, dict):
            for w in data.get("results") or []:
                collected.append(summarize_openalex_work(w))

    collected.sort(key=lambda x: (x.get("cited_by_count") or 0, x.get("publication_year") or 0), reverse=True)
    return collected[:max_backward]


def fetch_forward_citations(
    fetcher: RawFetcher, seed_openalex_id: str, max_forward: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    if not seed_openalex_id or max_forward <= 0:
        return [], [], []

    per_page = min(max_forward, 50)
    top_url = (
        f"{OPENALEX_BASE}/works?"
        f"filter=cites:{urllib.parse.quote(seed_openalex_id)}"
        f"&sort=cited_by_count:desc&per-page={per_page}"
    )
    recent_url = (
        f"{OPENALEX_BASE}/works?"
        f"filter=cites:{urllib.parse.quote(seed_openalex_id)}"
        f"&sort=publication_date:desc&per-page={per_page}"
    )

    top_works: list[dict[str, Any]] = []
    status_top, data_top, _ = fetcher.fetch_json(top_url, "forward_top_cited")
    if status_top == 200 and isinstance(data_top, dict):
        top_works = [summarize_openalex_work(w) for w in (data_top.get("results") or [])[:max_forward]]

    recent_works: list[dict[str, Any]] = []
    status_rec, data_rec, _ = fetcher.fetch_json(recent_url, "forward_most_recent")
    if status_rec == 200 and isinstance(data_rec, dict):
        recent_works = [summarize_openalex_work(w) for w in (data_rec.get("results") or [])[:max_forward]]

    # Deduplicated flagged works across both forward lists
    flagged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for w in top_works + recent_works:
        if w.get("flags"):
            key = w.get("openalex_id") or w.get("doi") or w.get("title") or ""
            if key and key not in seen:
                seen.add(key)
                flagged.append(w)

    return top_works, recent_works, flagged


def render_markdown_report(graph: dict[str, Any]) -> str:
    seed = graph["seed"]
    cr = graph["crossref"]
    lines: list[str] = [
        f"# Citation Snowball Report: {seed.get('title') or 'Unknown Work'}",
        "",
        f"- **Generated (UTC)**: {graph['generated_at']}",
        f"- **Input Query**: `{graph['input_id']}` (resolved via `{graph['resolved_kind']}`)",
        f"- **OpenAlex ID**: `{seed.get('openalex_id') or 'N/A'}`",
        f"- **Canonical DOI**: `{seed.get('doi') or 'N/A'}`",
        f"- **Year / Date**: {seed.get('publication_year') or 'N/A'} ({seed.get('publication_date') or 'N/A'})",
        f"- **Venue**: {seed.get('venue') or 'N/A'}",
        f"- **Authors**: {', '.join(seed.get('authors') or []) or 'N/A'}",
        f"- **Cited By Count**: {seed.get('cited_by_count', 0)}",
        f"- **OA PDF URL**: {seed.get('oa_pdf_url') or 'N/A'}",
        "",
    ]

    if seed.get("is_retracted") or cr.get("is_retracted"):
        lines.append("> [!CAUTION]")
        lines.append("> **RETRACTED WORK DETECTED** — Verify retraction notices below before citing.")
        lines.append("")
    elif cr.get("correction_notices"):
        lines.append("> [!WARNING]")
        lines.append(f"> **{len(cr['correction_notices'])} Correction/Erratum Notice(s) Found** via Crossref.")
        lines.append("")
    else:
        lines.append("> [!NOTE]")
        lines.append(
            f"> Crossref retraction check: {'Checked, no retraction notices found.' if cr.get('checked') else 'Not checked / unavailable.'}"
        )
        lines.append("")

    if cr.get("retraction_notices") or cr.get("correction_notices"):
        lines.append("## Retraction & Correction Notices (Crossref)")
        lines.append("")
        for notice in cr.get("retraction_notices") or []:
            lines.append(
                f"- **[RETRACTION]** `{notice.get('type')}` ({notice.get('label')}) | DOI: `{notice.get('doi')}` | Date: {notice.get('updated_date') or 'N/A'}"
            )
        for notice in cr.get("correction_notices") or []:
            lines.append(
                f"- **[CORRECTION]** `{notice.get('type')}` ({notice.get('label')}) | DOI: `{notice.get('doi')}` | Date: {notice.get('updated_date') or 'N/A'}"
            )
        lines.append("")

    flagged = graph.get("flagged_citing_works") or []
    lines.append(f"## Flagged Citing Works (Replications / Critiques / Retractions / Surveys) ({len(flagged)})")
    lines.append("")
    if flagged:
        lines.append("| Year | Citations | Flags | Title | DOI |")
        lines.append("|---:|---:|---|---|---|")
        for w in flagged:
            title_clean = str(w.get("title") or "").replace("|", "\\|")
            lines.append(
                f"| {w.get('publication_year') or ''} | {w.get('cited_by_count', 0)} | `{', '.join(w.get('flags') or [])}` | {title_clean} | `{w.get('doi') or ''}` |"
            )
    else:
        lines.append("_No citing works in the sampled window matched replication/critique/retraction/survey flags._")
    lines.append("")

    backward = graph.get("backward_references") or []
    lines.append(f"## Backward Citations — Top Foundational References ({len(backward)})")
    lines.append("")
    if backward:
        lines.append("| Year | Citations | Title | Venue | DOI |")
        lines.append("|---:|---:|---|---|---|")
        for w in backward:
            title_clean = str(w.get("title") or "").replace("|", "\\|")
            venue_clean = str(w.get("venue") or "").replace("|", "\\|")
            lines.append(
                f"| {w.get('publication_year') or ''} | {w.get('cited_by_count', 0)} | {title_clean} | {venue_clean} | `{w.get('doi') or ''}` |"
            )
    else:
        lines.append("_No backward references returned._")
    lines.append("")

    for section_title, key in [
        ("Forward Citations — Top Cited", "forward_top_cited"),
        ("Forward Citations — Most Recent", "forward_most_recent"),
    ]:
        items = graph.get(key) or []
        lines.append(f"## {section_title} ({len(items)})")
        lines.append("")
        if items:
            lines.append("| Date | Citations | Flags | Title | DOI |")
            lines.append("|---|---:|---|---|---|")
            for w in items:
                title_clean = str(w.get("title") or "").replace("|", "\\|")
                flag_str = ", ".join(w.get("flags") or [])
                lines.append(
                    f"| {w.get('publication_date') or w.get('publication_year') or ''} | {w.get('cited_by_count', 0)} | {flag_str} | {title_clean} | `{w.get('doi') or ''}` |"
                )
        else:
            lines.append("_No citing works returned._")
        lines.append("")

    return "\n".join(lines)


def run_snowball(
    identifier: str,
    output_dir: Path,
    max_backward: int = 20,
    max_forward: int = 25,
    proxy: str | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fetcher = RawFetcher(output_dir / "raw", proxy=proxy)

    raw_seed, resolved_kind, warnings = resolve_seed_paper(fetcher, identifier)
    if not raw_seed:
        manifest_path = output_dir / "raw-manifest.json"
        manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
        return {
            "ok": False,
            "error": f"Failed to resolve seed paper: {identifier}",
            "warnings": warnings,
            "output_dir": str(output_dir),
            "raw_manifest_path": str(manifest_path),
        }

    seed_summary = summarize_openalex_work(raw_seed)
    crossref = check_crossref_retraction(fetcher, seed_summary.get("doi"))
    if crossref.get("is_retracted"):
        seed_summary["is_retracted"] = True
    if crossref.get("error"):
        warnings.append(f"Crossref check warning: {crossref['error']}")

    referenced_works = raw_seed.get("referenced_works") or []
    seed_summary["referenced_works_count"] = len(referenced_works)
    backward = fetch_backward_citations(fetcher, referenced_works, max_backward=max_backward)
    forward_top, forward_recent, flagged = fetch_forward_citations(
        fetcher, seed_summary.get("openalex_id") or "", max_forward=max_forward
    )

    graph = {
        "generated_at": utc_now_iso(),
        "input_id": identifier,
        "resolved_kind": resolved_kind,
        "seed": seed_summary,
        "crossref": crossref,
        "backward_references": backward,
        "forward_top_cited": forward_top,
        "forward_most_recent": forward_recent,
        "flagged_citing_works": flagged,
        "warnings": warnings,
        "receipts": fetcher.receipts,
    }

    manifest_path = output_dir / "raw-manifest.json"
    graph_path = output_dir / "citation-graph.json"
    report_path = output_dir / "snowball-report.md"

    manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    graph_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path.write_text(render_markdown_report(graph), encoding="utf-8")

    return {
        "ok": True,
        "input_id": identifier,
        "resolved_kind": resolved_kind,
        "seed_openalex_id": seed_summary.get("openalex_id"),
        "seed_doi": seed_summary.get("doi"),
        "seed_title": seed_summary.get("title"),
        "seed_year": seed_summary.get("publication_year"),
        "seed_cited_by_count": seed_summary.get("cited_by_count"),
        "is_retracted": seed_summary.get("is_retracted"),
        "retraction_notice_count": len(crossref.get("retraction_notices") or []),
        "correction_notice_count": len(crossref.get("correction_notices") or []),
        "oa_pdf_url": seed_summary.get("oa_pdf_url"),
        "backward_count": len(backward),
        # The cap is what was fetched, not what exists. Reporting only the cap let a
        # `--max-backward 5` look like "this paper has 5 references" when the seed actually
        # declares referenced_works_count = 55.
        "backward_fetched_count": len(backward),
        "backward_max_requested": max_backward,
        "seed_referenced_works_count": seed_summary.get("referenced_works_count"),
        "backward_truncated": bool(
            isinstance(seed_summary.get("referenced_works_count"), int)
            and seed_summary.get("referenced_works_count") > len(backward)),
        "forward_top_count": len(forward_top),
        "forward_recent_count": len(forward_recent),
        "flagged_count": len(flagged),
        "output_dir": str(output_dir),
        "citation_graph_path": str(graph_path),
        "report_path": str(report_path),
        "raw_manifest_path": str(manifest_path),
        "warnings": warnings,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Academic citation graph snowballing and retraction checker.")
    p.add_argument("--id", required=True, dest="identifier", help="DOI, arXiv:ID, OpenAlex ID (W...), or title query")
    p.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p.add_argument("--max-backward", type=int, default=20, help="Max foundational backward references (default: 20)")
    p.add_argument("--max-forward", type=int, default=25, help="Max forward citing works per sort (default: 25)")
    p.add_argument("--proxy", default=None, help="Optional HTTP/HTTPS proxy URL")
    return p


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    # Optional, like the other engines: the summary is printed anyway, so a quick lookup
    # should not be forced to create a directory first.
    if not args.output_dir:
        import tempfile as _tempfile
        args.output_dir = _tempfile.mkdtemp(prefix="snowball-")
    summary = run_snowball(
        identifier=args.identifier,
        output_dir=Path(args.output_dir),
        max_backward=args.max_backward,
        max_forward=args.max_forward,
        proxy=args.proxy,
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
