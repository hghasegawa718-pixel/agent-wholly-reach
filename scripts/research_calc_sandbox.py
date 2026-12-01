#!/usr/bin/env python3
"""Reproducible Calculation & Tornado Sensitivity Sandbox for deep-research-loop 3.0.0.

Stdlib-only, UTF-8 safe on Windows. Evaluates structured calculation specs using
a strict Python AST whitelist (no eval/exec/imports/attribute access), computes
Base / Bear / Bull scenarios and One-at-a-Time (OAT) Tornado Sensitivity, verifies
source_id grounding on every input, and emits calc-receipt.json,
sensitivity-table.md, and a pure-Python tornado.svg chart.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import html
import json
import math
import operator
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "drl-calc-receipt-v1"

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


def render_sensitivity_markdown(receipt: dict[str, Any]) -> str:
    lines = [
        f"# 可复现计算与敏感性分析：{receipt['name']}",
        "",
        f"- **生成时间**: `{receipt['generated_at']}`",
        f"- **Spec SHA-256**: `{receipt['spec_sha256']}`",
        f"- **主指标公式**: `{receipt['primary_formula']}`",
        f"- **输入溯源校验**: `{'全部已绑定 source_id' if receipt['all_inputs_grounded'] else '存在未绑定来源输入: ' + ', '.join(receipt['ungrounded_inputs'])}`",
        "",
    ]

    if receipt["ungrounded_inputs"]:
        lines.extend([
            f"> **警告**: 以下输入缺少 `source_id` 溯源绑定：`{', '.join(receipt['ungrounded_inputs'])}`。在正式研究报告中引用前必须补齐原始出处。",
            "",
        ])

    lines.extend([
        "## 1. 输入参数与溯源登记",
        "",
        "| 参数 | 基准值 (Base) | 低值 (Bear) | 高值 (Bull) | 单位 | 来源 ID | 定位 | 截止日期 |",
        "| --- | ---: | ---: | ---: | --- | --- | --- | --- |",
    ])
    for name, meta in receipt["inputs"].items():
        low_s = fmt_num(meta["low"]) if meta.get("low") is not None else "—"
        high_s = fmt_num(meta["high"]) if meta.get("high") is not None else "—"
        src = meta.get("source_id") or "**MISSING**"
        lines.append(
            f"| `{name}` | {fmt_num(meta['value'])} | {low_s} | {high_s} | {meta.get('unit', '')} | `{src}` | {meta.get('locator', '')} | {meta.get('as_of', '')} |"
        )
    lines.append("")

    lines.extend([
        "## 2. 情景测算结果（Bear / Base / Bull）",
        "",
        "| 公式名 | 表达式 | Bear | Base | Bull | 单位 |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ])
    for f in receipt["formulas"]:
        fname = f["name"]
        star = " ★" if fname == receipt["primary_formula"] else ""
        lines.append(
            f"| `{fname}`{star} | `{f['expr']}` | {fmt_num(receipt['scenarios']['bear'][fname])} | "
            f"{fmt_num(receipt['scenarios']['base'][fname])} | {fmt_num(receipt['scenarios']['bull'][fname])} | {f.get('unit', '')} |"
        )
    lines.append("")

    lines.extend([
        f"## 3. 单变量龙卷风敏感性（OAT Tornado，针对 `{receipt['primary_formula']}`）",
        "",
        "![龙卷风敏感性图](tornado.svg)",
        "",
        "| 排名 | 输入参数 | 低值输出 | 高值输出 | 波动幅度 (Swing) | 相对基准波动 % |",
        "| ---: | --- | ---: | ---: | ---: | ---: |",
    ])
    for idx, row in enumerate(receipt["tornado"], start=1):
        pct = f"{row['pct_swing_vs_base']:.2f}%" if row["pct_swing_vs_base"] is not None else "N/A"
        lines.append(
            f"| {idx} | `{row['input']}` | {fmt_num(row['low_output'])} | {fmt_num(row['high_output'])} | {fmt_num(row['swing'])} | {pct} |"
        )
    lines.append("")
    return "\n".join(lines)


def run_calc_sandbox(spec_path: Path, output_dir: Path) -> dict[str, Any]:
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

    receipt = {
        "schema": SCHEMA_VERSION,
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
        "name": name,
        "spec_sha256": spec_sha256,
        "primary_formula": primary_name,
        "base_primary": base_primary,
        "bear_primary": bear_out[primary_name],
        "bull_primary": bull_out[primary_name],
        "top_driver": tornado[0]["input"] if tornado else None,
        "ungrounded_inputs": ungrounded_inputs,
        "all_inputs_grounded": len(ungrounded_inputs) == 0,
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
        description="Reproducible Calculation & Tornado Sensitivity Sandbox (deep-research-loop 3.0.0)"
    )
    parser.add_argument("--spec", required=True, help="Path to calc-spec.json")
    parser.add_argument("--output-dir", required=True, help="Directory to write calculation artifacts")
    args = parser.parse_args(argv)

    spec_path = Path(args.spec)
    if not spec_path.exists():
        print(json.dumps({"ok": False, "error": f"Spec file not found: {spec_path}"}, ensure_ascii=False))
        return 2

    try:
        summary = run_calc_sandbox(spec_path=spec_path, output_dir=Path(args.output_dir))
    except (UnsafeExpressionError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1

    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
