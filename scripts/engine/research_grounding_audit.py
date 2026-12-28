"""Pre-delivery sentence-level grounding, citation-drift, and numeric caliber auditor (stdlib only)."""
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
import math
import re
import sys
from pathlib import Path
from typing import Any

MAX_CITATION_RANGE_IDS = 100
REFERENCE_TITLES = r"(?:参考文献|参考资料|References|Bibliography|Sources|原始来源与定位)"
REFERENCE_SUFFIX = r"(?:[ \t]*[（(:：][^\r\n]*)?[。:：]?"

# One evidence-tier vocabulary, byte-identical with research_ledger.py.
EVIDENCE_TIERS = {
    "full_text": {"opened", "fulltext_via_search"},
    "snippet":   {"snippet_verified", "snippet_only"},
    "metadata":  {"metadata_only"},
    "none":      {"inaccessible"},
}
FULL_CONTENT_ACCESS = EVIDENCE_TIERS["full_text"]
BAD_CONTENT = {"error_page", "login", "empty"}   # a page that returned no usable content
DERIVED_MARKERS = ("≈", "约", "折算", "换算", "推算", "合计", "折合", "=", "×", "÷", "*", "/")
DRIFT_STATUS_RANK = {
    "computed_ok": 0,
    "unit_scale_variant": 1,
    "derived_recompute_required": 2,
    "computed_but_uncited_inputs": 2,
    "needs_blind_check": 3,
}
DRIFT_HINTS = {
    "derived_recompute_required": "句内含派生标记，应按算式复核而非按原文比对",
    "computed_ok": "命中 calc 收据的公式输出，且本句已引用该算式的 inputs 来源；仍须按算式复核一遍",
    "computed_but_uncited_inputs": "命中 calc 收据的公式输出，但本句没有引用任何 inputs 来源；先补引用再交付",
    "unit_scale_variant": "疑似单位/量级换算，需人工确认 万/千/百万 口径",
    "needs_blind_check": "既非派生算式、非 calc 收据输出、也未见量级关系，需盲检原文",
}


def access_tier(access: Any) -> str:
    """Map one access value to its evidence tier; "unknown" when unrecognized."""
    if not isinstance(access, str):
        return "unknown"
    for tier, values in EVIDENCE_TIERS.items():
        if access in values:
            return tier
    return "unknown"

CAUSAL_OR_ABSOLUTE_RE = re.compile(
    r"(?:导致|因为|由于|证明|表明|首次|唯一|全部|所有|必然|显著|高于|低于|增长|下降|"
    r"\b(?:causes?|caused|causing|proves?|proved|proven|only|all|never|always|significantly)\b)",
    re.IGNORECASE,
)
DATE_YEAR_RE = re.compile(r"(?:(?<!\d)(?:19|20)\d{2}(?!\d)|\d+\s*年|\d+\s*月)")
NUMERIC_RE = re.compile(r"\d")

#: A sentence the author marked as their own inference. The red-team-auditor spec asks for
#: synthesis that no source states to be labelled `inference`; such a sentence is not an
#: uncited factual claim, so it must not count as an uncited high-risk defect.
INFERENCE_MARKER_RE = re.compile(
    r"(?:推断\s*[：:]|\(推断|（推断|本文推断|作者推断|"
    r"\[inference\]|\(inference|（inference|inference\s*[：:])",
    re.IGNORECASE,
)

#: A sentence about the manuscript itself ("本稿的调研窗口是…", "上一版写…", "凡引用旧名的
#: 论述，本稿一概废止"). These carry numbers and dates but assert nothing about the world, so
#: demanding a source for them is wrong -- yet they were counted as uncited high-risk facts
#: and blocked hard_pass on an otherwise clean rewrite.
SELF_REFERENCE_RE = re.compile(
    r"(?:本稿|本文|本研究|本报告|上一版|前一版|这版|作者认为|笔者"
    # "账本" is this run's own ledger -- a sentence counting its sources is describing the
    # manuscript's materials, not the world. Unlike 未覆盖 / 未单列 it cannot be read as a
    # statement about an external rule or company.
    r"|本次账本|本账本|账本共|账本里|账本中"
    # Subject-less limitation verbs are only safe when they describe what the author did
    # not do *as an act*: "只取了两期", "未采集 issue". Words like 未覆盖 / 未单列 /
    # 未区分 were a leak -- "该规则未覆盖中小企业" is a fact about the world and was being
    # excused as self-reference. A limitation sentence should name its subject (本稿).
    r"|(?:只|仅)(?:取|做|用|开)了?|未(?:采集|核载|逐条读))",
)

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


