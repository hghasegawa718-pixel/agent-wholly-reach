#!/usr/bin/env python3
"""Structured Primary Source Connectors for deep-research-loop 3.0.0.

Subcommands (Python 3.10+ stdlib-only, UTF-8 safe, raw bytes + SHA-256 receipts):
1. sec-filings       : SEC EDGAR ticker -> CIK -> submissions + XBRL companyfacts time series
2. github-archaeology: GitHub REST API repo metadata, releases, commits, optional issue search
3. worldbank         : World Bank v2 API macroeconomic indicator time series + Markdown table
4. text-diff         : Clause/paragraph-level diff for local files or URLs (HTML-aware)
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
import difflib
import gzip
import hashlib
import html
import http.client
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SEC_USER_AGENT = "DeepResearchLoop/3.0 (research@example.org)"
DEFAULT_USER_AGENT = "DeepResearchLoop/3.0 (research@example.org)"

CORE_GAAP_METRICS: list[tuple[str, list[str]]] = [
    ("revenue", ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"]),
    ("gross_profit", ["GrossProfit"]),
    ("net_income", ["NetIncomeLoss"]),
    ("rd_expense", ["ResearchAndDevelopmentExpense"]),
    ("operating_income", ["OperatingIncomeLoss"]),
    ("cash_and_equivalents", ["CashAndCashEquivalentsAtCarryingValue"]),
    ("assets", ["Assets"]),
]

CORE_IFRS_METRICS: dict[str, list[str]] = {
    "revenue": ["Revenue", "RevenueFromContractsWithCustomers", "RevenueFromSaleOfGoods"],
    "gross_profit": ["GrossProfit"],
    "net_income": ["ProfitLoss", "ProfitLossAttributableToOwnersOfParent"],
    "rd_expense": ["ResearchAndDevelopmentExpense"],
    "operating_income": ["ProfitLossFromOperatingActivities"],
    "cash_and_equivalents": ["CashAndCashEquivalents"],
    "assets": ["Assets"],
}

DEFAULT_SEC_FORMS = {"10-K", "10-Q", "8-K"}
FOREIGN_SEC_FORMS = {"20-F", "20-F/A", "40-F", "40-F/A", "6-K"}


def _html_unescape(value: str) -> str:
    """Minimal XML/HTML entity unescape (stdlib only, no extra imports at module top)."""
    import html as _html
    return _html.unescape(value)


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
        self.proxy = proxy
        self.opener = build_opener(proxy)
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.receipts: list[dict[str, Any]] = []
        # Optional TLS-fingerprint transport (curl_cffi, MIT): env-gated so the
        # default stdlib path (and its existing tests) stay untouched.  Some
        # first-party endpoints 403/429 plain urllib but pass a browser JA3.
        self.curl_cffi = os.environ.get("DRL_CURL_CFFI", "").lower() in ("1", "true", "yes")
        self.impersonate = os.environ.get("DRL_IMPERSONATE", "chrome")

    def fetch_bytes(
        self,
        url: str,
        name: str,
        headers: dict[str, str] | None = None,
        ext: str = ".json",
    ) -> tuple[int, bytes, dict[str, str], dict[str, Any]]:
        req_headers = {"User-Agent": DEFAULT_USER_AGENT, "Accept-Encoding": "gzip, deflate"}
        if headers:
            req_headers.update(headers)
        status = 0
        raw_bytes = b""
        resp_headers: dict[str, str] = {}
        error_msg: str | None = None
        transport_used = "urllib"
        for attempt in range(self.retries + 1):
            status = 0
            raw_bytes = b""
            resp_headers = {}
            error_msg = None
            # Optional tier 0: curl_cffi browser-TLS impersonation.  Populates
            # the same status/raw_bytes/resp_headers and skips urllib on success.
            if self.curl_cffi and url.startswith(("http://", "https://")):
                try:
                    from curl_cffi import requests as _creq  # type: ignore[import-not-found]
                    kw: dict[str, Any] = {"impersonate": self.impersonate,
                                          "timeout": self.timeout, "headers": req_headers}
                    if self.proxy:
                        kw["proxies"] = {"http": self.proxy, "https": self.proxy}
                    resp = _creq.get(url, **kw)
                    status = int(resp.status_code)
                    raw_bytes = _decode_compressed(resp.content, resp.headers.get("content-encoding", ""))
                    resp_headers = {k.lower(): str(v) for k, v in resp.headers.items()}
                    error_msg = None if status < 400 else f"HTTP {status}"
                    transport_used = "curl_cffi:" + self.impersonate
                    break
                except Exception as exc:
                    error_msg = f"curl_cffi {type(exc).__name__}: {exc}"
                    # fall through to stdlib urllib for this attempt
            req = urllib.request.Request(url, headers=req_headers, method="GET")
            try:
                with self.opener.open(req, timeout=self.timeout) as resp:
                    status = getattr(resp, "status", 200)
                    raw_bytes = resp.read()
                    resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                    raw_bytes = _decode_compressed(raw_bytes, resp_headers.get("content-encoding", ""))
                break
            except urllib.error.HTTPError as exc:
                status = exc.code
                resp_headers = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
                try:
                    raw_bytes = _decode_compressed(exc.read(), resp_headers.get("content-encoding", ""))
                except Exception:
                    raw_bytes = b""
                error_msg = f"HTTP {exc.code}: {exc.reason}"
                if status in (502, 503, 504) and attempt < self.retries:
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
        raw_file = self.raw_dir / f"{safe_name}{ext}"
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
            "transport": transport_used,
        }
        self.receipts.append(receipt)
        return status, raw_bytes, resp_headers, receipt

    def fetch_json(
        self, url: str, name: str, headers: dict[str, str] | None = None
    ) -> tuple[int, Any, dict[str, str], dict[str, Any]]:
        merged = {"Accept": "application/json"}
        if headers:
            merged.update(headers)
        status, raw_bytes, resp_headers, receipt = self.fetch_bytes(url, name, headers=merged, ext=".json")
        parsed: Any = None
        if raw_bytes:
            try:
                parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                parsed = None
        return status, parsed, resp_headers, receipt


# ---------------------------------------------------------------------------
# 1. SEC Filings + XBRL CompanyFacts
# ---------------------------------------------------------------------------


def _pick_xbrl_unit(units_map: dict[str, list[dict[str, Any]]], prefer_usd: bool = True) -> str:
    if prefer_usd and "USD" in units_map:
        return "USD"
    # For IFRS foreign issuers, convenience USD rows often only cover 1 year while the
    # primary reporting currency (e.g. TWD, CNY, EUR, JPY) has full multi-year history.
    best_unit = next(iter(units_map.keys()))
    best_score = (-1, 0)
    for unit_name, rows in units_map.items():
        if not isinstance(rows, list):
            continue
        fy_ends = {
            str(r.get("end") or "")
            for r in rows
            if isinstance(r, dict)
            and str(r.get("form") or "").upper() in ("10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A")
            and str(r.get("fp") or "").upper() == "FY"
        }
        score = (len(fy_ends), 1 if unit_name == "USD" else 0)
        if score > best_score:
            best_score = score
            best_unit = unit_name
    return best_unit


def _period_days(start: Any, end: str) -> int | None:
    if not start or not end:
        return None
    try:
        d0 = dt.date.fromisoformat(str(start)[:10])
        d1 = dt.date.fromisoformat(str(end)[:10])
        return (d1 - d0).days
    except ValueError:
        return None


def _collect_tag_observations(
    units_map: dict[str, list[dict[str, Any]]], prefer_usd: bool
) -> tuple[str, dict[tuple[Any, Any], dict[str, Any]], dict[tuple[Any, Any, Any], dict[str, Any]]]:
    unit_name = _pick_xbrl_unit(units_map, prefer_usd=prefer_usd)
    entries = units_map.get(unit_name) or []
    annual_dedup: dict[tuple[Any, Any], dict[str, Any]] = {}
    quarterly_dedup: dict[tuple[Any, Any, Any], dict[str, Any]] = {}

    for row in entries:
        if not isinstance(row, dict) or row.get("val") is None:
            continue
        form = str(row.get("form") or "").upper()
        fp = str(row.get("fp") or "").upper()
        fy = row.get("fy")
        start = row.get("start")
        end = str(row.get("end") or "")
        filed = str(row.get("filed") or "")
        item = {
            "fy": fy,
            "fp": fp,
            "form": form,
            "start": start,
            "end": end,
            "filed": filed,
            "val": row.get("val"),
            "accn": row.get("accn"),
        }
        if form in ("10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A") and fp == "FY":
            # For duration/flow facts (start present), skip embedded quarterly footnotes (<300d)
            # that SEC filings also tag with form=10-K, fp=FY.
            span_days = _period_days(start, end)
            if span_days is not None and span_days < 300:
                continue
            # Comparative prior-year rows inside a newer 10-K carry the filing's FY (e.g. fy=2026
            # for end=2025-01-26). Normalize period fy to end year when fy overshoots end[:4].
            if isinstance(fy, int) and len(end) >= 4 and end[:4].isdigit():
                end_yr = int(end[:4])
                if fy > end_yr:
                    item["reported_in_fy"] = fy
                    item["fy"] = end_yr
            key = (start or "", end)
            prev = annual_dedup.get(key)
            if prev is None or filed >= str(prev.get("filed") or ""):
                annual_dedup[key] = item
        elif form in ("10-Q", "10-Q/A", "6-K") and fp in ("Q1", "Q2", "Q3", "Q4"):
            span_days = _period_days(start, end)
            if span_days is not None and span_days > 125:
                continue
            # A 10-Q reports the current quarter AND the same quarter of the prior
            # fiscal year as a comparative column.  SEC tags BOTH rows with the
            # filing's fy/fp (e.g. a FY2026 Q3 10-Q tags 2025-06-28 as fy=2026,Q3).
            # Normalize the period fy to the calendar year of `end` so the two
            # quarters no longer collide under one fy/fp label; keep the original
            # filing-year tag in reported_in_fy for provenance.  Without this, a
            # YoY/series analysis sees two conflicting "FY2026 Q3" values.
            if isinstance(fy, int) and len(end) >= 4 and end[:4].isdigit():
                end_yr = int(end[:4])
                if fy != end_yr:
                    item["reported_in_fy"] = fy
                    item["fy"] = end_yr
            key_q = (start or "", end, fp)
            prev = quarterly_dedup.get(key_q)
            if prev is None or filed >= str(prev.get("filed") or ""):
                quarterly_dedup[key_q] = item
    return unit_name, annual_dedup, quarterly_dedup


def _extract_xbrl_series(companyfacts: dict[str, Any]) -> dict[str, Any]:
    facts = companyfacts.get("facts") or {}
    us_gaap = facts.get("us-gaap") or {}
    ifrs_full = facts.get("ifrs-full") or {}
    metrics_out: dict[str, Any] = {}

    for metric_key, candidate_tags in CORE_GAAP_METRICS:
        # Evaluate ALL candidate tags (companies like NVDA switch XBRL tags across years,
        # e.g. RevenueFromContractWithCustomerExcludingAssessedTax -> Revenues) and pick the
        # freshest tag by latest period end date, backfilling older historical years from siblings.
        scored: list[tuple[tuple[str, str, int, int], str, str, str, dict, dict]] = []
        for taxonomy_name, tax_dict, tags_list, prefer_usd in (
            ("us-gaap", us_gaap, candidate_tags, True),
            ("ifrs-full", ifrs_full, CORE_IFRS_METRICS.get(metric_key, []), False),
        ):
            for idx_t, tag in enumerate(tags_list):
                if tag in tax_dict and isinstance(tax_dict[tag], dict):
                    umap = tax_dict[tag].get("units") or {}
                    if not umap:
                        continue
                    unit_name, a_dedup, q_dedup = _collect_tag_observations(umap, prefer_usd=prefer_usd)
                    if not a_dedup and not q_dedup:
                        continue
                    max_a_end = max((x["end"] for x in a_dedup.values()), default="")
                    max_q_end = max((x["end"] for x in q_dedup.values()), default="")
                    score = (max_a_end, max_q_end, len(a_dedup), -idx_t)
                    scored.append((score, tag, taxonomy_name, unit_name, a_dedup, q_dedup))
            if scored:
                break

        if not scored:
            metrics_out[metric_key] = {"tag": None, "taxonomy": None, "unit": None, "annual": [], "quarterly": []}
            continue

        scored.sort(key=lambda x: x[0], reverse=True)
        _, chosen_tag, chosen_taxonomy, unit_name, annual_dedup, quarterly_dedup = scored[0]
        # Backfill older non-overlapping periods from sibling candidate tags using the same unit.
        merged_annual = dict(annual_dedup)
        merged_quarterly = dict(quarterly_dedup)
        existing_a_ends = {x["end"] for x in merged_annual.values()}
        existing_q_ends = {(x["end"], x["fp"]) for x in merged_quarterly.values()}
        for _, _, _, sib_unit, sib_a, sib_q in scored[1:]:
            if sib_unit != unit_name:
                continue
            for k, item in sib_a.items():
                if item["end"] not in existing_a_ends:
                    merged_annual[k] = item
                    existing_a_ends.add(item["end"])
            for k, item in sib_q.items():
                if (item["end"], item["fp"]) not in existing_q_ends:
                    merged_quarterly[k] = item
                    existing_q_ends.add((item["end"], item["fp"]))

        annual_list = sorted(merged_annual.values(), key=lambda x: (x["end"], x["filed"]), reverse=True)[:8]
        quarterly_list = sorted(merged_quarterly.values(), key=lambda x: (x["end"], x["filed"]), reverse=True)[:10]
        metrics_out[metric_key] = {
            "tag": chosen_tag,
            "taxonomy": chosen_taxonomy,
            "unit": unit_name,
            "annual": annual_list,
            "quarterly": quarterly_list,
        }
    return metrics_out


def _render_sec_markdown(summary: dict[str, Any]) -> str:
    lines = [
        f"# SEC Filings & XBRL Summary: {summary['ticker']} ({summary.get('company_name') or 'Unknown'})",
        "",
        f"- **Generated (UTC)**: {summary['generated_at']}",
        f"- **CIK**: `{summary['cik10']}`",
        f"- **Requested Forms**: `{', '.join(summary['requested_forms'])}`",
        f"- **Matched Filings**: {len(summary['filings'])}",
        "",
        "## Recent Filings",
        "",
        "| Form | Filing Date | Report Date | Description | Direct URL |",
        "|---|---|---|---|---|",
    ]
    for f in summary["filings"]:
        desc = str(f.get("description") or "").replace("|", "\\|")
        lines.append(
            f"| {f['form']} | {f['filing_date']} | {f.get('report_date') or ''} | {desc} | [doc]({f['document_url']}) |"
        )

    lines.extend(["", "## Core US-GAAP Annual Time Series", ""])
    for metric_key, mdata in (summary.get("xbrl_metrics") or {}).items():
        lines.append(f"### `{metric_key}` (tag: `{mdata.get('tag') or 'N/A'}`, unit: `{mdata.get('unit') or 'N/A'}`)")
        lines.append("")
        annual = mdata.get("annual") or []
        if annual:
            lines.append("| FY | End Date | Form | Value | Filed |")
            lines.append("|---:|---|---|---:|---|")
            for row in annual:
                val = row["val"]
                val_str = f"{val:,.0f}" if isinstance(val, (int, float)) else str(val)
                lines.append(f"| {row['fy']} | {row['end']} | {row['form']} | {val_str} | {row['filed']} |")
        else:
            lines.append("_No annual XBRL observations extracted._")
        lines.append("")
    return "\n".join(lines)


def _sec_ticker_cache_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".cache")
    return Path(base) / "deep-research-loop" / "cache" / "sec_company_tickers.json"


def _match_ticker_entry(tickers_data: dict[str, Any], target_ticker: str) -> dict[str, Any] | None:
    candidates = {target_ticker, target_ticker.replace(".", "-"), target_ticker.replace("-", ".")}
    for entry in tickers_data.values():
        if isinstance(entry, dict) and str(entry.get("ticker") or "").upper() in candidates:
            return entry
    return None


def _collect_sec_filings(
    recent: dict[str, Any], cik_int: int, allowed_forms: set[str], limit: int
) -> list[dict[str, Any]]:
    filings_out: list[dict[str, Any]] = []
    f_forms = recent.get("form") or []
    f_dates = recent.get("filingDate") or []
    r_dates = recent.get("reportDate") or []
    accns = recent.get("accessionNumber") or []
    p_docs = recent.get("primaryDocument") or []
    p_descs = recent.get("primaryDocDescription") or []

    for idx, form in enumerate(f_forms):
        form_u = str(form or "").upper()
        if allowed_forms and form_u not in allowed_forms:
            continue
        accn = str(accns[idx]) if idx < len(accns) else ""
        accn_nodash = accn.replace("-", "")
        pdoc = str(p_docs[idx]) if idx < len(p_docs) else ""
        filings_out.append(
            {
                "form": form_u,
                "filing_date": f_dates[idx] if idx < len(f_dates) else "",
                "report_date": r_dates[idx] if idx < len(r_dates) else "",
                "accession_number": accn,
                "primary_document": pdoc,
                "description": p_descs[idx] if idx < len(p_descs) else "",
                "document_url": f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn_nodash}/{pdoc}",
                "index_url": f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{accn_nodash}/{accn}-index.htm",
            }
        )
        if len(filings_out) >= limit:
            break
    return filings_out


def run_sec_filings(
    ticker: str,
    output_dir: Path,
    forms: list[str],
    limit: int = 15,
    proxy: str | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fetcher = RawFetcher(output_dir / "raw", proxy=proxy)
    sec_headers = {"User-Agent": SEC_USER_AGENT, "Accept": "application/json"}
    warnings: list[str] = []
    target_ticker = ticker.strip().upper()

    tickers_data: Any = None
    status_t = 0
    rec_t: dict[str, Any] = {}
    matched = None

    # Use 24h local cache for company_tickers.json outside pytest when ticker is present.
    use_cache = (
        not os.environ.get("PYTEST_CURRENT_TEST")
        and os.environ.get("DRL_DISABLE_SEC_TICKER_CACHE") != "1"
        and not proxy
    )
    cache_path = _sec_ticker_cache_path()
    if use_cache and cache_path.is_file():
        try:
            age_s = time.time() - cache_path.stat().st_mtime
            if age_s < 86400:
                cached_bytes = cache_path.read_bytes()
                parsed_cache = json.loads(cached_bytes.decode("utf-8", errors="replace"))
                if isinstance(parsed_cache, dict) and _match_ticker_entry(parsed_cache, target_ticker):
                    tickers_data = parsed_cache
                    status_t = 200
                    raw_copy = fetcher.raw_dir / "sec_company_tickers.json"
                    raw_copy.write_bytes(cached_bytes)
                    rec_t = {
                        "name": "sec_company_tickers",
                        "url": "https://www.sec.gov/files/company_tickers.json",
                        "file": str(raw_copy),
                        "status": 200,
                        "bytes": len(cached_bytes),
                        "sha256": sha256_bytes(cached_bytes),
                        "fetched_at": utc_now_iso(),
                        "cached": True,
                        "error": None,
                    }
                    fetcher.receipts.append(rec_t)
        except Exception:
            tickers_data = None

    if tickers_data is None:
        status_t, tickers_data, _, rec_t = fetcher.fetch_json(
            "https://www.sec.gov/files/company_tickers.json", "sec_company_tickers", headers=sec_headers
        )
        if status_t == 200 and isinstance(tickers_data, dict) and use_cache:
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                raw_f = Path(rec_t["file"])
                if raw_f.is_file():
                    cache_path.write_bytes(raw_f.read_bytes())
            except Exception:
                pass

    if status_t != 200 or not isinstance(tickers_data, dict):
        manifest_path = output_dir / "raw-manifest.json"
        manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
        return {
            "ok": False,
            "command": "sec-filings",
            "ticker": target_ticker,
            "error": rec_t.get("error") or f"Failed to fetch company_tickers.json (HTTP {status_t})",
            "output_dir": str(output_dir),
            "raw_manifest_path": str(manifest_path),
        }

    matched = _match_ticker_entry(tickers_data, target_ticker)
    if not matched:
        manifest_path = output_dir / "raw-manifest.json"
        manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
        return {
            "ok": False,
            "command": "sec-filings",
            "ticker": target_ticker,
            "error": f"Ticker '{target_ticker}' not found in SEC company_tickers.json",
            "output_dir": str(output_dir),
            "raw_manifest_path": str(manifest_path),
        }

    cik_int = int(matched["cik_str"])
    cik10 = f"{cik_int:010d}"
    company_name = str(matched.get("title") or "")

    sub_url = f"https://data.sec.gov/submissions/CIK{cik10}.json"
    status_s, sub_data, _, rec_s = fetcher.fetch_json(sub_url, f"sec_submissions_{cik10}", headers=sec_headers)
    filings_out: list[dict[str, Any]] = []
    allowed_forms = {f.strip().upper() for f in forms if f.strip()}
    effective_forms = set(allowed_forms)
    if status_s == 200 and isinstance(sub_data, dict):
        recent = ((sub_data.get("filings") or {}).get("recent")) or {}
        filings_out = _collect_sec_filings(recent, cik_int, allowed_forms, limit)
        # Foreign private issuers (ADRs like TSM, BABA, ASML, NVO) file 20-F/40-F/6-K instead of 10-K/10-Q/8-K.
        if not filings_out and allowed_forms == DEFAULT_SEC_FORMS:
            filings_out = _collect_sec_filings(recent, cik_int, FOREIGN_SEC_FORMS, limit)
            if filings_out:
                effective_forms = set(FOREIGN_SEC_FORMS)
    else:
        warnings.append(f"Submissions fetch failed: {rec_s.get('error') or status_s}")

    facts_url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"
    status_f, facts_data, _, rec_f = fetcher.fetch_json(facts_url, f"sec_companyfacts_{cik10}", headers=sec_headers)
    xbrl_metrics: dict[str, Any] = {}
    if status_f == 200 and isinstance(facts_data, dict):
        xbrl_metrics = _extract_xbrl_series(facts_data)
    else:
        warnings.append(f"Companyfacts fetch failed: {rec_f.get('error') or status_f}")

    summary_doc = {
        "generated_at": utc_now_iso(),
        "ticker": target_ticker,
        "cik": cik_int,
        "cik10": cik10,
        "company_name": company_name,
        "requested_forms": sorted(allowed_forms),
        "effective_forms": sorted(effective_forms),
        "filings": filings_out,
        "xbrl_metrics": xbrl_metrics,
        "warnings": warnings,
        "receipts": fetcher.receipts,
    }

    manifest_path = output_dir / "raw-manifest.json"
    json_path = output_dir / "sec-summary.json"
    md_path = output_dir / "sec-summary.md"
    manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    json_path.write_text(json.dumps(summary_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_sec_markdown(summary_doc), encoding="utf-8")

    return {
        "ok": True,
        "command": "sec-filings",
        "ticker": target_ticker,
        "cik10": cik10,
        "company_name": company_name,
        "filings_count": len(filings_out),
        "xbrl_metrics_populated": sum(1 for m in xbrl_metrics.values() if m.get("annual") or m.get("quarterly")),
        "output_dir": str(output_dir),
        "summary_json_path": str(json_path),
        "summary_md_path": str(md_path),
        "raw_manifest_path": str(manifest_path),
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 2. GitHub Archaeology
# ---------------------------------------------------------------------------


def _is_github_rate_limited(status: int, resp_headers: dict[str, str], payload: Any) -> bool:
    if status in (403, 429):
        if resp_headers.get("x-ratelimit-remaining") == "0":
            return True
        if isinstance(payload, dict) and "rate limit" in str(payload.get("message") or "").lower():
            return True
        if status == 429:
            return True
    return False


def _render_github_markdown(summary: dict[str, Any]) -> str:
    meta = summary.get("repository") or {}
    repo_url = meta.get("html_url") or f"https://github.com/{summary['repo']}"
    lines = [
        f"# GitHub Archaeology: `{summary['repo']}`",
        "",
        f"- **Generated (UTC)**: {summary['generated_at']}",
        f"- **URL**: {repo_url}",
        f"- **Description**: {meta.get('description') or 'N/A'}",
        f"- **Stars / Forks / Open Issues**: {meta.get('stargazers_count', 'N/A')} / {meta.get('forks_count', 'N/A')} / {meta.get('open_issues_count', 'N/A')}",
        f"- **Default Branch**: `{meta.get('default_branch') or 'N/A'}` | **License**: `{meta.get('license') or 'N/A'}`",
        f"- **Rate Limited**: `{summary['rate_limited']}`",
        "",
    ]
    if summary.get("warnings"):
        lines.append("> [!WARNING]")
        for w in summary["warnings"]:
            lines.append(f"> - {w}")
        lines.append("")

    releases = summary.get("releases") or []
    lines.append(f"## Recent Releases ({len(releases)})")
    lines.append("")
    if releases:
        lines.append("| Tag | Name | Published | Prerelease | URL |")
        lines.append("|---|---|---|---|---|")
        for r in releases:
            name = str(r.get("name") or "").replace("|", "\\|")
            lines.append(
                f"| `{r.get('tag_name') or ''}` | {name} | {r.get('published_at') or ''} | {r.get('prerelease')} | [release]({r.get('html_url') or ''}) |"
            )
    else:
        lines.append("_No releases found or unavailable._")
    lines.append("")

    commits = summary.get("commits") or []
    lines.append(f"## Recent Commits ({len(commits)})")
    lines.append("")
    if commits:
        lines.append("| SHA | Date | Author | Subject |")
        lines.append("|---|---|---|---|")
        for c in commits:
            subj = str(c.get("subject") or "").replace("|", "\\|")
            lines.append(f"| `{c.get('sha', '')[:8]}` | {c.get('date') or ''} | {c.get('author') or ''} | {subj} |")
    else:
        lines.append("_No commits found or unavailable._")
    lines.append("")

    if summary.get("query"):
        issues = summary.get("issues_search") or []
        lines.append(f"## Issue/PR Search for `{summary['query']}` ({len(issues)})")
        lines.append("")
        if issues:
            lines.append("| # | State | Created | Title |")
            lines.append("|---:|---|---|---|")
            for it in issues:
                title = str(it.get("title") or "").replace("|", "\\|")
                lines.append(f"| #{it.get('number')} | {it.get('state')} | {it.get('created_at')} | [{title}]({it.get('html_url')}) |")
        else:
            lines.append("_No matching issues/PRs found._")
        lines.append("")

    return "\n".join(lines)



def run_sec_xbrl_index(
    ticker: str,
    *,
    output_dir: Path,
    form: str = "10-K",
    limit: int = 1,
    proxy: str | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """List the XBRL report pages of a filing by reading its FilingSummary.xml."""
    import re as _re
    import urllib.parse as _urlparse

    filings = run_sec_filings(ticker=ticker, output_dir=output_dir, forms=[form],
                              limit=limit, proxy=proxy)
    if not filings.get("ok"):
        return {"ok": False, "command": "sec-xbrl-index", "ticker": ticker,
                "error": filings.get("error", "sec_filings_failed"),
                "detail": filings}
    rows = filings.get("filings") or []
    if not rows and filings.get("summary_json_path"):
        # run_sec_filings writes rows to a receipt; the inline backfill lives in main(),
        # which this function does not pass through.
        try:
            receipt_data = json.loads(
                Path(filings["summary_json_path"]).read_text(encoding="utf-8"))
            rows = receipt_data.get("filings") or []
        except (OSError, ValueError):
            rows = []
    if not rows:
        return {"ok": False, "command": "sec-xbrl-index", "ticker": ticker,
                "error": "no_filings_found", "form": form}

    filing = rows[0]
    index_url = str(filing.get("index_url") or "")
    if not index_url:
        return {"ok": False, "command": "sec-xbrl-index", "ticker": ticker,
                "error": "filing_has_no_index_url"}
    base = index_url.rsplit("/", 1)[0]
    summary_url = f"{base}/FilingSummary.xml"

    fetcher = RawFetcher(output_dir / "raw", proxy=proxy)
    status, raw_bytes, _headers, receipt = fetcher.fetch_bytes(
        summary_url, "FilingSummary", headers={"Accept": "application/xml, text/xml"},
        ext=".xml")
    if status != 200 or not raw_bytes:
        return {"ok": False, "command": "sec-xbrl-index", "ticker": ticker,
                "summary_url": summary_url,
                "error": receipt.get("error") or f"http_{status}"}

    body = raw_bytes.decode("utf-8", "replace")
    reports = []
    for block in _re.findall(r"<Report[^>]*>(.*?)</Report>", body, _re.S):
        name = _re.search(r"<HtmlFileName>(.*?)</HtmlFileName>", block, _re.S)
        long_name = _re.search(r"<LongName>(.*?)</LongName>", block, _re.S)
        short_name = _re.search(r"<ShortName>(.*?)</ShortName>", block, _re.S)
        if not name:
            continue
        label = (long_name.group(1) if long_name else
                 (short_name.group(1) if short_name else ""))
        reports.append({
            "page": name.group(1).strip(),
            "label": _html_unescape(label.strip())[:200],
            "url": f"{base}/{name.group(1).strip()}",
        })

    # A caller looking for a region table should not have to scroll 105 rows.
    wanted = _re.compile(r"region|geograph|country|segment", _re.I)
    matched = [row for row in reports if wanted.search(row["label"])]
    return {
        "ok": True,
        "command": "sec-xbrl-index",
        "ticker": ticker,
        "form": form,
        "filing_date": filing.get("filing_date"),
        "summary_url": summary_url,
        "report_count": len(reports),
        "matched_count": len(matched),
        "matches": matched[:40],
        "reports": reports[:200],
        "output_dir": str(output_dir),
    }

def run_github_archaeology(
    repo: str,
    output_dir: Path,
    query: str | None = None,
    limit: int = 15,
    proxy: str | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fetcher = RawFetcher(output_dir / "raw", proxy=proxy)
    gh_headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    repo_clean = repo.strip().strip("/")
    warnings: list[str] = []
    rate_limited = False
    rate_limit_reset: str | None = None

    def check_rl(status: int, hdrs: dict[str, str], payload: Any, label: str) -> bool:
        nonlocal rate_limited, rate_limit_reset
        if _is_github_rate_limited(status, hdrs, payload):
            rate_limited = True
            rate_limit_reset = hdrs.get("x-ratelimit-reset")
            warnings.append(
                f"GitHub API rate limit hit on {label} (HTTP {status}, reset={rate_limit_reset}); stopping further calls without retry loop."
            )
            return True
        if status != 200:
            msg = payload.get("message") if isinstance(payload, dict) else f"HTTP {status}"
            warnings.append(f"GitHub API {label} returned HTTP {status}: {msg}")
        return False

    repo_meta: dict[str, Any] = {}
    releases_out: list[dict[str, Any]] = []
    commits_out: list[dict[str, Any]] = []
    issues_out: list[dict[str, Any]] = []

    st, data, hdrs, _ = fetcher.fetch_json(f"https://api.github.com/repos/{repo_clean}", "github_repo", headers=gh_headers)
    if not check_rl(st, hdrs, data, "repo") and st == 200 and isinstance(data, dict):
        repo_meta = {
            "full_name": data.get("full_name"),
            "html_url": data.get("html_url"),
            "description": data.get("description"),
            "stargazers_count": data.get("stargazers_count"),
            "forks_count": data.get("forks_count"),
            "open_issues_count": data.get("open_issues_count"),
            "default_branch": data.get("default_branch"),
            "language": data.get("language"),
            "license": (data.get("license") or {}).get("spdx_id"),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
            "pushed_at": data.get("pushed_at"),
            "archived": data.get("archived"),
        }

    if not rate_limited:
        rel_per_page = min(max(limit, 1), 10)
        st, data, hdrs, _ = fetcher.fetch_json(
            f"https://api.github.com/repos/{repo_clean}/releases?per_page={rel_per_page}",
            "github_releases",
            headers=gh_headers,
        )
        if not check_rl(st, hdrs, data, "releases") and st == 200 and isinstance(data, list):
            for r in data[:rel_per_page]:
                if isinstance(r, dict):
                    releases_out.append(
                        {
                            "tag_name": r.get("tag_name"),
                            "name": r.get("name"),
                            "published_at": r.get("published_at"),
                            "prerelease": r.get("prerelease"),
                            "draft": r.get("draft"),
                            "html_url": r.get("html_url"),
                        }
                    )

    if not rate_limited:
        commit_per_page = min(max(limit, 1), 100)
        st, data, hdrs, _ = fetcher.fetch_json(
            f"https://api.github.com/repos/{repo_clean}/commits?per_page={commit_per_page}",
            "github_commits",
            headers=gh_headers,
        )
        if not check_rl(st, hdrs, data, "commits") and st == 200 and isinstance(data, list):
            for c in data[:commit_per_page]:
                if isinstance(c, dict):
                    commit_obj = c.get("commit") or {}
                    author_obj = commit_obj.get("author") or {}
                    msg = str(commit_obj.get("message") or "")
                    commits_out.append(
                        {
                            "sha": c.get("sha") or "",
                            "date": author_obj.get("date"),
                            "author": author_obj.get("name") or (c.get("author") or {}).get("login"),
                            "subject": msg.splitlines()[0] if msg else "",
                            "html_url": c.get("html_url"),
                        }
                    )

    if query and not rate_limited:
        q_str = urllib.parse.quote(f"{query} repo:{repo_clean}")
        st, data, hdrs, _ = fetcher.fetch_json(
            f"https://api.github.com/search/issues?q={q_str}&per_page={min(max(limit, 1), 30)}",
            "github_issues_search",
            headers=gh_headers,
        )
        if not check_rl(st, hdrs, data, "search/issues") and st == 200 and isinstance(data, dict):
            for it in (data.get("items") or [])[:limit]:
                if isinstance(it, dict):
                    issues_out.append(
                        {
                            "number": it.get("number"),
                            "title": it.get("title"),
                            "state": it.get("state"),
                            "created_at": it.get("created_at"),
                            "updated_at": it.get("updated_at"),
                            "comments": it.get("comments"),
                            "html_url": it.get("html_url"),
                        }
                    )

    summary_doc = {
        "generated_at": utc_now_iso(),
        "repo": repo_clean,
        "query": query,
        "rate_limited": rate_limited,
        "rate_limit_reset": rate_limit_reset,
        "repository": repo_meta,
        "releases": releases_out,
        "commits": commits_out,
        "issues_search": issues_out,
        "warnings": warnings,
        "receipts": fetcher.receipts,
    }

    manifest_path = output_dir / "raw-manifest.json"
    json_path = output_dir / "github-summary.json"
    md_path = output_dir / "github-summary.md"
    manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    json_path.write_text(json.dumps(summary_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_github_markdown(summary_doc), encoding="utf-8")

    ok = bool(repo_meta) or rate_limited
    return {
        "ok": ok,
        "command": "github-archaeology",
        "repo": repo_clean,
        "stars": repo_meta.get("stargazers_count"),
        "releases_count": len(releases_out),
        "commits_count": len(commits_out),
        "issues_count": len(issues_out),
        "rate_limited": rate_limited,
        "output_dir": str(output_dir),
        "summary_json_path": str(json_path),
        "summary_md_path": str(md_path),
        "raw_manifest_path": str(manifest_path),
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# 3. World Bank v2 API
# ---------------------------------------------------------------------------


def _render_worldbank_markdown(summary: dict[str, Any]) -> str:
    lines = [
        f"# World Bank Indicator: `{summary['indicator']}` ({summary.get('indicator_name') or 'Unknown'})",
        "",
        f"- **Generated (UTC)**: {summary['generated_at']}",
        f"- **Countries**: `{', '.join(summary['countries'])}`",
        f"- **Years**: `{summary['years']}`",
        "",
        "## Time Series Table",
        "",
    ]
    years_all = summary.get("years_available") or []
    series = summary.get("series") or {}
    if years_all and series:
        codes = list(series.keys())
        header = "| Year | " + " | ".join(f"{c} ({series[c]['country_name']})" for c in codes) + " |"
        sep = "|---|" + "|".join("---:" for _ in codes) + "|"
        lines.append(header)
        lines.append(sep)
        for yr in years_all:
            row_vals: list[str] = []
            for c in codes:
                val = series[c]["values"].get(yr)
                if isinstance(val, (int, float)):
                    row_vals.append(f"{val:,.2f}")
                else:
                    row_vals.append("N/A")
            lines.append(f"| {yr} | " + " | ".join(row_vals) + " |")
    else:
        lines.append("_No numeric observations returned._")
    lines.append("")
    return "\n".join(lines)


def run_worldbank(
    indicator: str,
    countries: str,
    output_dir: Path,
    years: str = "2015:2025",
    proxy: str | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fetcher = RawFetcher(output_dir / "raw", proxy=proxy)
    country_list = [c.strip().upper() for c in re.split(r"[,;]+", countries) if c.strip()]
    countries_param = ";".join(country_list)

    url = (
        f"https://api.worldbank.org/v2/country/{urllib.parse.quote(countries_param, safe=';')}"
        f"/indicator/{urllib.parse.quote(indicator)}?format=json&date={urllib.parse.quote(years, safe=':')}&per_page=500"
    )
    status, data, _, rec = fetcher.fetch_json(url, f"worldbank_{indicator}")
    if status != 200 or not isinstance(data, list) or len(data) < 2 or not isinstance(data[1], list):
        manifest_path = output_dir / "raw-manifest.json"
        manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
        wb_err = None
        if isinstance(data, list) and data and isinstance(data[0], dict) and isinstance(data[0].get("message"), list):
            msgs = [
                f"{m.get('key') or 'Error'} ({m.get('id')}): {m.get('value')}"
                for m in data[0]["message"]
                if isinstance(m, dict)
            ]
            if msgs:
                wb_err = "World Bank API error: " + "; ".join(msgs)
        return {
            "ok": False,
            "command": "worldbank",
            "indicator": indicator,
            "countries": country_list,
            "error": rec.get("error") or wb_err or f"Unexpected World Bank response (HTTP {status})",
            "output_dir": str(output_dir),
            "raw_manifest_path": str(manifest_path),
        }

    meta = data[0] if isinstance(data[0], dict) else {}
    records = data[1]
    indicator_name = ""
    series: dict[str, dict[str, Any]] = {}
    years_set: set[str] = set()
    non_null_points = 0

    for row in records:
        if not isinstance(row, dict):
            continue
        if not indicator_name:
            indicator_name = str((row.get("indicator") or {}).get("value") or "")
        iso3 = str(row.get("countryiso3code") or (row.get("country") or {}).get("id") or "").upper()
        cname = str((row.get("country") or {}).get("value") or iso3)
        yr = str(row.get("date") or "")
        val = row.get("value")
        if iso3 not in series:
            series[iso3] = {"country_iso3": iso3, "country_name": cname, "values": {}, "yoy_pct": {}}
        series[iso3]["values"][yr] = val
        if yr:
            years_set.add(yr)
        if val is not None:
            non_null_points += 1

    years_sorted = sorted(years_set, reverse=True)
    for cdata in series.values():
        asc_years = sorted(cdata["values"].keys())
        for i in range(1, len(asc_years)):
            prev_y, curr_y = asc_years[i - 1], asc_years[i]
            prev_v, curr_v = cdata["values"].get(prev_y), cdata["values"].get(curr_y)
            if isinstance(prev_v, (int, float)) and isinstance(curr_v, (int, float)) and prev_v != 0:
                cdata["yoy_pct"][curr_y] = round(((curr_v - prev_v) / abs(prev_v)) * 100.0, 2)

    summary_doc = {
        "generated_at": utc_now_iso(),
        "indicator": indicator,
        "indicator_name": indicator_name,
        "countries": country_list,
        "years": years,
        "years_available": years_sorted,
        "total_records": len(records),
        "non_null_points": non_null_points,
        "api_metadata": meta,
        "series": series,
        "receipts": fetcher.receipts,
    }

    manifest_path = output_dir / "raw-manifest.json"
    json_path = output_dir / "worldbank-summary.json"
    md_path = output_dir / "worldbank-summary.md"
    manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    json_path.write_text(json.dumps(summary_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_worldbank_markdown(summary_doc), encoding="utf-8")

    return {
        "ok": True,
        "command": "worldbank",
        "indicator": indicator,
        "indicator_name": indicator_name,
        "countries": country_list,
        "years": years,
        "non_null_points": non_null_points,
        "output_dir": str(output_dir),
        "summary_json_path": str(json_path),
        "summary_md_path": str(md_path),
        "raw_manifest_path": str(manifest_path),
    }


# ---------------------------------------------------------------------------
# 4. Clause / Paragraph-Level Text Diff
# ---------------------------------------------------------------------------


class _HTMLTextExtractor(HTMLParser):
    BLOCK_TAGS = {
        "p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6",
        "tr", "section", "article", "blockquote", "pre", "br", "hr", "dt", "dd",
    }
    SKIP_TAGS = {"script", "style", "noscript", "svg"}

    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and t in self.BLOCK_TAGS:
            self._chunks.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and t in self.BLOCK_TAGS:
            self._chunks.append("\n\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def get_text(self) -> str:
        return html.unescape("".join(self._chunks))


def _looks_like_html(source_ref: str, text: str) -> bool:
    if source_ref.lower().endswith((".html", ".htm", ".xhtml")):
        return True
    head = text[:2000].lower()
    return bool(re.search(r"<!doctype\s+html|<html\b|<body\b|<div\b|<p\b", head))


_CLAUSE_START_RE = re.compile(
    r"^(?:"
    r"第[一二三四五六七八九十百千万零〇0-9]+[条章节款项编]"
    r"|(?:Article|Section|Clause|Rule|Chapter|Part)\s+\d+"
    r"|\d+[\.、\)]\s*"
    r"|[（(][一二三四五六七八九十0-9]+[）)]"
    r"|[-*•]\s+"
    r")",
    re.IGNORECASE,
)


def _split_clauses(source_ref: str, raw_bytes: bytes) -> list[str]:
    text = raw_bytes.decode("utf-8", errors="replace")
    if _looks_like_html(source_ref, text):
        parser = _HTMLTextExtractor()
        parser.feed(text)
        text = parser.get_text()

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    raw_blocks = re.split(r"\n\s*\n+", text)
    clauses: list[str] = []
    for block in raw_blocks:
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        # If multiple lines inside a block begin with explicit legal/numbered/bullet clause headers,
        # split at those clause boundaries rather than gluing distinct clauses together.
        if len(lines) > 1 and sum(1 for ln in lines if _CLAUSE_START_RE.match(ln)) >= 2:
            buf: list[str] = []
            for ln in lines:
                if _CLAUSE_START_RE.match(ln) and buf:
                    clauses.append(" ".join(buf))
                    buf = [ln]
                else:
                    buf.append(ln)
            if buf:
                clauses.append(" ".join(buf))
        else:
            cleaned = " ".join(lines).strip()
            if cleaned:
                clauses.append(cleaned)
    return clauses


def _load_input_source(
    source: str, label: str, fetcher: RawFetcher, raw_dir: Path
) -> tuple[bytes, dict[str, Any]]:
    if re.match(r"^https?://", source, flags=re.IGNORECASE):
        status, raw_bytes, _, receipt = fetcher.fetch_bytes(source, label, ext=".raw")
        if status != 200:
            raise RuntimeError(f"Failed to fetch {label} URL '{source}': {receipt.get('error') or status}")
        return raw_bytes, receipt

    path = Path(source)
    raw_bytes = path.read_bytes()
    saved = raw_dir / f"{label}.raw"
    saved.write_bytes(raw_bytes)
    receipt = {
        "name": label,
        "source": str(path.resolve()),
        "file": str(saved),
        "status": 200,
        "bytes": len(raw_bytes),
        "sha256": sha256_bytes(raw_bytes),
        "fetched_at": utc_now_iso(),
        "error": None,
    }
    fetcher.receipts.append(receipt)
    return raw_bytes, receipt


def _render_diff_markdown(diff_doc: dict[str, Any]) -> str:
    stats = diff_doc["stats"]
    lines = [
        "# Clause-Level Text Diff Report",
        "",
        f"- **Generated (UTC)**: {diff_doc['generated_at']}",
        f"- **Old Source**: `{diff_doc['old_source']}` (SHA-256: `{diff_doc['old_sha256']}`)",
        f"- **New Source**: `{diff_doc['new_source']}` (SHA-256: `{diff_doc['new_sha256']}`)",
        f"- **Clauses**: old={stats['old_clause_count']}, new={stats['new_clause_count']} | "
        f"unchanged={stats['unchanged_count']}, added={stats['added_count']}, removed={stats['removed_count']}, modified={stats['modified_count']}",
        "",
    ]

    if diff_doc["modified"]:
        lines.append(f"## Modified Clauses ({len(diff_doc['modified'])})")
        lines.append("")
        for idx, item in enumerate(diff_doc["modified"], 1):
            lines.append(f"### Modified #{idx} (similarity: {item['similarity']})")
            lines.append(f"- **Old [#{item['old_index']}]**: {item['old_text']}")
            lines.append(f"- **New [#{item['new_index']}]**: {item['new_text']}")
            lines.append("")

    if diff_doc["added"]:
        lines.append(f"## Added Clauses ({len(diff_doc['added'])})")
        lines.append("")
        for item in diff_doc["added"]:
            lines.append(f"- **+ [new #{item['new_index']}]**: {item['text']}")
        lines.append("")

    if diff_doc["removed"]:
        lines.append(f"## Removed Clauses ({len(diff_doc['removed'])})")
        lines.append("")
        for item in diff_doc["removed"]:
            lines.append(f"- **- [old #{item['old_index']}]**: {item['text']}")
        lines.append("")

    if not (diff_doc["modified"] or diff_doc["added"] or diff_doc["removed"]):
        lines.append("_No clause differences detected._")
        lines.append("")

    return "\n".join(lines)


def run_text_diff(old_ref: str, new_ref: str, output_dir: Path, proxy: str | None = None) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = output_dir / "raw"
    fetcher = RawFetcher(raw_dir, proxy=proxy)

    old_bytes, old_rec = _load_input_source(old_ref, "old_input", fetcher, raw_dir)
    new_bytes, new_rec = _load_input_source(new_ref, "new_input", fetcher, raw_dir)

    old_clauses = _split_clauses(old_ref, old_bytes)
    new_clauses = _split_clauses(new_ref, new_bytes)

    matcher = difflib.SequenceMatcher(None, old_clauses, new_clauses)
    unchanged_count = 0
    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    modified: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            unchanged_count += i2 - i1
        elif tag == "insert":
            for j in range(j1, j2):
                added.append({"new_index": j + 1, "text": new_clauses[j]})
        elif tag == "delete":
            for i in range(i1, i2):
                removed.append({"old_index": i + 1, "text": old_clauses[i]})
        elif tag == "replace":
            pair_len = min(i2 - i1, j2 - j1)
            for k in range(pair_len):
                ot = old_clauses[i1 + k]
                nt = new_clauses[j1 + k]
                sim = round(difflib.SequenceMatcher(None, ot, nt).ratio(), 4)
                modified.append(
                    {
                        "old_index": i1 + k + 1,
                        "new_index": j1 + k + 1,
                        "similarity": sim,
                        "old_text": ot,
                        "new_text": nt,
                    }
                )
            for i in range(i1 + pair_len, i2):
                removed.append({"old_index": i + 1, "text": old_clauses[i]})
            for j in range(j1 + pair_len, j2):
                added.append({"new_index": j + 1, "text": new_clauses[j]})

    diff_doc = {
        "generated_at": utc_now_iso(),
        "old_source": old_ref,
        "new_source": new_ref,
        "old_sha256": old_rec["sha256"],
        "new_sha256": new_rec["sha256"],
        "stats": {
            "old_clause_count": len(old_clauses),
            "new_clause_count": len(new_clauses),
            "unchanged_count": unchanged_count,
            "added_count": len(added),
            "removed_count": len(removed),
            "modified_count": len(modified),
        },
        "added": added,
        "removed": removed,
        "modified": modified,
        "receipts": fetcher.receipts,
    }

    manifest_path = output_dir / "raw-manifest.json"
    json_path = output_dir / "diff.json"
    md_path = output_dir / "diff-report.md"
    manifest_path.write_text(json.dumps(fetcher.receipts, ensure_ascii=False, indent=2), encoding="utf-8")
    json_path.write_text(json.dumps(diff_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_diff_markdown(diff_doc), encoding="utf-8")

    return {
        "ok": True,
        "command": "text-diff",
        "old_sha256": old_rec["sha256"],
        "new_sha256": new_rec["sha256"],
        "unchanged_count": unchanged_count,
        "added_count": len(added),
        "removed_count": len(removed),
        "modified_count": len(modified),
        "output_dir": str(output_dir),
        "diff_json_path": str(json_path),
        "diff_report_path": str(md_path),
        "raw_manifest_path": str(manifest_path),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Structured Primary Source Connectors for deep-research-loop 3.0.0.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_sec = sub.add_parser(
        "sec-filings",
        help="Fetch SEC EDGAR filings and XBRL US-GAAP time series.",
        epilog=(
            "Reading numeric tables: the filing body is HTML and routinely runs past 200k "
            "characters, so a geography or segment table can sit beyond where you stopped "
            "reading. Prefer the XBRL rendered pages instead -- they are small, stable, and "
            "already tabular:\n"
            "  https://www.sec.gov/Archives/edgar/data/<CIK>/<ACCESSION>/R<NN>.htm\n"
            "e.g. AMD FY2025 'External Customers by Geographic Region' came from R54.htm and "
            "NVIDIA's 'Revenue and Long-lived Assets by Region' from R84.htm. The index page "
            "(-index.htm) lists which R-number is which. One of these pages is typically "
            "under 20k characters and needs no parsing heuristics."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_sec.add_argument("--ticker", required=True, help="Stock ticker symbol (e.g. AAPL, MSFT)")
    p_sec.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p_sec.add_argument("--forms", default="10-K,10-Q,8-K", help="Comma-separated form types (default: 10-K,10-Q,8-K)")
    p_sec.add_argument("--limit", type=int, default=15, help="Max filings to return (default: 15)")
    p_sec.add_argument("--proxy", default=None, help="Optional HTTP/HTTPS proxy URL")

    p_xbrl = sub.add_parser(
        "sec-xbrl-index",
        help="List a filing's XBRL report pages (R1..RN) with their labels.",
        epilog=(
            "Reads <ACCESSION>/FilingSummary.xml instead of guessing page numbers. On "
            "Intel's 10-K the country revenue table is R56; a hand scan of R1..R120 missed "
            "it, while this one fetch labels every page. Use --form to pick 10-K/10-Q."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_xbrl.add_argument("--ticker", required=True)
    p_xbrl.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p_xbrl.add_argument("--form", default="10-K")
    p_xbrl.add_argument("--limit", type=int, default=1, help="which filing (1 = most recent)")
    p_xbrl.add_argument("--proxy", default=None)

    p_gh = sub.add_parser("github-archaeology", help="Inspect GitHub repository metadata, releases, commits, and issues.")
    p_gh.add_argument("--repo", required=True, help="Repository in owner/repo format")
    p_gh.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p_gh.add_argument("--query", default=None, help="Optional search query for issues/PRs")
    p_gh.add_argument("--limit", type=int, default=15, help="Max commits/issues to fetch (default: 15)")
    p_gh.add_argument("--proxy", default=None, help="Optional HTTP/HTTPS proxy URL")

    p_wb = sub.add_parser(
        "worldbank",
        help="Query World Bank v2 macroeconomic indicator time series.",
        epilog=(
            "US regulatory text is NOT on World Bank -- for policy documents use the "
            "Federal Register API, which is far more reliable than a search engine for "
            "exact terms:\n"
            "  https://www.federalregister.gov/api/v1/documents.json"
            "?conditions[term]=<term>&per_page=5&order=newest\n"
            "  &fields[]=title&fields[]=publication_date&fields[]=html_url\n"
            "e.g. conditions[term]=H200 returned exactly one hit and it was the right one: "
            "'Revision to License Review Policy for Advanced Computing Commodities' "
            "(2026-01-15, doc 2026-00789), whose text states the change 'from a presumption "
            "of denial to a case-by-case review' for the Nvidia H200 and equivalents.\n"
            "Search engines returned redirect stubs and image results for the same query."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_wb.add_argument("--indicator", required=True, help="World Bank indicator code (e.g. NY.GDP.MKTP.CD)")
    p_wb.add_argument("--countries", required=True, help="Comma-separated ISO3 country codes (e.g. CHN,USA)")
    p_wb.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p_wb.add_argument("--years", default="2015:2025", help="Year range (default: 2015:2025)")
    p_wb.add_argument("--proxy", default=None, help="Optional HTTP/HTTPS proxy URL")

    p_diff = sub.add_parser(
        "text-diff",
        help="Compute clause/paragraph-level diff between two files or URLs.",
        epilog=(
            "WARNING about federalregister.gov: the human-readable /documents/<date>/<num>/<slug> "
            "page renders its body with JavaScript, so fetching it yields navigation and "
            "metadata only. Diffing two such pages reported 'unchanged=20, added=0' for two "
            "completely different rules. Use the machine-readable text instead:\n"
            "  https://www.federalregister.gov/documents/full_text/text/<YYYY>/<MM>/<DD>/<num>.txt\n"
            "or read raw_text_url from\n"
            "  https://www.federalregister.gov/api/v1/documents/<num>.json\n"
            "Measured on 2022-21658 vs 2023-23055: html pages gave 20 unchanged / 0 added; "
            "the .txt versions gave 505 vs 933 clauses with 598 added, 170 removed, 262 modified."),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_diff.add_argument("--old", required=True, help="Old file path or URL")
    p_diff.add_argument("--new", required=True, help="New file path or URL")
    p_diff.add_argument("--output-dir", default=None, help="optional: also write receipts here")
    p_diff.add_argument("--proxy", default=None, help="Optional HTTP/HTTPS proxy URL")

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    # Optional output dir: every subcommand already prints its summary, so forcing a
    # directory just to read the JSON was a needless speed bump (same fix as
    # research_global_breadth).
    if not getattr(args, "output_dir", None):
        import tempfile as _tempfile
        args.output_dir = _tempfile.mkdtemp(prefix="primary-")
    if args.subcommand == "sec-xbrl-index":
        summary = run_sec_xbrl_index(
            ticker=args.ticker,
            output_dir=Path(args.output_dir),
            form=args.form,
            limit=args.limit,
            proxy=args.proxy,
        )
    elif args.subcommand == "sec-filings":
        forms = [x.strip() for x in args.forms.split(",") if x.strip()]
        summary = run_sec_filings(
            ticker=args.ticker,
            output_dir=Path(args.output_dir),
            forms=forms,
            limit=args.limit,
            proxy=args.proxy,
        )
    elif args.subcommand == "github-archaeology":
        summary = run_github_archaeology(
            repo=args.repo,
            output_dir=Path(args.output_dir),
            query=args.query,
            limit=args.limit,
            proxy=args.proxy,
        )
    elif args.subcommand == "worldbank":
        summary = run_worldbank(
            indicator=args.indicator,
            countries=args.countries,
            output_dir=Path(args.output_dir),
            years=args.years,
            proxy=args.proxy,
        )
    elif args.subcommand == "text-diff":
        summary = run_text_diff(
            old_ref=args.old,
            new_ref=args.new,
            output_dir=Path(args.output_dir),
            proxy=args.proxy,
        )
    else:
        summary = {"ok": False, "error": f"Unknown subcommand: {args.subcommand}"}

    # Same envelope fix as research_global_breadth: the receipt is on disk but every
    # subcommand also prints a summary, so a piping caller should not have to open a temp
    # path to see the rows. github-archaeology returns releases/commits/issues shaped
    # records; SEC returns filings; worldbank returns series; text-diff returns diff.
    if summary.get("ok") and not any(
            isinstance(summary.get(k), list) and summary[k]
            for k in ("items", "filings", "releases", "series", "diff", "rows")):
        for key in ("summary_json_path", "output_json"):
            receipt = summary.get(key)
            if not receipt:
                continue
            try:
                from pathlib import Path as _Path
                payload = json.loads(_Path(receipt).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            embedded = False
            for row_key in ("filings", "releases", "commits", "issues", "rows", "items",
                            "series", "diff"):
                rows = payload.get(row_key)
                if isinstance(rows, list) and rows:
                    summary[row_key] = rows[:25]
                    embedded = True
            if embedded:
                summary["rows_embedded"] = True
                break

    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
