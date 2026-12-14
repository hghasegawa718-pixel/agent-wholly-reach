#!/usr/bin/env python3
"""Reproducible Calculation & Tornado Sensitivity Sandbox for deep-research-loop 3.2.

Stdlib-only, UTF-8 safe on Windows. Evaluates structured calculation specs using
a strict Python AST whitelist (no eval/exec/imports/attribute access), computes
Base / Bear / Bull scenarios and One-at-a-Time (OAT) Tornado Sensitivity, verifies
源化绑定 (source_id) 与**主题/数值一致性** on every input, and emits
calc-receipt.json, sensitivity-table.md, and a pure-Python tornado.svg chart.

Grounding model (defect 1803):
  ``all_inputs_grounded`` only answered "有没有 source_id"。 把汇率绑到一条 B 站评论
  分析的 source_id 上同样能通过，所以现在每个 input 额外做两项校验：

  * ``topic_overlap``：input 的变量名 / unit / locator / metric 与 source 的
    title + locator + note（url 指向本地文件且 < 2MB 时再加文件正文）做
    中文 2-gram + 英文词 的 Jaccard 重合度；
  * ``value_found``：数值（含千分位、去尾零与 10^k 缩放形式，k ∈ [-6, 6]）
    是否真的出现在该 source 的目标串里。

  status 四态：``verified`` / ``weak_topic`` / ``value_conflict`` / ``source_missing``。
  spec 里可用 ``"topic_exempt": true`` 显式豁免主题校验（常量假设），但会被列进
  ``topic_exempt_inputs`` 让读者看见。安全面（AST 白名单、Pow 上限、非有限结果
  拦截）与本校验完全解耦，未做任何放松。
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
import ast
import hashlib
import html
import json
import math
import operator
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse


SCHEMA_VERSION = "drl-calc-receipt-v1"
GROUNDING_SCHEMA = "drl-calc-grounding-v1"

DEFAULT_MIN_TOPIC_OVERLAP = 0.15
LOCAL_REF_MAX_BYTES = 2 * 1024 * 1024

SAFE_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

SAFE_UNARYOPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

SAFE_FUNCS: dict[str, Any] = {
    "min": min,
    "max": max,
    "abs": abs,
    "round": round,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "sqrt": math.sqrt,
    "pow": math.pow,
}

# CJK runs (BMP ext-A + unified + compatibility ideographs) and latin words.
_CJK_RUN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+")
_LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")


class UnsafeExpressionError(ValueError):
    """Raised when an expression violates the strict AST arithmetic whitelist."""


def safe_eval_expr(expr: str, env: dict[str, float]) -> float:
    if not isinstance(expr, str) or not expr.strip():
        raise UnsafeExpressionError("Expression must be a non-empty string.")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError as exc:
        raise UnsafeExpressionError(f"Syntax error in expression {expr!r}: {exc}") from exc

    val = _eval_node(tree.body, env)
    if not isinstance(val, (int, float)) or isinstance(val, bool) or math.isnan(val) or math.isinf(val):
        raise UnsafeExpressionError(f"Expression {expr!r} produced non-finite result: {val!r}")
    return float(val)


def _eval_node(node: ast.AST, env: dict[str, float]) -> float:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        raise UnsafeExpressionError(f"Disallowed constant type: {type(node.value).__name__}")

    if isinstance(node, ast.Name):
        if not isinstance(node.ctx, ast.Load):
            raise UnsafeExpressionError("Only variable reads are allowed.")
        if node.id.startswith("__"):
            raise UnsafeExpressionError(f"Disallowed dunder identifier: {node.id}")
        if node.id not in env:
            raise UnsafeExpressionError(f"Unknown variable: {node.id}")
        return float(env[node.id])

    if isinstance(node, ast.UnaryOp):
        op_fn = SAFE_UNARYOPS.get(type(node.op))
        if op_fn is None:
            raise UnsafeExpressionError(f"Disallowed unary operator: {type(node.op).__name__}")
        return float(op_fn(_eval_node(node.operand, env)))

    if isinstance(node, ast.BinOp):
        op_fn = SAFE_BINOPS.get(type(node.op))
        if op_fn is None:
            raise UnsafeExpressionError(f"Disallowed binary operator: {type(node.op).__name__}")
        left = _eval_node(node.left, env)
        right = _eval_node(node.right, env)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise UnsafeExpressionError(f"Exponent too large: {right}")
        try:
            return float(op_fn(left, right))
        except ZeroDivisionError as exc:
            raise UnsafeExpressionError("Division by zero in expression.") from exc

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise UnsafeExpressionError("Attribute/indirect function calls are disallowed.")
        fname = node.func.id
        if fname not in SAFE_FUNCS:
            raise UnsafeExpressionError(f"Disallowed function call: {fname}")
        if node.keywords:
            raise UnsafeExpressionError("Keyword arguments are not allowed in formula calls.")
        args = [_eval_node(arg, env) for arg in node.args]
        if fname == "pow" and len(args) >= 2 and abs(args[1]) > 1000:
            raise UnsafeExpressionError(f"Exponent too large: {args[1]}")
        try:
            return float(SAFE_FUNCS[fname](*args))
        except (TypeError, ValueError, OverflowError) as exc:
            raise UnsafeExpressionError(f"Error calling {fname}: {exc}") from exc

    raise UnsafeExpressionError(f"Disallowed AST node: {type(node).__name__}")


def evaluate_formulas(
    formulas: list[dict[str, Any]], input_values: dict[str, float]
) -> dict[str, float]:
    env = dict(input_values)
    outputs: dict[str, float] = {}
    for f in formulas:
        name = str(f["name"]).strip()
        expr = str(f["expr"])
        if not name or name.startswith("__"):
            raise UnsafeExpressionError(f"Invalid formula name: {name!r}")
        res = safe_eval_expr(expr, env)
        env[name] = res
        outputs[name] = res
    return outputs


# ---------------------------------------------------------------------------
# Topic / value grounding (defect 1803: source_id 只查存在性是不够的)
# ---------------------------------------------------------------------------


def topic_tokens(text: Any) -> set[str]:
    """中文按 2-gram 切、英文按 ``[A-Za-z]{2,}`` 切并小写，返回去重 token 集合。

    只保留双向（中/英）词面 token：数字与标点不参与，避免 "7.1042" 这类数值
    假性提高主题重合度（数值另有 ``value_found`` 单独校验）。
    """
    if not isinstance(text, str) or not text.strip():
        return set()
    lowered = text.lower()
    tokens: set[str] = set()
    for run in _CJK_RUN_RE.findall(lowered):
        if len(run) < 2:
            continue
        for idx in range(len(run) - 1):
            tokens.add(run[idx : idx + 2])
    tokens.update(_LATIN_WORD_RE.findall(lowered))
    return tokens


def jaccard_overlap(left: set[str], right: set[str]) -> float:
    """Jaccard 重合度，返回 0..1（空集按 0 处理）。"""
    if not left or not right:
        return 0.0
    union = left | right
    if not union:
        return 0.0
    return round(len(left & right) / len(union), 6)


def _plain_number_forms(value: float) -> set[str]:
    """单个数量级下的可比字面量：整数 / 去尾零小数 / 千分位。"""
    forms: set[str] = set()
    if not math.isfinite(value) or abs(value) >= 1e18:
        return forms
    rounded = round(value, 10)
    if rounded == int(rounded) and abs(rounded) < 1e15:
        text = str(int(rounded))
    else:
        text = f"{rounded:.10f}".rstrip("0").rstrip(".")
    if not text or text == "-0":
        text = "0"
    forms.add(text)
    if abs(rounded) >= 1000 and "." not in text:
        forms.add(f"{int(rounded):,}")
    if "." in text:
        stripped = text.rstrip("0").rstrip(".")
        if stripped:
            forms.add(stripped)
    return forms


def number_forms(value: Any) -> set[str]:
    """数值的全部可比字面量：含千分位、去尾零，以及 10^k 缩放（k ∈ [-6, 6]）。

    缩放是为了容忍单位口径差异（元 / 万元 / 亿元、% / ‰）。
    """
    try:
        base = float(value)
    except (TypeError, ValueError):
        return set()
    if not math.isfinite(base):
        return set()
    forms: set[str] = set()
    for exponent in range(-6, 7):
        try:
            scaled = base * (10.0**exponent)
        except OverflowError:  # pragma: no cover - float pow does not raise here
            continue
        forms |= _plain_number_forms(scaled)
    return forms


def value_in_text(value: Any, text: str) -> bool:
    """数值是否以"独立数字"的形态出现在 text 里（前后不得紧邻数字或小数点）。"""
    if not isinstance(text, str) or not text:
        return False
    forms = number_forms(value)
    if not forms:
        return False
    alternatives = "|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True))
    # Non-capturing group is mandatory: without it the lookarounds would bind to the
    # first/last alternative only, so "12" would happily match inside "1200".
    pattern = rf"(?<![\d.])(?:{alternatives})(?![\d])"
    return re.search(pattern, text) is not None


def _as_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _read_text_lenient(path: Path) -> str:
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except (UnicodeDecodeError, OSError):
            continue
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def local_reference_text(url: Any, base_dir: Path | None) -> str:
    """url 若不是 http(s)，按本地文件处理：存在且 < 2MB 时读正文（UTF-8 → GB18030）。"""
    raw = _as_text(url)
    if not raw:
        return ""
    # Windows 盘符 (C:\x) / UNC (\\host\share) 会被 urlparse 当成 scheme "c"，先挡掉。
    if not (re.match(r"^[A-Za-z]:[\\/]", raw) or raw.startswith("\\\\")):
        parsed = urlparse(raw)
        scheme = (parsed.scheme or "").lower()
        if scheme and scheme not in {"file"}:
            return ""
        if scheme == "file":
            raw = unquote(parsed.path)
            if re.match(r"^/[A-Za-z]:", raw):  # file:///C:/x -> C:/x
                raw = raw[1:]
    if not raw:
        return ""
    candidates = [Path(raw)]
    if not Path(raw).is_absolute() and base_dir is not None:
        candidates.append(base_dir / raw)
    for candidate in candidates:
        try:
            if not candidate.is_file():
                continue
            if candidate.stat().st_size >= LOCAL_REF_MAX_BYTES:
                continue
            text = _read_text_lenient(candidate)
            if text:
                return text
        except OSError:
            continue
    return ""


def source_reference_text(source: dict[str, Any], base_dir: Path | None = None) -> str:
    """source 的目标串：title + locator + note（+ 本地文件正文）。"""
    parts = [
        _as_text(source.get("title")),
        _as_text(source.get("locator")),
        _as_text(source.get("note")),
        local_reference_text(source.get("url"), base_dir),
    ]
    return " ".join(part for part in parts if part)


def load_state_sources(state: Any) -> dict[str, dict[str, Any]]:
    """把 ``state["sources"]``（list 或 id->dict 映射）归一化成 id -> source。"""
    raw = state.get("sources") if isinstance(state, dict) else state
    sources: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        for sid, item in raw.items():
            if isinstance(sid, str) and isinstance(item, dict):
                merged = dict(item)
                merged.setdefault("id", sid)
                sources[sid.strip()] = merged
    elif isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = item.get("id")
            if isinstance(sid, str) and sid.strip():
                sources[sid.strip()] = item
    return sources


def check_input_grounding(
    name: str,
    meta: dict[str, Any],
    sources: dict[str, dict[str, Any]],
    *,
    min_topic_overlap: float = DEFAULT_MIN_TOPIC_OVERLAP,
    base_dir: Path | None = None,
    text_cache: dict[str, str] | None = None,
) -> dict[str, Any]:
    """对单个 input 做 in_state / topic_overlap / value_found 三项校验。"""
    raw_sid = meta.get("source_id")
    sid = raw_sid.strip() if isinstance(raw_sid, str) else ""
    topic_exempt = bool(meta.get("topic_exempt"))

    query_tokens = topic_tokens(
        " ".join(
            _as_text(part) for part in (name, meta.get("unit"), meta.get("locator"), meta.get("metric"))
        )
    )

    entry: dict[str, Any] = {
        "source_id": sid or None,
        "in_state": False,
        "topic_overlap": 0.0,
        "topic_coverage": 0.0,
        "value_found": False,
        "status": "source_missing",
        "source_title": None,
        "matched_terms": [],
        "topic_exempt": topic_exempt,
    }

    # A declared constant (seconds per video, monthly video count) has no source by design.
    # `topic_exempt` used to只豁免主题, so these仍报 source_missing and dragged
    # all_inputs_verified to False — which made the flag useless for the exact case it was
    # introduced for. Exempt-without-source is now its own status and is listed separately.
    if topic_exempt and not sid:
        entry.update(status="constant_exempt", reason="topic_exempt 且未绑定来源（常量假设）")
        return entry

    try:
        value = float(meta.get("value"))
    except (TypeError, ValueError):
        value = float("nan")
    value_text = fmt_num(value) if math.isfinite(value) else str(meta.get("value"))

    if not sid:
        entry["reason"] = "spec 未绑定 source_id，无法溯源"
        return entry

    source = sources.get(sid)
    if source is None:
        entry["reason"] = f"state.sources 中不存在 {sid}"
        return entry

    entry["in_state"] = True
    entry["source_title"] = _as_text(source.get("title")) or None

    if text_cache is None:
        text_cache = {}
    target_text = text_cache.get(sid)
    if target_text is None:
        target_text = source_reference_text(source, base_dir)
        text_cache[sid] = target_text

    target_tokens = topic_tokens(target_text)
    overlap = jaccard_overlap(query_tokens, target_tokens)
    value_found = value_in_text(value, target_text) if math.isfinite(value) else False
    shared = query_tokens & target_tokens

    entry["topic_overlap"] = overlap
    # 辅助诊断：查询词有多少被来源覆盖（Jaccard 会被长标题稀释，coverage 不会）。
    entry["topic_coverage"] = round(len(shared) / len(query_tokens), 6) if query_tokens else 0.0
    entry["value_found"] = value_found
    entry["matched_terms"] = sorted(shared, key=lambda token: (-len(token), token))[:8]

    title_hint = entry["source_title"] or "(无 title)"
    metric_hint = _as_text(meta.get("metric"))
    subject = f"「{name}」" + (f"（metric={metric_hint}）" if metric_hint else "")

    if topic_exempt:
        if value_found:
            entry["status"] = "verified"
            entry["reason"] = f"topic_exempt 豁免主题校验；数值 {value_text} 在来源 {sid} 中命中"
        else:
            entry["status"] = "value_conflict"
            entry["reason"] = (
                f"topic_exempt 只豁免主题：数值 {value_text} 仍未在来源 {sid}《{title_hint}》中找到"
            )
        return entry

    if overlap < min_topic_overlap:
        entry["status"] = "weak_topic"
        entry["reason"] = (
            f"主题重合度 {overlap:.2f} < 阈值 {min_topic_overlap:.2f}：来源 {sid}"
            f"《{title_hint}》与变量{subject}语义对不上，疑似把不同主题的数据绑到同一 source_id"
        )
        return entry

    if not value_found:
        entry["status"] = "value_conflict"
        entry["reason"] = (
            f"主题吻合（{overlap:.2f} ≥ {min_topic_overlap:.2f}）但数值 {value_text} "
            f"未出现在来源 {sid}《{title_hint}》中（已尝试千分位、去尾零与 10^-6..10^6 缩放）"
        )
        return entry

    entry["status"] = "verified"
    entry["reason"] = f"来源存在、主题重合度达标、数值 {value_text} 在来源 {sid} 中命中"
    return entry


def build_grounding(
    inputs: dict[str, dict[str, Any]],
    state: Any,
    *,
    min_topic_overlap: float = DEFAULT_MIN_TOPIC_OVERLAP,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """对 spec 的全部 input 建立 grounding 块（含 unverified / topic_exempt 名单）。"""
    sources = load_state_sources(state)
    text_cache: dict[str, str] = {}
    grounding: dict[str, dict[str, Any]] = {}
    unverified_inputs: list[str] = []
    topic_exempt_inputs: list[str] = []
    status_counts: dict[str, int] = {}

    for name, meta in inputs.items():
        entry = check_input_grounding(
            name,
            meta,
            sources,
            min_topic_overlap=min_topic_overlap,
            base_dir=base_dir,
            text_cache=text_cache,
        )
        grounding[name] = entry
        status_counts[entry["status"]] = status_counts.get(entry["status"], 0) + 1
        if entry.get("topic_exempt"):
            topic_exempt_inputs.append(name)
        # `constant_exempt` is a *declared* constant, not an unverified input: it is
        # already listed in topic_exempt_inputs for the reader to inspect.
        if entry["status"] not in ("verified", "constant_exempt"):
            unverified_inputs.append(name)

    return {
        "grounding": grounding,
        "unverified_inputs": unverified_inputs,
        "topic_exempt_inputs": topic_exempt_inputs,
        "status_counts": status_counts,
    }


def fmt_num(val: float) -> str:
    av = abs(val)
    if av == 0:
        return "0"
    if av >= 1e9:
        return f"{val / 1e9:,.3f}B"
    if av >= 1e6:
        return f"{val / 1e6:,.3f}M"
    if av >= 1e3:
        return f"{val:,.2f}"
    if av >= 1:
        return f"{val:,.4f}".rstrip("0").rstrip(".")
    return f"{val:.6g}"


def render_tornado_svg(
    spec_name: str,
    primary_name: str,
    primary_unit: str,
    base_val: float,
    tornado_rows: list[dict[str, Any]],
) -> str:
    width = 900
    row_h = 40
    pad_l, pad_r, pad_t, pad_b = 200, 120, 68, 52
    n_rows = max(1, len(tornado_rows))
    height = pad_t + n_rows * row_h + pad_b
    plot_w = width - pad_l - pad_r

    unit_suffix = f" ({primary_unit})" if primary_unit else ""
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">',
        f'  <rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'  <text x="24" y="28" font-size="16" font-weight="700" fill="#0f172a">Tornado Sensitivity: {html.escape(spec_name)}</text>',
        f'  <text x="24" y="47" font-size="12" fill="#475569">Primary metric: {html.escape(primary_name)}{html.escape(unit_suffix)} | Base = {html.escape(fmt_num(base_val))}</text>',
        f'  <rect x="{width - 250}" y="18" width="12" height="12" fill="#f97316" rx="2"/>',
        f'  <text x="{width - 232}" y="28" font-size="11" fill="#334155">Low input</text>',
        f'  <rect x="{width - 145}" y="18" width="12" height="12" fill="#0ea5e9" rx="2"/>',
        f'  <text x="{width - 127}" y="28" font-size="11" fill="#334155">High input</text>',
    ]

    if not tornado_rows:
        lines.append(
            f'  <text x="{width / 2:.1f}" y="{height / 2:.1f}" text-anchor="middle" font-size="13" fill="#64748b">No inputs with low/high bounds for Tornado sensitivity.</text>'
        )
        lines.append("</svg>")
        return "\n".join(lines) + "\n"

    all_vals = [base_val]
    for r in tornado_rows:
        all_vals.extend([r["low_output"], r["high_output"]])
    min_v = min(all_vals)
    max_v = max(all_vals)
    if max_v == min_v:
        min_v -= 1.0
        max_v += 1.0
    span = max_v - min_v
    min_v -= span * 0.08
    max_v += span * 0.08
    span = max_v - min_v

    def x_of(v: float) -> float:
        return pad_l + ((v - min_v) / span) * plot_w

    base_x = x_of(base_val)
    plot_bottom = pad_t + n_rows * row_h

    # Vertical gridlines
    for step in range(5):
        gv = min_v + span * step / 4.0
        gx = x_of(gv)
        lines.append(
            f'  <line x1="{gx:.1f}" y1="{pad_t}" x2="{gx:.1f}" y2="{plot_bottom}" stroke="#e2e8f0" stroke-width="1"/>'
        )
        lines.append(
            f'  <text x="{gx:.1f}" y="{plot_bottom + 18}" text-anchor="middle" font-size="10" fill="#64748b">{html.escape(fmt_num(gv))}</text>'
        )

    # Bars
    for idx, r in enumerate(tornado_rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        bar_h = 20.0
        by = cy - bar_h / 2.0

        # Parameter label
        lines.append(
            f'  <text x="{pad_l - 12}" y="{cy + 4:.1f}" text-anchor="end" font-size="12" font-weight="600" fill="#1e293b">{html.escape(r["input"])}</text>'
        )

        low_x = x_of(r["low_output"])
        high_x = x_of(r["high_output"])

        # Low-input bar (from base to low_output)
        lx0, lw = min(base_x, low_x), max(2.0, abs(low_x - base_x))
        lines.append(
            f'  <rect x="{lx0:.1f}" y="{by:.1f}" width="{lw:.1f}" height="{bar_h:.1f}" fill="#f97316" rx="2">'
            f'<title>{html.escape(r["input"])} low ({r["low_input"]}): {fmt_num(r["low_output"])}</title></rect>'
        )
        # High-input bar (from base to high_output)
        hx0, hw = min(base_x, high_x), max(2.0, abs(high_x - base_x))
        lines.append(
            f'  <rect x="{hx0:.1f}" y="{by:.1f}" width="{hw:.1f}" height="{bar_h:.1f}" fill="#0ea5e9" rx="2">'
            f'<title>{html.escape(r["input"])} high ({r["high_input"]}): {fmt_num(r["high_output"])}</title></rect>'
        )

        # Swing annotation on right side
        rightmost = max(low_x, high_x, base_x)
        lines.append(
            f'  <text x="{rightmost + 8:.1f}" y="{cy + 4:.1f}" font-size="10" fill="#334155">swing: {html.escape(fmt_num(r["swing"]))}</text>'
        )

    # Base vertical line on top
    lines.append(
        f'  <line x1="{base_x:.1f}" y1="{pad_t - 6}" x2="{base_x:.1f}" y2="{plot_bottom + 4}" stroke="#0f172a" stroke-width="1.8" stroke-dasharray="4,3"/>'
    )
    lines.append(
        f'  <text x="{base_x:.1f}" y="{pad_t - 10}" text-anchor="middle" font-size="10" font-weight="700" fill="#0f172a">Base ({html.escape(fmt_num(base_val))})</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def _grounding_warning_lines(
    name: str,
    meta: dict[str, Any],
    entry: dict[str, Any],
    min_topic_overlap: float,
) -> list[str]:
    """非 verified 输入对应的 ``> **警告**`` 块（把 source 标题摊开给人看）。"""
    status = entry.get("status")
    title = entry.get("source_title") or "(state 里没有这条来源)"
    sid = entry.get("source_id") or "(未绑定)"
    unit = meta.get("unit") or "—"
    locator = meta.get("locator") or "—"
    metric = meta.get("metric") or "—"
    overlap = float(entry.get("topic_overlap") or 0.0)
    matched = entry.get("matched_terms") or []
    matched_txt = f"命中词：{', '.join(matched)}" if matched else "命中词：无（完全没有共同词面）"

    if status == "weak_topic":
        return [
            f"> **警告**：`{name}` 的 `source_id` `{sid}` 指的是《{title}》，与变量「{name}」"
            f"（metric=`{metric}`, unit=`{unit}`, locator=`{locator}`）的主题重合度只有 "
            f"**{overlap:.2f}**（阈值 {min_topic_overlap:.2f}）。",
            f"> {matched_txt}。这通常意味着数值绑错了来源（例如把汇率绑到 B 站评论分析上）。"
            f"请改绑真正记录该数值的一手来源；若它确实是常量假设，请在该 input 上写 `\"topic_exempt\": true` 并说明理由。",
            "",
        ]
    if status == "value_conflict":
        if entry.get("topic_exempt"):
            return [
                f"> **警告**：`{name}` 已用 `topic_exempt` 跳过主题校验，但数值 "
                f"`{fmt_num(float(meta['value']))}` 在来源 `{sid}`《{title}》里找不到"
                f"（已尝试千分位、去尾零与 10^-6..10^6 缩放）。",
                f"> 常量假设也要能追溯到出处：请把该常量写进来源正文，或补 `locator`={locator} 指向具体位置。",
                "",
            ]
        return [
            f"> **警告**：`{name}` 的主题是吻合的（重合度 **{overlap:.2f}** ≥ {min_topic_overlap:.2f}，"
            f"来源 `{sid}`《{title}》），但数值 `{fmt_num(float(meta['value']))}` 在来源文本里找不到"
            f"（已尝试千分位、去尾零与 10^-6..10^6 缩放）。",
            f"> {matched_txt}。可能是单位/口径不一致（元 vs 万元、% vs 百分点）或数字抄错，"
            f"交付前必须回到 `locator`={locator} 处核对。",
            "",
        ]
    return [
        f"> **警告**：`{name}` 的 `source_id` `{sid}` 在 `state.sources` 中不存在，无法校验主题与数值。",
        f"> 补齐来源登记，或确认 id 拼写（来源标题：{title}）。",
        "",
    ]


def render_sensitivity_markdown(receipt: dict[str, Any]) -> str:
    grounding: dict[str, Any] = receipt.get("grounding") or {}
    grounding_enabled = bool(receipt.get("grounding_enabled"))
    min_overlap = float(receipt.get("min_topic_overlap") or DEFAULT_MIN_TOPIC_OVERLAP)
    inputs: dict[str, Any] = receipt.get("inputs") or {}

    lines = [
        f"# 可复现计算与敏感性分析：{receipt['name']}",
        "",
        f"- **生成时间**: `{receipt['generated_at']}`",
        f"- **Spec SHA-256**: `{receipt['spec_sha256']}`",
        f"- **主指标公式**: `{receipt['primary_formula']}`",
        f"- **输入溯源校验**: `{'全部已绑定 source_id' if receipt['all_inputs_grounded'] else '存在未绑定来源输入: ' + ', '.join(receipt['ungrounded_inputs'])}`",
    ]

    if grounding_enabled:
        unverified = receipt.get("unverified_inputs") or []
        if receipt.get("all_inputs_verified"):
            lines.append(
                f"- **主题/数值一致性校验**: `全部 verified`（state: `{receipt.get('state_path')}`，阈值 {min_overlap:.2f}）"
            )
        else:
            summary_bits = ", ".join(
                f"{name}={grounding.get(name, {}).get('status')}" for name in unverified
            )
            lines.append(
                f"- **主题/数值一致性校验**: `{len(unverified)}/{len(inputs)} 未通过`（{summary_bits}）"
                f"（state: `{receipt.get('state_path')}`，阈值 {min_overlap:.2f}）"
            )
    else:
        lines.append(
            "- **主题/数值一致性校验**: `未启用`（未提供 `--state`，只检查了 source_id 是否存在）"
        )

    exempt = receipt.get("topic_exempt_inputs") or []
    if exempt:
        lines.append(
            f"- **主题校验豁免（`topic_exempt`）**: `{', '.join(exempt)}` —— 这些输入按常量假设处理，未做主题一致性校验"
        )
    lines.append("")

    if receipt["ungrounded_inputs"]:
        lines.extend(
            [
                f"> **警告**: 以下输入缺少 `source_id` 溯源绑定：`{', '.join(receipt['ungrounded_inputs'])}`。在正式研究报告中引用前必须补齐原始出处。",
                "",
            ]
        )

    lines.extend(
        [
            "## 1. 输入参数与溯源登记",
            "",
            "| 参数 | 基准值 (Base) | 低值 (Bear) | 高值 (Bull) | 单位 | 来源 ID | 定位 | 截止日期 | 溯源状态 | 主题重合度 |",
            "| --- | ---: | ---: | ---: | --- | --- | --- | --- | --- | ---: |",
        ]
    )
    for name, meta in inputs.items():
        low_s = fmt_num(meta["low"]) if meta.get("low") is not None else "—"
        high_s = fmt_num(meta["high"]) if meta.get("high") is not None else "—"
        src = meta.get("source_id") or "**MISSING**"
        entry = grounding.get(name) or {}
        if grounding_enabled:
            status_cell = f"`{entry.get('status')}`"
            if entry.get("topic_exempt"):
                status_cell += " (exempt)"
            overlap_cell = f"{float(entry.get('topic_overlap') or 0.0):.2f}"
        else:
            status_cell = "未校验"
            overlap_cell = "—"
        lines.append(
            f"| `{name}` | {fmt_num(meta['value'])} | {low_s} | {high_s} | {meta.get('unit', '')} | `{src}` | {meta.get('locator', '')} | {meta.get('as_of', '')} | {status_cell} | {overlap_cell} |"
        )
    lines.append("")

    if grounding_enabled:
        problems = [
            name for name in inputs if (grounding.get(name) or {}).get("status") != "verified"
        ]
        if problems:
            lines.extend(
                [
                    "### 1.1 溯源一致性告警（source_id 存在 ≠ 来源正确）",
                    "",
                    "以下输入的 `source_id` 虽然能在 state 里找到，但主题或数值对不上。"
                    "这类错误在旧版 `all_inputs_grounded` 下会静默通过，交付前必须逐条处理。",
                    "",
                ]
            )
            for name in problems:
                lines.extend(
                    _grounding_warning_lines(name, inputs[name], grounding.get(name) or {}, min_overlap)
                )

    lines.extend(
        [
            "## 2. 情景测算结果（Bear / Base / Bull）",
            "",
            "| 公式名 | 表达式 | Bear | Base | Bull | 单位 |",
            "| --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for f in receipt["formulas"]:
        fname = f["name"]
        star = " ★" if fname == receipt["primary_formula"] else ""
        lines.append(
            f"| `{fname}`{star} | `{f['expr']}` | {fmt_num(receipt['scenarios']['bear'][fname])} | "
            f"{fmt_num(receipt['scenarios']['base'][fname])} | {fmt_num(receipt['scenarios']['bull'][fname])} | {f.get('unit', '')} |"
        )
    lines.append("")

    lines.extend(
        [
            f"## 3. 单变量龙卷风敏感性（OAT Tornado，针对 `{receipt['primary_formula']}`）",
            "",
            "![龙卷风敏感性图](tornado.svg)",
            "",
            "| 排名 | 输入参数 | 低值输出 | 高值输出 | 波动幅度 (Swing) | 相对基准波动 % |",
            "| ---: | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for idx, row in enumerate(receipt["tornado"], start=1):
        pct = f"{row['pct_swing_vs_base']:.2f}%" if row["pct_swing_vs_base"] is not None else "N/A"
        lines.append(
            f"| {idx} | `{row['input']}` | {fmt_num(row['low_output'])} | {fmt_num(row['high_output'])} | {fmt_num(row['swing'])} | {pct} |"
        )
    lines.append("")
    return "\n".join(lines)


def run_calc_sandbox(
    spec_path: Path,
    output_dir: Path,
    state_path: Path | None = None,
    min_topic_overlap: float = DEFAULT_MIN_TOPIC_OVERLAP,
) -> dict[str, Any]:
    try:
        min_topic_overlap = float(min_topic_overlap)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"--min-topic-overlap must be a number, got {min_topic_overlap!r}") from exc
    if not math.isfinite(min_topic_overlap) or not (0.0 <= min_topic_overlap <= 1.0):
        raise ValueError(f"--min-topic-overlap must be within [0, 1], got {min_topic_overlap}")

    raw_bytes = spec_path.read_bytes()
    spec_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    spec = json.loads(raw_bytes.decode("utf-8"))

    name = str(spec.get("name") or spec_path.stem)
    inputs_raw: dict[str, dict[str, Any]] = spec.get("inputs") or {}
    formulas: list[dict[str, Any]] = spec.get("formulas") or []

    if not inputs_raw or not formulas:
        raise ValueError("Spec must define non-empty 'inputs' and 'formulas'.")

    # Normalize every input into the full dict shape so all downstream renderers
    # (markdown table, tornado, receipt) can assume meta["value"]/get() safely.
    # Accepts scalars, {"value": x}, or full grounded dicts.
    normalized_inputs: dict[str, dict[str, Any]] = {}
    for _k, _meta in inputs_raw.items():
        if isinstance(_meta, dict):
            _d = dict(_meta)
            if "value" not in _d:
                raise ValueError(f"Input {_k!r} is a dict but has no 'value' key")
        else:
            _d = {"value": _meta}
        try:
            float(_d["value"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Input {_k!r} has non-numeric value {_d['value']!r}") from exc
        normalized_inputs[_k] = _d
    inputs_raw = normalized_inputs
    spec["inputs"] = inputs_raw

    base_inputs: dict[str, float] = {}
    bear_inputs: dict[str, float] = {}
    bull_inputs: dict[str, float] = {}
    ungrounded_inputs: list[str] = []

    for key, meta in inputs_raw.items():
        if key.startswith("__"):
            raise UnsafeExpressionError(f"Invalid input name: {key!r}")
        # Accept three input shapes (robustness fix):
        #   1) bare scalar:            {"a": 2}
        #   2) minimal dict:           {"a": {"value": 2}}
        #   3) full grounded dict:     {"a": {"value": 2, "low": 1, "high": 3, "source_id": "S1"}}
        if isinstance(meta, dict):
            if "value" not in meta:
                raise ValueError(f"Input {key!r} is a dict but has no 'value' key")
            raw_val = meta["value"]
        else:
            raw_val = meta  # scalar number / numeric string
        try:
            val = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Input {key!r} has non-numeric value {raw_val!r}") from exc
        low = val
        high = val
        src_id = None
        if isinstance(meta, dict):
            try:
                low = float(meta["low"]) if meta.get("low") is not None else val
                high = float(meta["high"]) if meta.get("high") is not None else val
            except (TypeError, ValueError):
                low, high = val, val
            src_id = meta.get("source_id")
        base_inputs[key] = val
        bear_inputs[key] = low
        bull_inputs[key] = high
        if not isinstance(src_id, str) or not src_id.strip():
            ungrounded_inputs.append(key)

    base_out = evaluate_formulas(formulas, base_inputs)
    bear_out = evaluate_formulas(formulas, bear_inputs)
    bull_out = evaluate_formulas(formulas, bull_inputs)

    primary_meta = next((f for f in formulas if f.get("primary")), formulas[0])
    primary_name = str(primary_meta["name"])
    primary_unit = str(primary_meta.get("unit") or "")
    base_primary = base_out[primary_name]

    # One-at-a-time (OAT) Tornado Sensitivity
    tornado: list[dict[str, Any]] = []
    for key, meta in inputs_raw.items():
        if meta.get("low") is None and meta.get("high") is None:
            continue
        low_in = float(meta["low"]) if meta.get("low") is not None else base_inputs[key]
        high_in = float(meta["high"]) if meta.get("high") is not None else base_inputs[key]
        if low_in == high_in:
            continue

        low_env = dict(base_inputs)
        low_env[key] = low_in
        low_primary = evaluate_formulas(formulas, low_env)[primary_name]

        high_env = dict(base_inputs)
        high_env[key] = high_in
        high_primary = evaluate_formulas(formulas, high_env)[primary_name]

        swing = abs(high_primary - low_primary)
        pct_swing = round(100.0 * swing / abs(base_primary), 3) if base_primary != 0 else None
        tornado.append(
            {
                "input": key,
                "base_input": base_inputs[key],
                "low_input": low_in,
                "high_input": high_in,
                "low_output": low_primary,
                "high_output": high_primary,
                "delta_low": low_primary - base_primary,
                "delta_high": high_primary - base_primary,
                "swing": swing,
                "pct_swing_vs_base": pct_swing,
                "source_id": meta.get("source_id"),
            }
        )

    tornado.sort(key=lambda r: (r["swing"], r["input"]), reverse=True)

    # Topic + value consistency grounding (defect 1803). Opt-in via --state so that
    # pure sensitivity runs without a research state keep working unchanged.
    state: dict[str, Any] | None = None
    if state_path is not None:
        state_path = Path(state_path)
        state = json.loads(state_path.read_text(encoding="utf-8-sig"))
        if not isinstance(state, dict):
            raise ValueError(f"State file must be a JSON object: {state_path}")

    grounding: dict[str, Any] = {}
    unverified_inputs: list[str] = []
    topic_exempt_inputs: list[str] = []
    grounding_status_counts: dict[str, int] = {}
    all_inputs_verified: bool | None = None
    if state is not None:
        grounding_result = build_grounding(
            inputs_raw,
            state,
            min_topic_overlap=min_topic_overlap,
            base_dir=Path(state_path).resolve().parent if state_path is not None else None,
        )
        grounding = grounding_result["grounding"]
        unverified_inputs = grounding_result["unverified_inputs"]
        topic_exempt_inputs = grounding_result["topic_exempt_inputs"]
        grounding_status_counts = grounding_result["status_counts"]
        all_inputs_verified = not unverified_inputs

    grounding_warnings = [
        {
            "input": input_name,
            "status": grounding.get(input_name, {}).get("status"),
            "source_id": grounding.get(input_name, {}).get("source_id"),
            "source_title": grounding.get(input_name, {}).get("source_title"),
            "topic_overlap": grounding.get(input_name, {}).get("topic_overlap"),
            "value_found": grounding.get(input_name, {}).get("value_found"),
            "reason": grounding.get(input_name, {}).get("reason"),
        }
        for input_name in unverified_inputs
    ]

    receipt = {
        "schema": SCHEMA_VERSION,
        "grounding_schema": GROUNDING_SCHEMA,
        "name": name,
        "spec_path": str(spec_path),
        "spec_sha256": spec_sha256,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "primary_formula": primary_name,
        "primary_unit": primary_unit,
        "inputs": inputs_raw,
        "formulas": formulas,
        "scenarios": {
            "bear": bear_out,
            "base": base_out,
            "bull": bull_out,
        },
        "tornado": tornado,
        "ungrounded_inputs": ungrounded_inputs,
        "all_inputs_grounded": len(ungrounded_inputs) == 0,
        "grounding_enabled": state is not None,
        "grounding": grounding,
        "grounding_status_counts": grounding_status_counts,
        "state_path": str(state_path) if state_path is not None else None,
        "min_topic_overlap": min_topic_overlap,
        "all_inputs_verified": all_inputs_verified,
        "unverified_inputs": unverified_inputs,
        "topic_exempt_inputs": topic_exempt_inputs,
        "grounding_warnings": grounding_warnings,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = output_dir / "calc-receipt.json"
    table_path = output_dir / "sensitivity-table.md"
    svg_path = output_dir / "tornado.svg"

    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    table_path.write_text(render_sensitivity_markdown(receipt), encoding="utf-8")
    svg_path.write_text(
        render_tornado_svg(name, primary_name, primary_unit, base_primary, tornado),
        encoding="utf-8",
    )

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "grounding_schema": GROUNDING_SCHEMA,
        "name": name,
        "spec_sha256": spec_sha256,
        "primary_formula": primary_name,
        "base_primary": base_primary,
        "bear_primary": bear_out[primary_name],
        "bull_primary": bull_out[primary_name],
        "top_driver": tornado[0]["input"] if tornado else None,
        "ungrounded_inputs": ungrounded_inputs,
        "all_inputs_grounded": len(ungrounded_inputs) == 0,
        "grounding_enabled": state is not None,
        "grounding": grounding,
        "grounding_status_counts": grounding_status_counts,
        "state_path": str(state_path) if state_path is not None else None,
        "min_topic_overlap": min_topic_overlap,
        "all_inputs_verified": all_inputs_verified,
        "grounding_ok": all_inputs_verified is True,
        "unverified_inputs": unverified_inputs,
        "topic_exempt_inputs": topic_exempt_inputs,
        "grounding_warnings": grounding_warnings,
        "files": {
            "calc_receipt_json": str(receipt_path),
            "sensitivity_table_md": str(table_path),
            "tornado_svg": str(svg_path),
        },
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Reproducible Calculation & Tornado Sensitivity Sandbox (deep-research-loop 3.2)"
    )
    parser.add_argument("--spec", required=True, help="Path to calc-spec.json")
    parser.add_argument("--output-dir", required=True, help="Directory to write calculation artifacts")
    parser.add_argument(
        "--state",
        default=None,
        help="research-state.json；提供后启用 source_id 主题一致性 + 数值一致性校验（默认关闭）",
    )
    parser.add_argument(
        "--min-topic-overlap",
        type=float,
        default=DEFAULT_MIN_TOPIC_OVERLAP,
        help=f"主题 2-gram/词 Jaccard 阈值（默认 {DEFAULT_MIN_TOPIC_OVERLAP}）",
    )
    parser.add_argument(
        "--fail-on-mismatch",
        action="store_true",
        help="任一 input 的溯源 status 不为 verified 时以退出码 1 结束（默认只警告）",
    )
    args = parser.parse_args(argv)

    if not math.isfinite(args.min_topic_overlap) or not (0.0 <= args.min_topic_overlap <= 1.0):
        print(
            json.dumps(
                {"ok": False, "error": f"--min-topic-overlap must be within [0, 1], got {args.min_topic_overlap}"},
                ensure_ascii=False,
            )
        )
        return 2

    state_path = Path(args.state) if args.state else None
    if state_path is not None and not state_path.exists():
        print(json.dumps({"ok": False, "error": f"State file not found: {state_path}"}, ensure_ascii=False))
        return 2
    if args.fail_on_mismatch and state_path is None:
        print(
            json.dumps(
                {"ok": False, "error": "--fail-on-mismatch requires --state（没有 state 就没有可校验的溯源绑定）"},
                ensure_ascii=False,
            )
        )
        return 2

    spec_path = Path(args.spec)
    if not spec_path.exists():
        print(json.dumps({"ok": False, "error": f"Spec file not found: {spec_path}"}, ensure_ascii=False))
        return 2

    try:
        summary = run_calc_sandbox(
            spec_path=spec_path,
            output_dir=Path(args.output_dir),
            state_path=state_path,
            min_topic_overlap=args.min_topic_overlap,
        )
    except (UnsafeExpressionError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    print(json.dumps(summary, ensure_ascii=False))
    if args.fail_on_mismatch and summary.get("unverified_inputs"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