#: Whether a `${'`'}`（推断：…）`${'`'}` marker or a self-referential phrasing exempts a sentence from
#: needing a citation. Off by default: deciding what the manuscript is claiming is the
#: author's job, so the checker reports every uncited assertion and says why it looks that
#: way, instead of quietly deciding it does not count. `--apply-exemptions` restores the
#: convenience for authors who have already made that call.
APPLY_EXEMPTIONS = False


def set_exemptions(enabled: bool) -> None:
    global APPLY_EXEMPTIONS
    APPLY_EXEMPTIONS = bool(enabled)


def sentence_needs_source(sentence: str) -> tuple[bool, str]:
    """Does this sentence assert something a cited source must back?

    Returns ``(needs_source, exemption_kind)``. Three separate call sites used to decide this
    on their own and drifted apart:

    * the uncited-high-risk check excluded only ``marked_inference``
    * the numeric-drift check excluded ``marked_inference`` only at first, then both
    * ``self_referential`` was defined with ``and not citations``, so a sentence that cited
      its sources *and* stated the author's own retrieval date fell through both

    One predicate, one answer. ``marked_inference`` is a full exemption (the author said the
    number is theirs); ``self_referential`` is reported as soft evidence so a reader can see
    it, because a manuscript talking about itself is legitimate but worth surfacing.
    """
    if APPLY_EXEMPTIONS:
        if INFERENCE_MARKER_RE.search(sentence):
            return False, "marked_inference"
        if SELF_REFERENCE_RE.search(sentence):
            return False, "self_referential"
    return True, ""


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
        # Markdown table rows: `| a | b |`. Their figures are covered by the sentence that
        # introduces the table, so auditing every row as its own sentence produced rows with
        # numbers and no citation -- six "uncited" hits on a table whose header sentence
        # already carried [S001] / [S006].
        if line.count("|") >= 2 and line.startswith("|") and line.endswith("|"):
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


def _inside_quote_marks(text: str, index: int) -> bool:
    """True when ``index`` sits inside 《…》/「…」/『…』/“…”/（…）.

    A title like 《…升级要注意什么？》 used to be cut at the question mark, leaving the first
    half as a separate sentence with no citation -- so a sentence that plainly cited [S005]
    was reported as uncited. Punctuation inside a quoted title is not a sentence boundary.
    """
    pairs = (("《", "》"), ("「", "」"), ("『", "』"), ("“", "”"), ("（", "）"),
             ("(", ")"), ('"', '"'))
    for opener, closer in pairs:
        before = text.rfind(opener, 0, index)
        if before == -1:
            continue
        if text.find(closer, before + 1, index) == -1:
            return True
    return False


def _split_paragraph(text: str) -> list[str]:
    result: list[str] = []
    start = 0
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        is_break = False

        if ch in "。！？":
            is_break = not _inside_quote_marks(text, i)
        elif ch in "!?":
            # Avoid breaking inside URLs, and inside a quoted/bracketed title: an English
            # title like "is it compatible?" was split here, orphaning the citation that
            # followed it -- the same defect the CJK branch had.
            if not _inside_url(text, i) and not _inside_quote_marks(text, i):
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


#: URL shapes that are retrieval endpoints, not documents. A JSON search API returns metadata
#: about documents; recording one as access=opened made an empty ledger audit green.
SEARCH_RECEIPT_URL_HINTS = (
    "/api/v1/documents.json", "/api/v1/documents?", "/api/posts/ids", "/api/comments/search",
    "documents.json?", "search?", "query?", "?ids=", "?q=", "?query=",
)
#: fact_key prefixes that mark a source as a tool receipt rather than a document.
SEARCH_RECEIPT_KEY_HINTS = ("collect_", "receipt", "search_", "fr_search", "run_o_read")


def is_search_receipt(source: dict[str, Any]) -> bool:
    """True when this source is a query result, not a document."""
    url = str(source.get("url") or "").lower()
    if any(hint.lower() in url for hint in SEARCH_RECEIPT_URL_HINTS):
        return True
    key = str(source.get("fact_key") or source.get("key") or "").lower()
    if any(hint.lower() in key for hint in SEARCH_RECEIPT_KEY_HINTS):
        return True
    family = str(source.get("measurement_family") or "").lower()
    return family in {"search_receipt", "tool_receipt"}


