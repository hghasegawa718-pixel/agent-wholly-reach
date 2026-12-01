"""Pre-delivery sentence-level grounding, citation-drift, and numeric caliber auditor (stdlib only)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_CITATION_RANGE_IDS = 100
REFERENCE_TITLES = r"(?:参考文献|参考资料|References|Bibliography|Sources|原始来源与定位)"
REFERENCE_SUFFIX = r"(?:[ \t]*[（(:：][^\r\n]*)?[。:：]?"
FULL_CONTENT_ACCESS = {"opened", "fulltext_via_search"}

CAUSAL_OR_ABSOLUTE_RE = re.compile(
    r"(?:导致|因为|由于|证明|表明|首次|唯一|全部|所有|必然|显著|高于|低于|增长|下降|"
    r"\b(?:causes?|caused|causing|proves?|proved|proven|only|all|never|always|significantly)\b)",
    re.IGNORECASE,
)
DATE_YEAR_RE = re.compile(r"(?:(?<!\d)(?:19|20)\d{2}(?!\d)|\d+\s*年|\d+\s*月)")
NUMERIC_RE = re.compile(r"\d")

# Common English abbreviations that should not trigger sentence breaks.
ABBREV_RE = re.compile(
    r"(?<![A-Za-z])("
    r"e\.g|i\.e|vs|Dr|Mr|Mrs|Ms|Prof|Sr|Jr|Inc|Ltd|Corp|Co|No|Fig|Eq|Vol|St|et\s+al|cf|ca|approx|"
    r"Jan|Feb|Mar|Apr|Aug|Sep|Sept|Oct|Nov|Dec|U\.S|U\.K|U\.N|E\.U"
    r")\.$",
    re.IGNORECASE,
)

# Significant numeric tokens in a sentence (years, percentages, decimals, comma-grouped numbers).
NUMERIC_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(%|％)?(?![A-Za-z0-9_])"
)

CALIBER_COMPARE_FIELDS = ("unit", "denominator", "population", "window")


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


def without_fenced_code(text: str, preserve_offsets: bool = False) -> str:
    """Strip standalone backtick/tilde fenced code blocks."""
    lines: list[str] = []
    fence: tuple[str, int] | None = None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^[ \t]{0,3}(`{3,}|~{3,})([^\r\n]*)", line)
        if fence:
            if (
                marker
                and marker[1][0] == fence[0]
                and len(marker[1]) >= fence[1]
                and not marker[2].strip()
            ):
                fence = None
            lines.append(re.sub(r"[^\r\n]", " ", line) if preserve_offsets else "")
        elif marker:
            fence = (marker[1][0], len(marker[1]))
            lines.append(re.sub(r"[^\r\n]", " ", line) if preserve_offsets else "")
        else:
            lines.append(line)
    return "".join(lines)


def citation_group(content: str) -> set[str]:
    """Extract S-IDs from bracketed citation groups (compatible with research_ledger.py).

    Accepts both zero-padded ledger IDs (``[S001]``, ``[S001,S003-S005]``) and the
    short human-written form (``[S1]``, ``[S2]``) that real reports and the
    SKILL's own examples use.  Range expansion is only attempted when both ends
    are padded consistently, so ``[S1-S9]`` is NOT blown up into 9 IDs.
    """
    if not re.match(r"^\s*S\d{1,}(?=\s*(?:[-–—,，;；、]|$))", content):
        return set()
    identifiers: set[str] = set()
    pattern = r"(?:^|[,，;；、])\s*(S\d{1,})(?:\s*[-–—]\s*(S?\d{1,}))?(?=\s*(?:[,，;；、]|$))"
    for match in re.finditer(pattern, content):
        first, last = match.groups()
        identifiers.add(first)
        if last:
            last = last if last.startswith("S") else "S" + last
            identifiers.add(last)
            if max(len(first), len(last)) > 20:
                continue
            # Only expand a range when both IDs share the SAME padded width >= 3;
            # short IDs ([S1-S9]) are kept as two explicit IDs, not expanded.
            w_first, w_last = len(first) - 1, len(last) - 1
            if w_first != w_last or w_first < 3:
                continue
            start, end = int(first[1:]), int(last[1:])
            if not 0 <= end - start < MAX_CITATION_RANGE_IDS:
                continue
            width = w_first
            if first != f"S{start:0{width}d}" or last != f"S{end:0{width}d}":
                continue
            identifiers.update(f"S{number:0{width}d}" for number in range(start, end + 1))
    return identifiers


def extract_citations(text: str) -> list[str]:
    ids: set[str] = set()
    for match in re.finditer(r"\[([^\[\]\r\n]+)\]", text):
        ids.update(citation_group(match[1]))
    return sorted(ids)


def strip_reference_section(text: str) -> str:
    heading = re.search(
        rf"(?im)^[ \t]{{0,3}}(?:#{{1,6}}[ \t]+{REFERENCE_TITLES}{REFERENCE_SUFFIX}[ \t]*|\*\*{REFERENCE_TITLES}{REFERENCE_SUFFIX}\*\*[ \t]*)\r?$",
        without_fenced_code(text, preserve_offsets=True),
    )
    body = text[: heading.start()] if heading else text
    return without_fenced_code(body)


def split_sentences(body: str) -> list[str]:
    """Split manuscript body into sentences without breaking decimals, URLs, or abbreviations."""
    sentences: list[str] = []
    # Split into logical blocks by line, keeping non-heading, non-table-divider content.
    paragraphs: list[str] = []
    buf: list[str] = []

    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
            continue
        # Skip pure markdown headings and horizontal rules / table separator rows.
        if re.match(r"^#{1,6}\s+", line):
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
            continue
        if re.match(r"^[-*_]{3,}$", line) or re.match(r"^\|?[\s:|-]+\|?$", line):
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
            continue
        # Bullet or numbered list items start a new block.
        if re.match(r"^(?:[-*+]\s+|\d+[.)]\s+|>\s*)", line):
            if buf:
                paragraphs.append(" ".join(buf))
                buf = []
            cleaned = re.sub(r"^(?:[-*+]\s+|\d+[.)]\s+|>\s*)", "", line).strip()
            if cleaned:
                paragraphs.append(cleaned)
            continue
        buf.append(line)
    if buf:
        paragraphs.append(" ".join(buf))

    for para in paragraphs:
        sentences.extend(_split_paragraph(para))

    return [s for s in sentences if s]


def _split_paragraph(text: str) -> list[str]:
    result: list[str] = []
    start = 0
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        is_break = False

        if ch in "。！？":
            is_break = True
        elif ch in "!?":
            # Avoid breaking inside URLs.
            if not _inside_url(text, i):
                is_break = True
        elif ch == ".":
            prev_ch = text[i - 1] if i > 0 else ""
            next_ch = text[i + 1] if i + 1 < n else ""
            # Do not split decimals (3.14), version numbers (v3.0.0), ellipses (...), or URLs.
            if prev_ch.isdigit() and next_ch.isdigit():
                is_break = False
            elif prev_ch == "." or next_ch == ".":
                is_break = False
            elif _inside_url(text, i):
                is_break = False
            elif ABBREV_RE.search(text[start : i + 1]):
                is_break = False
            elif next_ch == "" or next_ch.isspace() or next_ch in "\"'”’）)]】" or next_ch == "[":
                is_break = True

        if is_break:
            end = i + 1
            # Consume trailing closing quotes/brackets.
            while end < n and text[end] in "\"'”’）)】":
                end += 1
            # Attach immediately following citation brackets like "[S001]" after punctuation.
            while end < n:
                m = re.match(r"\s*\[([^\[\]\r\n]+)\]", text[end:])
                if m and citation_group(m.group(1)):
                    end += m.end()
                else:
                    break
            seg = text[start:end].strip()
            if seg:
                result.append(seg)
            start = end
            i = end
            continue
        i += 1

    tail = text[start:].strip()
    if tail:
        result.append(tail)
    return result


def _inside_url(text: str, pos: int) -> bool:
    # Find start of current whitespace-delimited token.
    left = pos
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    token_prefix = text[left : pos + 1]
    return bool(re.match(r"^(?:https?://|www\.)", token_prefix, re.IGNORECASE))


def _extract_numeric_tokens(sentence: str) -> list[str]:
    # Remove bracketed citation groups before extracting numbers so S001 isn't touched.
    cleaned = re.sub(
        r"\[([^\[\]\r\n]+)\]",
        lambda m: "" if citation_group(m.group(1)) else m.group(0),
        sentence,
    )
    # Remove URLs so numbers inside URLs aren't treated as factual claims.
    cleaned = re.sub(r"https?://\S+", "", cleaned)
    tokens: list[str] = []
    for m in NUMERIC_TOKEN_RE.finditer(cleaned):
        num = m.group(1)
        pct = m.group(2) or ""
        tok = f"{num}{pct}"
        if tok not in tokens:
            tokens.append(tok)
    return tokens


def _normalize_number_variants(token: str) -> list[str]:
    raw = token.strip()
    no_pct = raw.rstrip("%％")
    no_comma = no_pct.replace(",", "")
    variants = {raw, no_pct, no_comma}
    return [v for v in variants if v]


def _build_source_corpus(
    sources: dict[str, dict[str, Any]],
    claims: list[dict[str, Any]],
) -> dict[str, str]:
    corpus: dict[str, list[str]] = {sid: [] for sid in sources}
    for sid, src in sources.items():
        for field in ("title", "locator", "note"):
            val = src.get(field)
            if isinstance(val, str) and val:
                corpus[sid].append(val)
        # If url points to an existing local file, include its text for numeric verification.
        url = src.get("url")
        if isinstance(url, str) and url and not re.match(r"^https?://", url, re.IGNORECASE):
            try:
                p = Path(url)
                if p.is_file() and p.stat().st_size <= 2_000_000:
                    corpus[sid].append(p.read_text(encoding="utf-8-sig", errors="replace"))
            except OSError:
                pass

    for claim in claims:
        if not isinstance(claim, dict):
            continue
        for edge in claim.get("evidence", []):
            if not isinstance(edge, dict):
                continue
            sid = edge.get("source_id")
            if sid in corpus:
                for field in ("note", "locator"):
                    val = edge.get(field)
                    if isinstance(val, str) and val:
                        corpus[sid].append(val)

    return {sid: "\n".join(parts) for sid, parts in corpus.items()}


def _number_in_text(token: str, corpus_text: str) -> bool:
    if not corpus_text:
        return False
    corpus_no_comma = corpus_text.replace(",", "")
    for variant in _normalize_number_variants(token):
        # Match with non-digit boundaries so "12" doesn't match "1200".
        pat = re.compile(rf"(?<!\d){re.escape(variant)}(?!\d)")
        if pat.search(corpus_text) or pat.search(corpus_no_comma):
            return True
    return False


def detect_caliber_mismatches(calibers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in calibers:
        if not isinstance(item, dict):
            continue
        metric = str(item.get("metric", "")).strip()
        if not metric:
            continue
        groups.setdefault(metric.lower(), []).append(item)

    mismatches: list[dict[str, Any]] = []
    for _, items in sorted(groups.items()):
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                diffs: list[dict[str, Any]] = []
                for field in CALIBER_COMPARE_FIELDS:
                    va = str(a.get(field, "") or "").strip()
                    vb = str(b.get(field, "") or "").strip()
                    if va.lower() != vb.lower():
                        diffs.append({"field": field, "a": va, "b": vb})
                if diffs:
                    mismatches.append({
                        "metric": a.get("metric"),
                        "fields_differing": [d["field"] for d in diffs],
                        "differences": diffs,
                        "item_a": {
                            "claim_id": a.get("claim_id"),
                            "source_id": a.get("source_id"),
                            "value": a.get("value"),
                            "unit": a.get("unit"),
                            "denominator": a.get("denominator"),
                            "population": a.get("population"),
                            "window": a.get("window"),
                        },
                        "item_b": {
                            "claim_id": b.get("claim_id"),
                            "source_id": b.get("source_id"),
                            "value": b.get("value"),
                            "unit": b.get("unit"),
                            "denominator": b.get("denominator"),
                            "population": b.get("population"),
                            "window": b.get("window"),
                        },
                    })
    return mismatches


def run_audit(
    manuscript_text: str,
    state: dict[str, Any],
    calibers: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(state, dict):
        raise ValueError("research-state.json must be a JSON object")

    sources_list = state.get("sources", [])
    claims_list = state.get("claims", [])
    if not isinstance(sources_list, list) or not isinstance(claims_list, list):
        raise ValueError("State must contain 'sources' and 'claims' arrays")

    sources_by_id: dict[str, dict[str, Any]] = {
        s["id"]: s for s in sources_list if isinstance(s, dict) and s.get("id")
    }

    # Sources that have at least one reviewed=True evidence edge in state.claims.
    reviewed_sources: set[str] = set()
    for claim in claims_list:
        if not isinstance(claim, dict):
            continue
        for edge in claim.get("evidence", []):
            if isinstance(edge, dict) and edge.get("reviewed") is True and edge.get("source_id"):
                reviewed_sources.add(edge["source_id"])

    source_corpus = _build_source_corpus(sources_by_id, claims_list)

    body = strip_reference_section(manuscript_text)
    sentences = split_sentences(body)

    high_risk_sentences: list[dict[str, Any]] = []
    uncited_high_risk: list[dict[str, Any]] = []
    dangling_citations: list[dict[str, Any]] = []
    unreviewed_citations: list[dict[str, Any]] = []
    numeric_drift_candidates: list[dict[str, Any]] = []

    for idx, sent in enumerate(sentences, start=1):
        citations = extract_citations(sent)
        sent_without_cites = re.sub(
            r"\[([^\[\]\r\n]+)\]",
            lambda m: "" if citation_group(m.group(1)) else m.group(0),
            sent,
        )
        reasons: list[str] = []
        if NUMERIC_RE.search(sent_without_cites):
            reasons.append("numeric")
        if DATE_YEAR_RE.search(sent_without_cites):
            reasons.append("date_or_year")
        if CAUSAL_OR_ABSOLUTE_RE.search(sent_without_cites):
            reasons.append("causal_or_absolute")
        if citations:
            reasons.append("cited")

        if not reasons:
            continue

        hr_entry = {
            "index": idx,
            "text": sent,
            "citations": citations,
            "reasons": reasons,
        }
        high_risk_sentences.append(hr_entry)

        # 1. Uncited high-risk factual/numeric/causal sentence.
        factual_risk = any(r in {"numeric", "date_or_year", "causal_or_absolute"} for r in reasons)
        if factual_risk and not citations:
            uncited_high_risk.append({
                "index": idx,
                "text": sent,
                "reasons": reasons,
            })

        # 2 & 3. Dangling and unreviewed citations.
        valid_cited: list[str] = []
        for sid in citations:
            if sid not in sources_by_id:
                dangling_citations.append({
                    "index": idx,
                    "source_id": sid,
                    "text": sent,
                })
                continue
            valid_cited.append(sid)
            src = sources_by_id[sid]
            access = src.get("access")
            has_reviewed_edge = sid in reviewed_sources
            bad_access = access in {"snippet_only", "inaccessible"} or access not in FULL_CONTENT_ACCESS
            if not has_reviewed_edge or bad_access:
                unreviewed_citations.append({
                    "index": idx,
                    "source_id": sid,
                    "access": access,
                    "has_reviewed_edge": has_reviewed_edge,
                    "text": sent,
                })

        # 4. Numeric drift candidates (needs_blind_check, not auto-failed).
        num_tokens = _extract_numeric_tokens(sent)
        if num_tokens and valid_cited:
            missing_nums: list[str] = []
            for tok in num_tokens:
                found = any(_number_in_text(tok, source_corpus.get(sid, "")) for sid in valid_cited)
                if not found:
                    missing_nums.append(tok)
            if missing_nums:
                numeric_drift_candidates.append({
                    "index": idx,
                    "text": sent,
                    "cited_sources": valid_cited,
                    "numbers_in_sentence": num_tokens,
                    "missing_numbers": missing_nums,
                    "status": "needs_blind_check",
                })

    # 5. Caliber mismatches.
    caliber_mismatches = detect_caliber_mismatches(calibers) if calibers else []

    hard_issue_count = (
        len(uncited_high_risk)
        + len(dangling_citations)
        + len(unreviewed_citations)
        + len(caliber_mismatches)
    )

    audit_result = {
        "ok": True,
        "schema": "research-grounding-audit-v3.0",
        "summary": {
            "total_sentences": len(sentences),
            "high_risk_sentence_count": len(high_risk_sentences),
            "uncited_high_risk_count": len(uncited_high_risk),
            "dangling_citation_count": len(dangling_citations),
            "unreviewed_citation_count": len(unreviewed_citations),
            "numeric_drift_candidate_count": len(numeric_drift_candidates),
            "caliber_mismatch_count": len(caliber_mismatches),
            "hard_pass": hard_issue_count == 0,
        },
        "flags": {
            "uncited_high_risk": uncited_high_risk,
            "dangling_citations": dangling_citations,
            "unreviewed_citations": unreviewed_citations,
            "numeric_drift_candidates": numeric_drift_candidates,
            "caliber_mismatches": caliber_mismatches,
        },
        "high_risk_sentences": high_risk_sentences,
    }

    # Blind Red-Team packet: deliberately omits actions, questions, delivery, and main-agent reasoning.
    red_team_packet = {
        "schema": "research-red-team-packet-v3.0",
        "task": {
            "question": state.get("task", {}).get("question"),
        },
        "claims": [
            {
                "id": c.get("id"),
                "text": c.get("text"),
                "decision": c.get("decision"),
                "kind": c.get("kind"),
            }
            for c in claims_list
            if isinstance(c, dict)
        ],
        "high_risk_sentences": high_risk_sentences,
        "flagged_drift_candidates": numeric_drift_candidates,
        "sources": [
            {
                "id": s.get("id"),
                "title": s.get("title"),
                "url": s.get("url"),
                "locator": s.get("locator"),
                "access": s.get("access"),
            }
            for s in sources_list
            if isinstance(s, dict)
        ],
    }

    return audit_result, red_team_packet


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_audit = sub.add_parser("audit", help="Run sentence-level grounding and caliber audit")
    p_audit.add_argument("--manuscript", required=True)
    p_audit.add_argument("--state", required=True)
    p_audit.add_argument("--calibers", default=None)
    p_audit.add_argument("--out-json", default=None)
    p_audit.add_argument("--red-team-packet", default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        manuscript_text = Path(args.manuscript).read_text(encoding="utf-8-sig")
        state = json.loads(Path(args.state).read_text(encoding="utf-8-sig"))
        calibers_data = None
        if args.calibers:
            raw_cal = json.loads(Path(args.calibers).read_text(encoding="utf-8-sig"))
            if isinstance(raw_cal, dict) and isinstance(raw_cal.get("calibers"), list):
                calibers_data = raw_cal["calibers"]
            elif isinstance(raw_cal, list):
                calibers_data = raw_cal
            else:
                raise ValueError("Calibers file must be a JSON array or an object with a 'calibers' array")

        audit_result, red_team_packet = run_audit(manuscript_text, state, calibers_data)

        if args.out_json:
            out_path = Path(args.out_json)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(audit_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            audit_result["out_json"] = str(out_path)

        if args.red_team_packet:
            rt_path = Path(args.red_team_packet)
            rt_path.parent.mkdir(parents=True, exist_ok=True)
            rt_path.write_text(json.dumps(red_team_packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            audit_result["red_team_packet"] = str(rt_path)

        print(json.dumps(audit_result, ensure_ascii=False, indent=2))
        return 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return 0 if code == 0 else 2
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
