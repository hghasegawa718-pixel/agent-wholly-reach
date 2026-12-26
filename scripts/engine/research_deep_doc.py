#!/usr/bin/env python3
"""Deep Document & Structured Table Extractor (deep-research-loop 3.0.0).

Handles local files or URLs:
- HTML: section-anchored Markdown, extracts every <table> to tables/table_NNN.csv + tables.json,
  extracts outbound PDF/CSV/XLS/DOI links.
- CSV / TSV / JSON: inspects schema, row count, column stats (min/max/nulls/sample values),
  supports --query row filtering.
- PDF: tries pypdf -> fitz (PyMuPDF) -> pdfplumber -> pdftotext in order, building page-indexed
  pages.jsonl ({page, text}); if unavailable, still saves raw PDF + SHA-256 and reports
  pdf_extractor: "unavailable" cleanly.
- --query REGEX: pinpoints exact locators (p.14, Section 3.2, Table 2 Row 5, Row 7) + snippets.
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
import csv
from datetime import datetime, timezone
import gzip
import hashlib
from html.parser import HTMLParser
import http.client
import io
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener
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
    return cleaned[:120] or "document.bin"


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


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _load_input_bytes(
    input_spec: str,
    *,
    output_dir: Path,
    proxy: str | None = None,
    timeout: int = 30,
) -> dict[str, Any]:
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    fetched_at = _utc_now()

    if input_spec.startswith(("http://", "https://")):
        parsed = urlparse(input_spec)
        base_name = Path(parsed.path).name or "downloaded_doc"
        opener = build_http_opener(proxy)
        last_exc: Exception | None = None
        for attempt in range(3):
            req = Request(
                input_spec,
                headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "*/*", "Accept-Encoding": "gzip, deflate"},
            )
            try:
                with opener.open(req, timeout=timeout) as resp:
                    status = getattr(resp, "status", None) or resp.getcode() or 200
                    final_url = resp.geturl() if hasattr(resp, "geturl") else input_spec
                    content_type = resp.headers.get("Content-Type", "") if getattr(resp, "headers", None) else ""
                    enc = resp.headers.get("Content-Encoding", "") if getattr(resp, "headers", None) else ""
                    data = _decode_compressed(resp.read(), enc)
                raw_path = raw_dir / _safe_filename(base_name)
                raw_path.write_bytes(data)
                return {
                    "ok": True,
                    "source_type": "url",
                    "source": input_spec,
                    "final_url": final_url,
                    "status": int(status),
                    "content_type": content_type,
                    "filename": base_name,
                    "bytes": len(data),
                    "sha256": _sha256_bytes(data),
                    "raw_path": str(raw_path),
                    "fetched_at": fetched_at,
                    "error": None,
                    "data": data,
                }
            except HTTPError as exc:
                last_exc = exc
                if exc.code in (502, 503, 504) and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
            except (URLError, ssl.SSLError, TimeoutError, ConnectionError, http.client.HTTPException, OSError) as exc:
                last_exc = exc
                if attempt < 2:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                break
        return {
            "ok": False,
            "source_type": "url",
            "source": input_spec,
            "final_url": input_spec,
            "status": int(last_exc.code) if isinstance(last_exc, HTTPError) else 0,
            "content_type": "",
            "filename": base_name,
            "bytes": 0,
            "sha256": "",
            "raw_path": "",
            "fetched_at": fetched_at,
            "error": str(last_exc),
            "data": b"",
        }

    local_path = Path(input_spec)
    if not local_path.exists() or not local_path.is_file():
        return {
            "ok": False,
            "source_type": "file",
            "source": str(local_path),
            "final_url": "",
            "status": 0,
            "content_type": "",
            "filename": local_path.name,
            "bytes": 0,
            "sha256": "",
            "raw_path": "",
            "fetched_at": fetched_at,
            "error": f"Local file not found: {local_path}",
            "data": b"",
        }
    data = local_path.read_bytes()
    raw_path = raw_dir / _safe_filename(local_path.name)
    raw_path.write_bytes(data)
    return {
        "ok": True,
        "source_type": "file",
        "source": str(local_path.resolve()),
        "final_url": "",
        "status": 200,
        "content_type": "",
        "filename": local_path.name,
        "bytes": len(data),
        "sha256": _sha256_bytes(data),
        "raw_path": str(raw_path),
        "fetched_at": fetched_at,
        "error": None,
        "data": data,
    }


def detect_doc_type(filename: str, content_type: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    ct = (content_type or "").lower()
    head = data[:1024]

    if head.startswith(b"%PDF-") or ext == ".pdf" or "application/pdf" in ct:
        return "pdf"
    if ext == ".csv" or "text/csv" in ct:
        return "csv"
    if ext == ".tsv" or "text/tab-separated-values" in ct:
        return "tsv"
    if ext == ".json" or "application/json" in ct:
        return "json"
    if ext in (".html", ".htm", ".xhtml") or "text/html" in ct or "application/xhtml" in ct:
        return "html"
    head_str = head.decode("utf-8", errors="ignore").lstrip()
    if head_str.startswith(("<!DOCTYPE html", "<!doctype html", "<html", "<HTML")):
        return "html"
    if head_str.startswith(("{", "[")):
        try:
            json.loads(data.decode("utf-8-sig", errors="strict"))
            return "json"
        except Exception:
            pass
    return "text"


def _make_snippet(text: str, match: re.Match[str], window: int = 90) -> str:
    start = max(0, match.start() - window)
    end = min(len(text), match.end() + window)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return prefix + _normalize_ws(text[start:end]) + suffix


# ---------------------------------------------------------------------------
# HTML Extractor
# ---------------------------------------------------------------------------
class _DeepHTMLParser(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "template"}
    HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
    BLOCK_TAGS = {"p", "li", "blockquote", "pre", "div", "article", "section"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self._skip_depth = 0
        self._in_title = False
        self.title = ""

        self.sections: list[dict[str, Any]] = []
        self._current_section: dict[str, Any] = {
            "section_id": "Section 0",
            "level": 0,
            "heading": "Document Intro",
            "anchor": "",
            "blocks": [],
        }
        self._heading_level: int | None = None
        self._heading_anchor: str = ""
        self._heading_buf: list[str] = []
        self._block_buf: list[str] = []

        # Tables
        self.tables: list[dict[str, Any]] = []
        self._table_depth = 0
        self._cur_table: dict[str, Any] | None = None
        self._in_row = False
        self._cur_row: list[str] = []
        self._cur_row_is_header = False
        self._in_cell = False
        self._cell_colspan = 1
        self._cell_buf: list[str] = []

        # Outbound links
        self.links: list[dict[str, str]] = []
        self._seen_links: set[str] = set()

    def _flush_block(self) -> None:
        text = _normalize_ws("".join(self._block_buf))
        self._block_buf.clear()
        if text:
            self._current_section["blocks"].append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if tag == "title":
            self._in_title = True
            return

        if tag == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                resolved = urljoin(self.base_url, href) if self.base_url else href
                if resolved not in self._seen_links:
                    self._seen_links.add(resolved)
                    self.links.append({"href": resolved, "title": attr_map.get("title", "")})

        if tag in self.HEADING_TAGS and self._table_depth == 0:
            self._flush_block()
            self._heading_level = int(tag[1])
            self._heading_anchor = attr_map.get("id", "")
            self._heading_buf.clear()
            return

        if tag == "table":
            self._flush_block()
            self._table_depth += 1
            if self._table_depth == 1:
                self._cur_table = {
                    "table_index": len(self.tables) + 1,
                    "section": self._current_section["heading"],
                    "headers": [],
                    "rows": [],
                }
            return

        if self._table_depth == 1:
            if tag == "tr":
                self._in_row = True
                self._cur_row = []
                self._cur_row_is_header = False
            elif tag in ("th", "td") and self._in_row:
                self._in_cell = True
                if tag == "th":
                    self._cur_row_is_header = True
                try:
                    self._cell_colspan = max(1, min(int(attr_map.get("colspan", "1")), 20))
                except ValueError:
                    self._cell_colspan = 1
                self._cell_buf.clear()
            return

        if tag in self.BLOCK_TAGS:
            self._flush_block()

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if tag == "title":
            self._in_title = False
            return

        if tag in self.HEADING_TAGS and self._heading_level is not None and self._table_depth == 0:
            heading_text = _normalize_ws("".join(self._heading_buf))
            self._heading_buf.clear()
            lvl = self._heading_level
            self._heading_level = None
            if heading_text:
                if self._current_section["blocks"] or self._current_section["level"] > 0:
                    self.sections.append(self._current_section)
                sec_num = len(self.sections) + 1
                self._current_section = {
                    "section_id": f"Section {sec_num}",
                    "level": lvl,
                    "heading": heading_text,
                    "anchor": self._heading_anchor,
                    "blocks": [],
                }
            return

        if tag == "table" and self._table_depth > 0:
            if self._table_depth == 1 and self._cur_table is not None:
                if not self._cur_table["headers"] and self._cur_table["rows"]:
                    self._cur_table["headers"] = self._cur_table["rows"].pop(0)
                self.tables.append(self._cur_table)
                self._cur_table = None
            self._table_depth -= 1
            return

        if self._table_depth == 1:
            if tag in ("th", "td") and self._in_cell:
                cell_text = _normalize_ws("".join(self._cell_buf))
                self._cell_buf.clear()
                self._cur_row.append(cell_text)
                for _ in range(self._cell_colspan - 1):
                    self._cur_row.append("")
                self._in_cell = False
            elif tag == "tr" and self._in_row:
                if any(c for c in self._cur_row) and self._cur_table is not None:
                    if self._cur_row_is_header and not self._cur_table["headers"]:
                        self._cur_table["headers"] = list(self._cur_row)
                    else:
                        self._cur_table["rows"].append(list(self._cur_row))
                self._in_row = False
            return

        if tag in self.BLOCK_TAGS:
            self._flush_block()

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title += data
            return
        if self._in_cell:
            self._cell_buf.append(data)
            return
        if self._heading_level is not None:
            self._heading_buf.append(data)
            return
        if self._table_depth == 0:
            self._block_buf.append(data)

    def finalize(self) -> None:
        self._flush_block()
        if self._current_section["blocks"] or self._current_section["level"] > 0:
            self.sections.append(self._current_section)


def _classify_outbound_links(links: list[dict[str, str]]) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = {"pdf": [], "csv_tsv": [], "excel": [], "doi": []}
    for item in links:
        u = item["href"]
        low = u.lower()
        path_low = urlparse(low).path
        if path_low.endswith(".pdf") or ".pdf?" in low:
            buckets["pdf"].append(u)
        if path_low.endswith((".csv", ".tsv")):
            buckets["csv_tsv"].append(u)
        if path_low.endswith((".xls", ".xlsx")):
            buckets["excel"].append(u)
        if "doi.org/" in low or re.search(r"/10\.\d{4,9}/", u):
            buckets["doi"].append(u)
    return buckets


def process_html(
    data: bytes,
    *,
    base_url: str,
    output_dir: Path,
    query_re: re.Pattern[str] | None,
) -> dict[str, Any]:
    html_text = data.decode("utf-8", errors="replace")
    parser = _DeepHTMLParser(base_url=base_url)
    parser.feed(html_text)
    parser.finalize()

    # Write section-anchored Markdown
    md_parts = []
    if parser.title.strip():
        md_parts.append(f"# {_normalize_ws(parser.title)}\n")
    for sec in parser.sections:
        lvl = max(2, min(sec["level"] or 2, 6))
        anchor_note = f" <!-- #{sec['anchor']} -->" if sec["anchor"] else ""
        md_parts.append(f"{'#' * lvl} {sec['heading']}{anchor_note}\n")
        for blk in sec["blocks"]:
            md_parts.append(blk + "\n")
    doc_md_path = output_dir / "document.md"
    _write_text(doc_md_path, "\n".join(md_parts))

    # Write tables
    tables_dir = output_dir / "tables"
    tables_meta = []
    if parser.tables:
        tables_dir.mkdir(parents=True, exist_ok=True)
    for tbl in parser.tables:
        t_idx = tbl["table_index"]
        csv_path = tables_dir / f"table_{t_idx:03d}.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            if tbl["headers"]:
                writer.writerow(tbl["headers"])
            for row in tbl["rows"]:
                writer.writerow(row)
        tables_meta.append(
            {
                "table_index": t_idx,
                "section": tbl["section"],
                "headers": tbl["headers"],
                "row_count": len(tbl["rows"]),
                "rows": tbl["rows"],
                "csv_path": str(csv_path),
            }
        )
    _write_json(output_dir / "tables.json", tables_meta)

    # Optional independent table cross-check via pandas.read_html (env-gated).
    if os.environ.get("DRL_PANDAS_TABLES", "").lower() in ("1", "true", "yes"):
        pd_tables = pandas_html_tables(data)
        if pd_tables.get("table_count", 0):
            _write_json(output_dir / "tables_pandas.json", pd_tables)

    outbound = _classify_outbound_links(parser.links)

    # Query matching across sections & tables
    matches: list[dict[str, Any]] = []
    if query_re is not None:
        for sec in parser.sections:
            sec_label = f"{sec['section_id']} ({sec['heading']})"
            sec_text = "\n".join(sec["blocks"])
            for m in query_re.finditer(sec_text):
                matches.append(
                    {
                        "locator": sec_label,
                        "match": m.group(0),
                        "snippet": _make_snippet(sec_text, m),
                    }
                )
        for tbl in parser.tables:
            t_idx = tbl["table_index"]
            for r_idx, row in enumerate(tbl["rows"], 1):
                row_text = " | ".join(row)
                m = query_re.search(row_text)
                if m:
                    matches.append(
                        {
                            "locator": f"Table {t_idx} Row {r_idx}",
                            "match": m.group(0),
                            "snippet": _make_snippet(row_text, m),
                        }
                    )

    return {
        "doc_type": "html",
        "title": _normalize_ws(parser.title),
        "section_count": len(parser.sections),
        "sections": [
            {
                "section_id": s["section_id"],
                "level": s["level"],
                "heading": s["heading"],
                "anchor": s["anchor"],
                "char_count": sum(len(b) for b in s["blocks"]),
            }
            for s in parser.sections
        ],
        "table_count": len(tables_meta),
        "tables_json": str(output_dir / "tables.json"),
        "document_md": str(doc_md_path),
        "outbound_link_count": len(parser.links),
        "outbound_primary_links": outbound,
        "matches": matches,
    }


# ---------------------------------------------------------------------------
# Tabular (CSV / TSV / JSON) Extractor
# ---------------------------------------------------------------------------
def _try_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _compute_column_stats(rows: list[dict[str, Any]], columns: list[str]) -> list[dict[str, Any]]:
    stats = []
    for col in columns:
        non_null = 0
        null_cnt = 0
        nums: list[float] = []
        samples: list[Any] = []
        seen_samples: set[str] = set()
        for r in rows:
            val = r.get(col)
            if val is None or (isinstance(val, str) and val.strip() == ""):
                null_cnt += 1
                continue
            non_null += 1
            fval = _try_float(val)
            if fval is not None:
                nums.append(fval)
            sval = str(val)
            if sval not in seen_samples and len(samples) < 5:
                seen_samples.add(sval)
                samples.append(val)
        stats.append(
            {
                "column": col,
                "non_null_count": non_null,
                "null_count": null_cnt,
                "numeric_count": len(nums),
                "min": min(nums) if nums else None,
                "max": max(nums) if nums else None,
                "sample_values": samples,
            }
        )
    return stats


def process_tabular(
    data: bytes,
    *,
    doc_type: str,
    output_dir: Path,
    query_re: re.Pattern[str] | None,
) -> dict[str, Any]:
    text = data.decode("utf-8-sig", errors="replace")
    rows: list[dict[str, Any]] = []
    columns: list[str] = []
    json_structure: dict[str, Any] | None = None

    if doc_type in ("csv", "tsv"):
        delimiter = "\t" if doc_type == "tsv" else ","
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        columns = list(reader.fieldnames or [])
        for r in reader:
            rows.append(dict(r))
    else:
        parsed = json.loads(text)
        if isinstance(parsed, list) and all(isinstance(x, dict) for x in parsed):
            rows = parsed
        elif isinstance(parsed, dict):
            list_key = next(
                (k for k, v in parsed.items() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)),
                None,
            )
            if list_key is not None:
                rows = parsed[list_key]
                json_structure = {"root_type": "object", "records_key": list_key, "top_keys": list(parsed.keys())}
            else:
                rows = [parsed]
                json_structure = {"root_type": "object", "top_keys": list(parsed.keys())}
        else:
            json_structure = {"root_type": type(parsed).__name__}

        col_seen: set[str] = set()
        for r in rows:
            for k in r.keys():
                if k not in col_seen:
                    col_seen.add(k)
                    columns.append(k)

    col_stats = _compute_column_stats(rows, columns)
    matches: list[dict[str, Any]] = []
    filtered_rows: list[dict[str, Any]] = []
    if query_re is not None:
        for idx, r in enumerate(rows, 1):
            row_str = " | ".join(f"{k}={r.get(k, '')}" for k in columns)
            m = query_re.search(row_str)
            if m:
                filtered_rows.append({"row": idx, "data": r})
                matches.append(
                    {
                        "locator": f"Row {idx}",
                        "match": m.group(0),
                        "snippet": _make_snippet(row_str, m),
                    }
                )
        _write_json(output_dir / "filtered_rows.json", filtered_rows)

    return {
        "doc_type": doc_type,
        "row_count": len(rows),
        "column_count": len(columns),
        "columns": col_stats,
        "json_structure": json_structure,
        "filtered_row_count": len(filtered_rows) if query_re is not None else None,
        "matches": matches,
    }


# ---------------------------------------------------------------------------
# Optional structured-table / cross-format helpers (env-gated, fail-open)
# ---------------------------------------------------------------------------
def pdfplumber_tables(raw_pdf_path: Path, max_pages: int, output_dir: Path) -> dict[str, Any]:
    """Extract PDF tables page-by-page via pdfplumber, independent of the text
    extractor that won.  Env-gated (DRL_PDF_TABLES=1); never raises."""
    out: dict[str, Any] = {"table_pages": 0, "table_count": 0, "tables_json": ""}
    try:
        import pdfplumber  # type: ignore
        per_page: list[dict[str, Any]] = []
        total = 0
        with pdfplumber.open(str(raw_pdf_path)) as pdf:
            for idx, page in enumerate(pdf.pages[:max_pages], 1):
                tbls = page.extract_tables() or []
                if tbls:
                    total += len(tbls)
                    per_page.append({"page": idx, "tables": tbls})
        if per_page:
            p = output_dir / "pdf_tables.json"
            _write_json(p, per_page)
            out = {"table_pages": len(per_page), "table_count": total, "tables_json": str(p)}
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def markitdown_view(raw_path: Path, output_dir: Path) -> dict[str, Any]:
    """Unified Markdown view via markitdown (MIT), env-gated (DRL_MARKITDOWN=1).
    Complements structured receipts; never replaces them.  Never raises."""
    out: dict[str, Any] = {"chars": 0, "markdown": ""}
    try:
        # Prefer the skill's isolated MarkItDown runtime (DRL own, then sibling fallback) when present.
        for _base in (_SKILL_ROOT, _SKILL_ROOT.parent / "deep-research-loop",
                      Path.home() / ".codex" / "skills" / "deep-research-loop"):
            _sp = _base / "vendor" / "runtime" / "markitdown" / "Lib" / "site-packages"
            if (_sp / "markitdown").is_dir() and str(_sp) not in sys.path:
                sys.path.append(str(_sp))
                break
        from markitdown import MarkItDown  # type: ignore
        result = MarkItDown(enable_plugins=False).convert_local(str(raw_path))
        text = str(result.text_content or "")
        if text:
            p = output_dir / "document.markitdown.md"
            _write_text(p, text)
            out = {"chars": len(text), "markdown": str(p)}
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def pandas_html_tables(data: bytes) -> dict[str, Any]:
    """Cross-check HTML <table>s via pandas.read_html (env-gated DRL_PANDAS_TABLES=1).

    Independent second parser: the built-in HTMLParser sees all <table> tags,
    pandas normalizes rows/columns.  Div-layout tables are invisible to both —
    by design.  Never raises.
    """
    out: dict[str, Any] = {"table_count": 0, "tables": []}
    try:
        import pandas as pd
        from io import BytesIO
        frames = pd.read_html(BytesIO(data))
        rows = [{
            "headers": [str(c) for c in df.columns],
            "rows": df.astype(str).where(df.notna(), "").values.tolist(),
        } for df in frames]
        out = {"table_count": len(rows), "tables": rows}
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


# ---------------------------------------------------------------------------
# PDF Extractor (optional libs in order: pypdf -> fitz -> pdfplumber -> pdftotext)
# ---------------------------------------------------------------------------
def _extract_pdf_pages(raw_pdf_path: Path, max_pages: int) -> tuple[str, list[dict[str, Any]]]:
    # 1. pypdf
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(raw_pdf_path))
        pages = []
        for idx, page in enumerate(reader.pages[:max_pages], 1):
            pages.append({"page": idx, "text": page.extract_text() or ""})
        return "pypdf", pages
    except Exception:
        pass

    # 2. fitz (PyMuPDF)
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(raw_pdf_path))
        pages = []
        try:
            for idx in range(min(len(doc), max_pages)):
                pages.append({"page": idx + 1, "text": doc[idx].get_text("text") or ""})
        finally:
            doc.close()
        return "fitz", pages
    except Exception:
        pass

    # 3. pdfplumber
    try:
        import pdfplumber  # type: ignore

        pages = []
        with pdfplumber.open(str(raw_pdf_path)) as pdf:
            for idx, page in enumerate(pdf.pages[:max_pages], 1):
                pages.append({"page": idx, "text": page.extract_text() or ""})
        return "pdfplumber", pages
    except Exception:
        pass

    # 4. pdftotext CLI
    pdftotext_bin = shutil.which("pdftotext")
    if pdftotext_bin:
        try:
            proc = subprocess.run(
                [pdftotext_bin, "-l", str(max_pages), str(raw_pdf_path), "-"],
                capture_output=True,
                check=True,
                timeout=60,
            )
            raw_text = proc.stdout.decode("utf-8", errors="replace")
            chunks = raw_text.split("\x0c")
            if chunks and not chunks[-1].strip():
                chunks = chunks[:-1]
            pages = [{"page": idx, "text": chunk} for idx, chunk in enumerate(chunks[:max_pages], 1)]
            return "pdftotext", pages
        except Exception:
            pass

    return "unavailable", []


def process_pdf(
    raw_pdf_path: Path,
    *,
    output_dir: Path,
    max_pages: int,
    query_re: re.Pattern[str] | None,
) -> dict[str, Any]:
    extractor, pages = _extract_pdf_pages(raw_pdf_path, max_pages=max_pages)
    pages_jsonl = output_dir / "pages.jsonl"
    if pages:
        with pages_jsonl.open("w", encoding="utf-8") as fh:
            for p in pages:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")

    matches: list[dict[str, Any]] = []
    if query_re is not None:
        for p in pages:
            for m in query_re.finditer(p["text"]):
                matches.append(
                    {
                        "locator": f"p.{p['page']}",
                        "match": m.group(0),
                        "snippet": _make_snippet(p["text"], m),
                    }
                )

    detail: dict[str, Any] = {
        "doc_type": "pdf",
        "pdf_extractor": extractor,
        "page_count": len(pages),
        "pages_jsonl": str(pages_jsonl) if pages else "",
        "total_chars": sum(len(p["text"]) for p in pages),
        "matches": matches,
    }
    # Optional structured PDF tables (pdfplumber) — independent of whichever
    # text extractor won, so table data is never lost to a pypdf/fitz shortcut.
    if os.environ.get("DRL_PDF_TABLES", "").lower() in ("1", "true", "yes"):
        detail["pdf_tables"] = pdfplumber_tables(raw_pdf_path, max_pages, output_dir)
    if os.environ.get("DRL_MARKITDOWN", "").lower() in ("1", "true", "yes"):
        detail["markitdown"] = markitdown_view(raw_pdf_path, output_dir)
    return detail


def process_plain_text(
    data: bytes,
    *,
    output_dir: Path,
    query_re: re.Pattern[str] | None,
) -> dict[str, Any]:
    text = data.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    matches: list[dict[str, Any]] = []
    if query_re is not None:
        for idx, line in enumerate(lines, 1):
            m = query_re.search(line)
            if m:
                matches.append(
                    {
                        "locator": f"Line {idx}",
                        "match": m.group(0),
                        "snippet": _make_snippet(line, m),
                    }
                )
    return {
        "doc_type": "text",
        "line_count": len(lines),
        "char_count": len(text),
        "matches": matches,
    }


def _render_doc_summary_md(index: dict[str, Any]) -> str:
    lines = [
        f"# Deep Document Extraction Summary (`{index['filename']}`)",
        "",
        f"- Source: `{index['source']}`",
        f"- Type: `{index['doc_type']}` | Bytes: `{index['bytes']}` | SHA-256: `{index['sha256']}`",
    ]
    if index["doc_type"] == "html":
        lines.append(
            f"- Sections: **{index['section_count']}** | Tables: **{index['table_count']}** | "
            f"Outbound Links: **{index['outbound_link_count']}**"
        )
        prim = index.get("outbound_primary_links") or {}
        lines.append(
            f"- Primary Outbound Links: PDF={len(prim.get('pdf', []))}, "
            f"CSV/TSV={len(prim.get('csv_tsv', []))}, Excel={len(prim.get('excel', []))}, DOI={len(prim.get('doi', []))}"
        )
    elif index["doc_type"] in ("csv", "tsv", "json"):
        lines.append(f"- Rows: **{index['row_count']}** | Columns: **{index['column_count']}**")
        lines.append("")
        lines.append("## Column Schema")
        for c in index.get("columns", []):
            lines.append(
                f"- `{c['column']}`: non-null={c['non_null_count']}, nulls={c['null_count']}, "
                f"min={c['min']}, max={c['max']}, samples={c['sample_values'][:3]}"
            )
    elif index["doc_type"] == "pdf":
        lines.append(
            f"- PDF Extractor: `{index['pdf_extractor']}` | Pages Extracted: **{index['page_count']}** | "
            f"Chars: **{index['total_chars']}**"
        )

    matches = index.get("matches") or []
    if index.get("query"):
        lines.append("")
        lines.append(f"## Query Matches (`{index['query']}` — {len(matches)} hits)")
        for m in matches[:50]:
            lines.append(f"- **{m['locator']}**: {m['snippet']}")

    return "\n".join(lines) + "\n"


def run_deep_doc(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    loaded = _load_input_bytes(args.input, output_dir=output_dir, proxy=args.proxy, timeout=args.timeout)
    receipt = {k: v for k, v in loaded.items() if k != "data"}
    _write_json(output_dir / "receipts.json", [receipt])

    if not loaded["ok"]:
        summary = {
            "ok": False,
            "input": args.input,
            "error": loaded["error"],
            "output_dir": str(output_dir),
            "receipts_path": str(output_dir / "receipts.json"),
        }
        _write_json(output_dir / "doc-index.json", summary)
        return summary

    query_re = None
    if args.query:
        try:
            query_re = re.compile(args.query, re.IGNORECASE)
        except re.error as exc:
            summary = {
                "ok": False,
                "input": args.input,
                "error": f"Invalid regex --query: {exc}",
                "output_dir": str(output_dir),
            }
            _write_json(output_dir / "doc-index.json", summary)
            return summary

    doc_type = detect_doc_type(loaded["filename"], loaded["content_type"], loaded["data"])
    if doc_type == "html":
        detail = process_html(
            loaded["data"],
            base_url=loaded["final_url"] or (args.input if args.input.startswith(("http://", "https://")) else ""),
            output_dir=output_dir,
            query_re=query_re,
        )
    elif doc_type in ("csv", "tsv", "json"):
        detail = process_tabular(loaded["data"], doc_type=doc_type, output_dir=output_dir, query_re=query_re)
    elif doc_type == "pdf":
        detail = process_pdf(
            Path(loaded["raw_path"]),
            output_dir=output_dir,
            max_pages=max(1, args.max_pages),
            query_re=query_re,
        )
    else:
        detail = process_plain_text(loaded["data"], output_dir=output_dir, query_re=query_re)

    # Optional unified Markdown view for HTML/other docs (PDF already handled in
    # process_pdf).  Env-gated so the default path stays dependency-free.
    if ("markitdown" not in detail
            and os.environ.get("DRL_MARKITDOWN", "").lower() in ("1", "true", "yes")
            and loaded.get("raw_path")):
        detail["markitdown"] = markitdown_view(Path(loaded["raw_path"]), output_dir)

    index_obj = {
        "ok": True,
        "source": loaded["source"],
        "source_type": loaded["source_type"],
        "filename": loaded["filename"],
        "bytes": loaded["bytes"],
        "sha256": loaded["sha256"],
        "raw_path": loaded["raw_path"],
        "query": args.query,
        **detail,
        "match_count": len(detail.get("matches", [])),
    }

    _write_json(output_dir / "doc-index.json", index_obj)
    _write_text(output_dir / "doc-summary.md", _render_doc_summary_md(index_obj))

    summary_out: dict[str, Any] = {
        "ok": True,
        "doc_type": doc_type,
        "filename": loaded["filename"],
        "bytes": loaded["bytes"],
        "sha256": loaded["sha256"],
        "match_count": index_obj["match_count"],
        "doc_index_json": str(output_dir / "doc-index.json"),
        "doc_summary_md": str(output_dir / "doc-summary.md"),
    }
    if doc_type == "html":
        summary_out["section_count"] = detail["section_count"]
        summary_out["table_count"] = detail["table_count"]
        summary_out["outbound_link_count"] = detail["outbound_link_count"]
    elif doc_type in ("csv", "tsv", "json"):
        summary_out["row_count"] = detail["row_count"]
        summary_out["column_count"] = detail["column_count"]
    elif doc_type == "pdf":
        summary_out["pdf_extractor"] = detail["pdf_extractor"]
        summary_out["page_count"] = detail["page_count"]
    return summary_out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deep document & structured table extractor (HTML, CSV/TSV/JSON, PDF)."
    )
    parser.add_argument("--input", required=True, help="Local file path or HTTP(S) URL.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--query", default=None, help="Optional regex to pinpoint locators & snippets.")
    parser.add_argument("--max-pages", type=int, default=200, help="Max PDF pages to extract.")
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=30)
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    summary = run_deep_doc(args)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