def _build_source_corpus(
    sources: dict[str, dict[str, Any]],
    claims: list[dict[str, Any]],
) -> dict[str, str]:
    corpus: dict[str, list[str]] = {sid: [] for sid in sources}
    for sid, src in sources.items():
        # `quote` is the ledger's own evidence excerpt and is exactly where a number like
        # "1000万辆" lives; leaving it out meant every figure looked missing from its own
        # source and --strict-citations flagged true facts as drift.
        for field in ("title", "locator", "note", "quote", "text", "body_preview"):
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
                for field in ("note", "locator", "quote", "about"):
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
    # Text lifted out of a PDF has no column separators: a financial table arrives as
    # "566,461,669.32501,536,958.6212.95%", where 501,536,958.62 is immediately preceded by
    # the last digit of the previous column. The boundary check above cannot succeed there.
    # For runs long enough to be unambiguous (>= 6 digits), compare digit-only haystacks --
    # `corpus_no_comma` still holds the decimal point, so it never matched.
    digits = re.sub(r"\D", "", str(token))
    if len(digits) >= 6:
        if digits in corpus_no_comma:
            return True
        if digits in re.sub(r"\D", "", corpus_text):
            return True
    return False


def _strip_citations_and_urls(text: str) -> str:
    cleaned = re.sub(
        r"\[([^\[\]\r\n]+)\]",
        lambda m: "" if citation_group(m.group(1)) else m.group(0),
        text,
    )
    return re.sub(r"https?://\S+", "", cleaned)


def _sentence_derived_markers(sentence: str) -> list[str]:
    """Derivation markers present in the sentence body (citations/URLs/emphasis removed first)."""
    cleaned = _strip_citations_and_urls(sentence)
    cleaned = re.sub(r"\*\*|__", "", cleaned)   # Markdown emphasis is markup, not a multiplication sign.
    return [marker for marker in DERIVED_MARKERS if marker in cleaned]


def _num_str(value: float) -> str:
    if math.isfinite(value) and abs(value) < 1e18 and value == int(value):
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _norm_number_key(token: str) -> str:
    text = token.replace(",", "").replace("，", "").rstrip("%％").strip()
    # Trailing zeros must not change identity: a calc receipt holds 57.6 and a manuscript
    # writes 57.60%. Without this, 106.77 matched its receipt but 57.60 and 41.30 did not,
    # and --strict-citations reported two-thirds of a sentence as unexplained.
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _number_variants(value: Any) -> set[str]:
    """Digit strings a reader might write for one computed value (thousands, rounding, 万/亿)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return set()
    if not math.isfinite(number):
        return set()
    # Two- and three-decimal roundings matter: a receipt holds 9.53868996236318 while a
    # manuscript writes "9.54%". Without these variants every rounded percentage looked
    # like an unexplained number and --strict-citations blocked an otherwise clean draft.
    # Truncation variants matter too: 5.2152... rounds to 5.22 but people write 5.21.
    out: set[str] = {
        _num_str(number),
        _num_str(round(number, 1)),
        _num_str(round(number, 2)),
        _num_str(round(number, 3)),
    }
    for digits in (1, 2, 3):
        factor = 10 ** digits
        out.add(_num_str(math.trunc(number * factor) / factor))
    for magnitude in (1, 10, 100, 1000, 10000):
        out.add(_num_str(round(number / magnitude) * magnitude))
    for scale in (1e4, 1e8):            # 万/亿 spellings: keep only specific (>=3 digit) quotients
        quotient = number / scale
        for candidate in (quotient, round(quotient, 1), round(quotient)):
            text = _num_str(candidate)
            if len(re.sub(r"\D", "", text).lstrip("0")) >= 3:
                out.add(text)
    out |= {f"{int(text):,}" for text in out if re.fullmatch(r"-?\d{4,}", text)}
    return {text for text in out if text}


def build_computed_index(calc_receipts: list[dict[str, Any]] | None) -> tuple[dict[str, dict[str, Any]], set[str]]:
    """Map computed digits -> formula metadata, plus every input source_id the receipts rely on."""
    index: dict[str, dict[str, Any]] = {}
    input_source_ids: set[str] = set()
    for receipt in calc_receipts or []:
        if not isinstance(receipt, dict):
            continue
        primary = receipt.get("primary_formula")
        scenarios = receipt.get("scenarios")
        if isinstance(scenarios, dict):
            for scenario_name, outputs in scenarios.items():
                if not isinstance(outputs, dict):
                    continue
                for formula_name, value in outputs.items():
                    for variant in _number_variants(value):
                        index.setdefault(_norm_number_key(variant), {
                            "formula": str(formula_name),
                            "scenario": str(scenario_name),
                            "value": value,
                            "primary": formula_name == primary,
                            "receipt": receipt.get("name"),
                        })
        inputs = receipt.get("inputs")
        if isinstance(inputs, dict):
            for meta in inputs.values():
                if isinstance(meta, dict) and isinstance(meta.get("source_id"), str):
                    input_source_ids.add(meta["source_id"])
    return index, input_source_ids


def _token_float(token: str) -> float | None:
    try:
        return float(token.replace(",", "").rstrip("%％"))
    except (TypeError, ValueError):
        return None


def _corpus_numbers(corpus_text: str) -> list[float]:
    numbers: list[float] = []
    for match in NUMERIC_TOKEN_RE.finditer(corpus_text or ""):
        try:
            numbers.append(float(match.group(1).replace(",", "")))
        except ValueError:
            continue
    return numbers


def detect_unit_scale(token: str, number_lists: list[list[float]]) -> int | None:
    """Return 10^k (k in -9..9) if the token is one source number rescaled, else None."""
    value = _token_float(token)
    if value is None:
        return None
    for numbers in number_lists:
        for other in numbers:
            if other == 0:
                continue
            for k in range(-9, 10):
                scaled = other * (10 ** k)
                tolerance = 1e-9 * max(abs(value), abs(scaled), 1e-12)
                if abs(value - scaled) <= tolerance:
                    return k
    return None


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
    calc_receipts: list[dict[str, Any]] | None = None,
    strict_fulltext: bool = False,
    strict_citations: bool = False,
    apply_exemptions: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    # Must run before anything calls sentence_needs_source(): the uncited-high-risk pass
    # below asks that predicate about every sentence, and setting the switch afterwards
    # (as the first attempt did) produced identical output for both flag values.
    set_exemptions(bool(apply_exemptions))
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
    corpus_numbers: dict[str, list[float]] = {}
    computed_index, computed_input_sources = build_computed_index(calc_receipts)

    body = strip_reference_section(manuscript_text)
    sentences = split_sentences(body)

    high_risk_sentences: list[dict[str, Any]] = []
    uncited_high_risk: list[dict[str, Any]] = []
    dangling_citations: list[dict[str, Any]] = []
    unreviewed_citations: list[dict[str, Any]] = []
    inaccessible_citations: list[dict[str, Any]] = []
    snippet_level_citations: list[dict[str, Any]] = []
    numeric_drift_candidates: list[dict[str, Any]] = []
    derived_numeric_check: list[dict[str, Any]] = []
    cited_source_ids: set[str] = set()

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
        # ...but a sentence the author *marked* as their own inference is not an uncited
        # factual claim: the red-team-auditor spec explicitly asks for "谁都没说过的丙" to be
        # One predicate decides whether this sentence owes a source. See
        # sentence_needs_source() for why it used to be three drifting call sites.
        needs_source, exemption = sentence_needs_source(sent)
        marked_inference = exemption == "marked_inference"
        self_referential = exemption == "self_referential"
        factual_risk = any(r in {"numeric", "date_or_year", "causal_or_absolute"} for r in reasons)
        if marked_inference:
            hr_entry["marked_inference"] = True
        if self_referential:
            hr_entry["self_referential"] = True
        if factual_risk and not citations and not needs_source:
            if self_referential:
                unreviewed_citations.append({
                    "index": idx, "text": sent, "reasons": reasons,
                    "severity": "soft", "kind": "self_referential",
                })
            # marked_inference is a full exemption: nothing to record here.
            continue
        if factual_risk and not citations:
            uncited_high_risk.append({
                "index": idx,
                "text": sent,
                "reasons": reasons,
            })

        # 2 & 3. Dangling citations, then hard vs soft (snippet/metadata) citations.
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
            cited_source_ids.add(sid)
            src = sources_by_id[sid]
            access = src.get("access")
            tier = access_tier(access)
            # A query endpoint is not a document. Counting one as full text let nine briefs
            # whose only "source" was /api/v1/documents.json report full_text_ratio=1.0 and
            # hard_pass=True -- green because there was nothing to check, not because
            # everything checked out. Red team caught it.
            receipt_only = is_search_receipt(src)
            if receipt_only and tier in {"full_text", "snippet"}:
                tier = "metadata"
            content = src.get("content")
            has_reviewed_edge = sid in reviewed_sources
            hard_reasons: list[str] = []
            if tier in {"none", "unknown"}:
                hard_reasons.append("no readable content" if tier == "none" else f"unrecognized access {access!r}")
            if content in BAD_CONTENT:
                hard_reasons.append(f"content={content}")
            # "No claim edge" is NOT the same as "unreachable". A source whose own
            # access/content says opened+valid is readable by definition; whether somebody
            # wired a claim edge to it is a review question, not an access question. Keeping
            # it hard meant a ledger that cites sources directly (no claim layer) had every
            # citation rejected — the exact trap the evidence-tier work was meant to remove.
            # It now downgrades to a soft `unreviewed_source` reason below.
            if hard_reasons:
                entry = {
                    "index": idx,
                    "source_id": sid,
                    "access": access,
                    "tier": tier,
                    "content": content,
                    "has_reviewed_edge": has_reviewed_edge,
                    "severity": "hard",
                    "reasons": hard_reasons,
                    "text": sent,
                }
                inaccessible_citations.append(entry)
                unreviewed_citations.append(entry)
            elif tier in {"snippet", "metadata"}:
                entry = {
                    "index": idx,
                    "source_id": sid,
                    "access": access,
                    "tier": tier,
                    "content": content,
                    "has_reviewed_edge": has_reviewed_edge,
                    "search_receipt": receipt_only,
                    "severity": "soft",
                    "reasons": [(f"{tier}-level evidence with a reviewed edge" if has_reviewed_edge
                                 else f"{tier}-level source with valid content (no claim edge)")],
                    "text": sent,
                }
                snippet_level_citations.append(entry)
                unreviewed_citations.append(entry)

        # 4. Numeric drift: one entry per sentence, each missing number classified.
        # A sentence the author marked as inference is *supposed* to contain numbers that no
        # source states -- that is what deriving means. Same for a sentence about this
        # manuscript ("由本稿于 2026-12-11 经匿名 token 读取"): the date is the author's own
        # retrieval time, which no cited source can possibly contain.
        # Same predicate as the uncited check: a sentence that does not owe a source cannot
        # owe it a matching number either (derived figures, the author's own retrieval dates).
        num_tokens = [] if not needs_source else _extract_numeric_tokens(sent)
        if num_tokens and valid_cited:
            missing_nums: list[str] = []
            for tok in num_tokens:
                found = any(_number_in_text(tok, source_corpus.get(sid, "")) for sid in valid_cited)
                if not found:
                    missing_nums.append(tok)
            if missing_nums:
                for sid in valid_cited:
                    if sid not in corpus_numbers:
                        corpus_numbers[sid] = _corpus_numbers(source_corpus.get(sid, ""))
                derived_markers = _sentence_derived_markers(sent)
                derived = bool(derived_markers) and len(num_tokens) >= 2
                number_status: dict[str, str] = {}
                matched_formulas: list[str] = []
                scale_hits: dict[str, int] = {}
                for token in missing_nums:
                    hit = computed_index.get(_norm_number_key(token))
                    if hit is not None:
                        if hit["formula"] not in matched_formulas:
                            matched_formulas.append(hit["formula"])
                        cites_input = any(sid in computed_input_sources for sid in valid_cited)
                        number_status[token] = "computed_ok" if cites_input else "computed_but_uncited_inputs"
                        continue
                    if derived:
                        number_status[token] = "derived_recompute_required"
                        continue
                    scale = detect_unit_scale(token, [corpus_numbers.get(sid, []) for sid in valid_cited])
                    if scale is not None:
                        number_status[token] = "unit_scale_variant"
                        scale_hits[token] = scale
                        continue
                    number_status[token] = "needs_blind_check"
                status = max(number_status.values(), key=lambda value: DRIFT_STATUS_RANK[value])
                entry = {
                    "index": idx,
                    "text": sent,
                    "cited_sources": valid_cited,
                    "numbers_in_sentence": num_tokens,
                    "missing_numbers": missing_nums,
                    "status": status,
                    "number_status": number_status,
                    "matched_formula": matched_formulas[0] if matched_formulas else None,
                    "matched_formulas": matched_formulas,
                    "derived_markers": derived_markers if derived else [],
                    "hint": DRIFT_HINTS[status],
                }
                if scale_hits:
                    entry["unit_scale_k"] = scale_hits
                # Both lists on purpose: numeric_drift_candidates is every number worth a
                # human look (including derived/unit-scaled ones), derived_numeric_check is
                # the recomputable subset. Only needs_blind_check counts as a hard defect
                # under --strict-citations, so a derived value never blocks a pass.
                numeric_drift_candidates.append(entry)
                if any(value != "needs_blind_check" for value in number_status.values()):
                    derived_numeric_check.append(entry)

    # 5. Caliber mismatches.
    caliber_mismatches = detect_caliber_mismatches(calibers) if calibers else []

    # Citation drift was a worklist that never blocked: a sentence putting "2025-12" on a
    # source that contains no 2025 at all sailed through hard_pass, and a red-team auditor
    # had to catch it by hand. Opt-in strictness keeps the default behaviour (derived and
    # unit-scale numbers are common and benign) while letting a reviewer demand that every
    # unexplained number actually appear in the source it is cited against.
    drift_hard = 0
    set_exemptions(bool(apply_exemptions))
    if strict_citations:
        drift_hard = sum(1 for row in numeric_drift_candidates
                         if row.get("status") == "needs_blind_check")

    hard_issue_count = (
        len(uncited_high_risk)
        + len(dangling_citations)
        + len(inaccessible_citations)
        + len(caliber_mismatches)
        + drift_hard
    )
    strict_pass = hard_issue_count == 0 and not snippet_level_citations
    hard_pass = strict_pass if strict_fulltext else hard_issue_count == 0

    tier_counts = {tier: 0 for tier in EVIDENCE_TIERS}
    for sid in cited_source_ids:
        tier = access_tier(sources_by_id[sid].get("access"))
        tier_counts[tier if tier in tier_counts else "none"] += 1
    cited_total = sum(tier_counts.values())

    # Two ledger ids can point at the same document (a search hit and the body fetched from
    # it). Counting both as independent support double-counts one source: the red-team
    # auditor found a sentence whose "two sources" [S001,S013] were the same tencent URL.
    # Report the redundancy so a reader cannot mistake repetition for corroboration.
    url_to_ids: dict[str, list[str]] = {}
    for sid in cited_source_ids:
        url = str(sources_by_id[sid].get("url") or "").strip()
        if url:
            url_to_ids.setdefault(url, []).append(sid)
    duplicate_url_groups = [{"url": url, "source_ids": sorted(ids)}
                            for url, ids in url_to_ids.items() if len(ids) > 1]
    distinct_cited_urls = len(url_to_ids) + sum(
        1 for sid in cited_source_ids if not str(sources_by_id[sid].get("url") or "").strip())
    hard_pass_mode = "strict_fulltext" if strict_fulltext else "hard_only"
    scope = (
        f"hard_pass mode={hard_pass_mode}. "
        "hard_pass excludes only hard defects: uncited high-risk sentences, dangling citations, "
        "inaccessible/error/login/empty sources, sources without any reviewed edge, and caliber mismatches. "
        "snippet-level citations (snippet access with a reviewed edge) are listed separately in "
        "snippet_level_citations and never raise hard_pass. strict_pass (or --strict-fulltext) additionally "
        "requires zero snippet-level citations and reproduces the old full-text-only gate. full_text_ratio and "
        "evidence_mix count distinct manuscript-cited sources by access tier (unrecognized access counts as none). "
        "Numeric drift entries are a blind-check worklist, not verdicts: computed_ok still has to be re-read "
        "against the formula and its inputs."
    )

    audit_result = {
        "ok": True,
        "schema": "research-grounding-audit-v3.1",
        "summary": {
            "total_sentences": len(sentences),
            "high_risk_sentence_count": len(high_risk_sentences),
            "uncited_high_risk_count": len(uncited_high_risk),
            "dangling_citation_count": len(dangling_citations),
            "unreviewed_citation_count": len(unreviewed_citations),
            "inaccessible_citation_count": len(inaccessible_citations),
            "snippet_level_citation_count": len(snippet_level_citations),
            "numeric_drift_candidate_count": len(numeric_drift_candidates),
            "derived_numeric_check_count": len(derived_numeric_check),
            "caliber_mismatch_count": len(caliber_mismatches),
            "cited_source_count": cited_total,
            "distinct_cited_url_count": distinct_cited_urls,
            "duplicate_url_citation_count": len(duplicate_url_groups),
            "full_text_ratio": round(tier_counts["full_text"] / cited_total, 4) if cited_total else 0.0,
            "evidence_mix": tier_counts,
            "calc_receipt_count": len(calc_receipts or []),
            "hard_pass": hard_pass,
            "strict_pass": strict_pass,
            "hard_pass_mode": hard_pass_mode,
            "scope": scope,
        },
        "flags": {
            "uncited_high_risk": uncited_high_risk,
            "dangling_citations": dangling_citations,
            "unreviewed_citations": unreviewed_citations,
            "inaccessible_citations": inaccessible_citations,
            "duplicate_url_citations": duplicate_url_groups,
            "snippet_level_citations": snippet_level_citations,
            "numeric_drift_candidates": numeric_drift_candidates,
            "derived_numeric_check": derived_numeric_check,
            "caliber_mismatches": caliber_mismatches,
        },
        "high_risk_sentences": high_risk_sentences,
    }

    # Blind Red-Team packet: deliberately omits actions, questions, delivery, and main-agent reasoning.
    red_team_packet = {
        "schema": "research-red-team-packet-v3.1",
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
        "snippet_level_citations": snippet_level_citations,
        "derived_numeric_check": derived_numeric_check,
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
    p_audit.add_argument(
        "--apply-exemptions", action="store_true",
        help=("treat a （推断：…） mark or self-referential phrasing as 'no citation "
              "needed'. Off by default: which claims the manuscript is making is the "
              "author's judgement, so the checker reports every uncited assertion."))
    p_audit.add_argument("--exemptions-manifest", default=None, metavar="PATH",
                         help="Required when --apply-exemptions is used: JSON list/object listing quote, reason, reviewer, round")
    p_audit.add_argument("--strict-citations", action="store_true",
                        help="treat unexplained numbers (drift) as hard defects too")
    p_audit.add_argument("--red-team-packet", default=None)
    p_audit.add_argument("--calc-receipt", action="append", default=None, metavar="PATH",
                         help="calc-receipt.json from research_calc_sandbox.py; repeatable, marks formula outputs computed_ok")
    p_audit.add_argument("--strict-fulltext", action="store_true",
                         help="Compatibility gate: hard_pass uses strict_pass semantics (zero snippet-level citations)")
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

        calc_receipts: list[dict[str, Any]] = []
        for receipt_path in args.calc_receipt or []:
            raw_receipt = json.loads(Path(receipt_path).read_text(encoding="utf-8-sig"))
            if not isinstance(raw_receipt, dict):
                raise ValueError(f"Calc receipt must be a JSON object: {receipt_path}")
            calc_receipts.append(raw_receipt)

        exemptions_info = None
        if getattr(args, "apply_exemptions", False):
            if not getattr(args, "exemptions_manifest", None):
                raise ValueError("--apply-exemptions requires --exemptions-manifest (RFC-0001: no silent self-exemption)")
            import hashlib
            manifest_path = Path(args.exemptions_manifest).resolve(strict=True)
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            items = manifest_data.get("exemptions") if isinstance(manifest_data, dict) else manifest_data
            if not isinstance(items, list) or not items:
                raise ValueError("Exemptions manifest must contain a non-empty exemptions array")
            for i, item in enumerate(items):
                if not isinstance(item, dict) or any(not str(item.get(k) or "").strip() for k in ("quote", "reason", "reviewer", "round")):
                    raise ValueError(f"Exemptions manifest item {i} needs quote, reason, reviewer and round")
            exemptions_info = {"path": str(manifest_path), "sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                               "exemptions": len(items)}

        audit_result, red_team_packet = run_audit(
            manuscript_text,
            state,
            calibers_data,
            calc_receipts=calc_receipts,
            strict_fulltext=args.strict_fulltext,
            strict_citations=bool(getattr(args, "strict_citations", False)),
            apply_exemptions=bool(getattr(args, "apply_exemptions", False)),
        )

        if exemptions_info is not None:
            audit_result["exemptions_manifest"] = exemptions_info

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
