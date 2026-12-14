"""Analysis of Competing Hypotheses (ACH) and 2D Confidence Calibration engine (stdlib only)."""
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
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "research-ach-v3.0"

EVIDENCE_TIERS = (
    "T1_primary_measurement",
    "T2_primary_record",
    "T3_multi_independent",
    "T4_single_secondary",
)

CONFIDENCE_BANDS = (
    "high_80_95",
    "medium_55_75",
    "low_disputed_lt50",
)

RATINGS = (
    "consistent",
    "inconsistent",
    "strongly_inconsistent",
    "neutral",
    "not_applicable",
)

# Numeric scale for diagnosticity spread calculation (not_applicable excluded).
RATING_SCALE = {
    "strongly_inconsistent": -2,
    "inconsistent": -1,
    "neutral": 0,
    "consistent": 1,
}

# Heuer ACH inconsistency weights (only inconsistencies penalize hypotheses).
INCONSISTENCY_WEIGHT = {
    "strongly_inconsistent": 2,
    "inconsistent": 1,
    "neutral": 0,
    "consistent": 0,
    "not_applicable": 0,
}

RATING_SHORT = {
    "consistent": "C",
    "inconsistent": "I (-1)",
    "strongly_inconsistent": "II (-2)",
    "neutral": "N",
    "not_applicable": "N/A",
}

RATING_ALIASES: dict[str, str] = {
    "c": "consistent",
    "cc": "consistent",
    "+": "consistent",
    "++": "consistent",
    "consistent": "consistent",
    "strongly_consistent": "consistent",
    "i": "inconsistent",
    "-": "inconsistent",
    "inconsistent": "inconsistent",
    "ii": "strongly_inconsistent",
    "--": "strongly_inconsistent",
    "strongly_inconsistent": "strongly_inconsistent",
    "n": "neutral",
    "0": "neutral",
    "neutral": "neutral",
    "na": "not_applicable",
    "n/a": "not_applicable",
    "not_applicable": "not_applicable",
}

CONFIDENCE_BAND_ALIASES: dict[str, str] = {
    "high": "high_80_95",
    "high_80_95": "high_80_95",
    "high_75_90": "high_80_95",
    "medium": "medium_55_75",
    "med": "medium_55_75",
    "medium_55_75": "medium_55_75",
    "low": "low_disputed_lt50",
    "low_disputed_lt50": "low_disputed_lt50",
}


def normalize_rating(raw: str) -> str:
    key = raw.strip().lower()
    if key in RATING_ALIASES:
        return RATING_ALIASES[key]
    raise argparse.ArgumentTypeError(
        f"Invalid rating {raw!r}; expected one of {RATINGS} or shorthand (CC/C/N/I/II/NA)"
    )


def normalize_confidence_band(raw: str) -> str:
    key = raw.strip().lower()
    if key in CONFIDENCE_BAND_ALIASES:
        return CONFIDENCE_BAND_ALIASES[key]
    raise argparse.ArgumentTypeError(
        f"Invalid confidence band {raw!r}; expected one of {CONFIDENCE_BANDS} or high/medium/low"
    )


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


def _load_ach(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"ACH file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_VERSION:
        raise ValueError(f"Invalid or unsupported ACH schema; expected {SCHEMA_VERSION}")
    for key, expected_type in (
        ("hypotheses", list),
        ("evidence", list),
        ("matrix", dict),
        ("calibrations", dict),
    ):
        if not isinstance(data.get(key), expected_type):
            raise ValueError(f"Malformed ACH field: {key}")
    return data


def _save_ach(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.out)
    if out.exists() and not args.force:
        raise FileExistsError(f"File already exists (use --force to overwrite): {out}")
    if not args.question or not args.question.strip():
        raise ValueError("Question must be non-empty")
    doc = {
        "schema": SCHEMA_VERSION,
        "question": args.question.strip(),
        "hypotheses": [],
        "evidence": [],
        "matrix": {},
        "calibrations": {},
    }
    _save_ach(out, doc)
    return {"ok": True, "schema": SCHEMA_VERSION, "created": str(out), "question": doc["question"]}


def cmd_add_hypothesis(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.file)
    doc = _load_ach(path)
    hid = args.id.strip()
    if not hid:
        raise ValueError("Hypothesis --id must be non-empty")
    if any(h.get("id") == hid for h in doc["hypotheses"]):
        raise ValueError(f"Duplicate hypothesis ID: {hid}")
    if args.prior is not None and not (0.0 <= args.prior <= 1.0):
        raise ValueError(f"Prior must be between 0.0 and 1.0, got {args.prior}")
    record: dict[str, Any] = {
        "id": hid,
        "text": args.text.strip(),
    }
    if not record["text"]:
        raise ValueError("Hypothesis --text must be non-empty")
    if args.prior is not None:
        record["prior"] = args.prior
    doc["hypotheses"].append(record)
    _save_ach(path, doc)
    return {"ok": True, "file": str(path), "hypothesis": record}


def cmd_add_evidence(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.file)
    doc = _load_ach(path)
    eid = args.id.strip()
    if not eid:
        raise ValueError("Evidence --id must be non-empty")
    if any(e.get("id") == eid for e in doc["evidence"]):
        raise ValueError(f"Duplicate evidence ID: {eid}")
    text = args.text.strip()
    if not text:
        raise ValueError("Evidence --text must be non-empty")
    record: dict[str, Any] = {
        "id": eid,
        "source_id": args.source_id.strip(),
        "text": text,
    }
    if not record["source_id"]:
        raise ValueError("Evidence --source-id must be non-empty")
    if args.tier is not None:
        record["tier"] = args.tier
    if args.origin_family is not None:
        record["origin_family"] = args.origin_family.strip()
    if args.measurement_family is not None:
        record["measurement_family"] = args.measurement_family.strip()
    doc["evidence"].append(record)
    _save_ach(path, doc)
    return {"ok": True, "file": str(path), "evidence": record}


def cmd_score(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.file)
    doc = _load_ach(path)
    eid = args.evidence.strip()
    hid = args.hypothesis.strip()
    if not any(e.get("id") == eid for e in doc["evidence"]):
        raise KeyError(f"Unknown evidence ID: {eid}")
    if not any(h.get("id") == hid for h in doc["hypotheses"]):
        raise KeyError(f"Unknown hypothesis ID: {hid}")
    cell: dict[str, Any] = {"rating": args.rating}
    if args.note is not None:
        cell["note"] = args.note.strip()
    doc["matrix"].setdefault(eid, {})[hid] = cell
    _save_ach(path, doc)
    return {"ok": True, "file": str(path), "evidence": eid, "hypothesis": hid, "cell": cell}


def cmd_calibrate(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.file)
    doc = _load_ach(path)
    hid = args.hypothesis.strip()
    if not any(h.get("id") == hid for h in doc["hypotheses"]):
        raise KeyError(f"Unknown hypothesis ID: {hid}")
    cal = {
        "hypothesis_id": hid,
        "tier": args.tier,
        "confidence_band": args.confidence_band,
        "falsification": args.falsification.strip(),
    }
    doc["calibrations"][hid] = cal
    _save_ach(path, doc)
    return {"ok": True, "file": str(path), "calibration": cal}


def evaluate_ach(doc: dict[str, Any]) -> dict[str, Any]:
    hypotheses = doc["hypotheses"]
    evidence_list = doc["evidence"]
    matrix = doc["matrix"]
    calibrations = doc["calibrations"]

    h_ids = [h["id"] for h in hypotheses]
    e_ids = [e["id"] for e in evidence_list]

    missing_cells: list[dict[str, str]] = []
    for eid in e_ids:
        row = matrix.get(eid, {})
        for hid in h_ids:
            if hid not in row:
                missing_cells.append({"evidence_id": eid, "hypothesis_id": hid})

    # Score hypotheses strictly by Heuer ACH elimination (fewest/lowest inconsistency first).
    hypothesis_scores: list[dict[str, Any]] = []
    for h in hypotheses:
        hid = h["id"]
        counts = {r: 0 for r in RATINGS}
        unscored = 0
        for eid in e_ids:
            cell = matrix.get(eid, {}).get(hid)
            if cell is None:
                unscored += 1
                continue
            rating = cell.get("rating")
            if rating in counts:
                counts[rating] += 1
            else:
                unscored += 1
        inconsistency_score = (
            INCONSISTENCY_WEIGHT["strongly_inconsistent"] * counts["strongly_inconsistent"]
            + INCONSISTENCY_WEIGHT["inconsistent"] * counts["inconsistent"]
        )
        ach_score = -inconsistency_score
        cal = calibrations.get(hid)
        hypothesis_scores.append({
            "id": hid,
            "text": h["text"],
            "prior": h.get("prior"),
            "ach_score": ach_score,
            "inconsistency_score": inconsistency_score,
            "counts": counts,
            "unscored_evidence": unscored,
            "calibration": cal,
        })

    # Primary sort: lowest inconsistency_score (highest ach_score).
    # Tie-breakers: fewer strongly_inconsistent, more consistent, deterministic id order.
    hypothesis_scores.sort(
        key=lambda item: (
            item["inconsistency_score"],
            item["counts"]["strongly_inconsistent"],
            -item["counts"]["consistent"],
            item["id"],
        )
    )
    for idx, item in enumerate(hypothesis_scores, start=1):
        item["rank"] = idx

    # Identify top hypotheses (rank 1 and any tied on inconsistency_score).
    top_hypotheses: list[str] = []
    if hypothesis_scores:
        best_inc = hypothesis_scores[0]["inconsistency_score"]
        top_hypotheses = [
            item["id"] for item in hypothesis_scores if item["inconsistency_score"] == best_inc
        ]

    top_two_ids = [item["id"] for item in hypothesis_scores[:2]]

    # Compute diagnosticity for every evidence item.
    evidence_diagnostics: list[dict[str, Any]] = []
    non_diagnostic_evidence: list[str] = []

    for e in evidence_list:
        eid = e["id"]
        row = matrix.get(eid, {})
        active_ratings: list[str] = []
        active_vals: list[int] = []
        for hid in h_ids:
            cell = row.get(hid)
            if not cell:
                continue
            rating = cell.get("rating")
            if rating in RATING_SCALE:
                active_ratings.append(rating)
                active_vals.append(RATING_SCALE[rating])

        separates_top_two = False
        top_pair_spread = 0.0
        if len(top_two_ids) == 2:
            c0 = row.get(top_two_ids[0], {}).get("rating")
            c1 = row.get(top_two_ids[1], {}).get("rating")
            if c0 in RATING_SCALE and c1 in RATING_SCALE and c0 != c1:
                separates_top_two = True
                top_pair_spread = abs(RATING_SCALE[c0] - RATING_SCALE[c1]) / 3.0

        if len(h_ids) < 2 or len(active_ratings) < 2 or len(set(active_ratings)) <= 1:
            diagnosticity = 0.0
            is_non_diagnostic = True
        else:
            overall_spread = (max(active_vals) - min(active_vals)) / 3.0
            # Weight separation between top-2 hypotheses heavily so top-separating evidence ranks highest.
            diagnosticity = round(0.4 * overall_spread + 0.6 * top_pair_spread, 4)
            if diagnosticity == 0.0:
                # Defensive: active ratings differ, so overall_spread > 0 => diagnosticity > 0.
                diagnosticity = round(overall_spread, 4)
            is_non_diagnostic = False

        if is_non_diagnostic:
            non_diagnostic_evidence.append(eid)

        evidence_diagnostics.append({
            "id": eid,
            "source_id": e.get("source_id"),
            "text": e.get("text"),
            "tier": e.get("tier"),
            "origin_family": e.get("origin_family"),
            "measurement_family": e.get("measurement_family"),
            "diagnosticity": diagnosticity,
            "non_diagnostic": is_non_diagnostic,
            "separates_top_hypotheses": separates_top_two,
        })

    # Calibration and falsification trigger checks.
    uncalibrated_top_hypotheses = [hid for hid in top_hypotheses if hid not in calibrations]
    missing_falsification_triggers: list[str] = []
    checked_for_falsification = list(dict.fromkeys(top_hypotheses + list(calibrations.keys())))
    for hid in checked_for_falsification:
        cal = calibrations.get(hid)
        if not cal or not str(cal.get("falsification", "")).strip():
            missing_falsification_triggers.append(hid)

    return {
        "ok": True,
        "schema": doc["schema"],
        "question": doc["question"],
        "ranking": hypothesis_scores,
        "top_hypotheses": top_hypotheses,
        "evidence_diagnostics": evidence_diagnostics,
        "flags": {
            "missing_cells": missing_cells,
            "non_diagnostic_evidence": non_diagnostic_evidence,
            "uncalibrated_top_hypotheses": uncalibrated_top_hypotheses,
            "missing_falsification_triggers": missing_falsification_triggers,
        },
        "summary": {
            "hypothesis_count": len(hypotheses),
            "evidence_count": len(evidence_list),
            "missing_cell_count": len(missing_cells),
            "non_diagnostic_count": len(non_diagnostic_evidence),
            "diagnostic_evidence_count": len(evidence_list) - len(non_diagnostic_evidence),
        },
    }


def render_markdown(doc: dict[str, Any], result: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# ACH 诊断矩阵：{result['question']}")
    lines.append("")
    lines.append("## 1. 假设排序（按反证最少优先 / Heuer ACH）")
    lines.append("")
    lines.append("| 排名 | 假设 ID | 假设内容 | 不一致扣分 | 强不一致 (-2) | 不一致 (-1) | 一致 (C) | 证据层级 | 置信区间 | 证伪触发器 |")
    lines.append("|---:|---|---|---:|---:|---:|---:|---|---|---|")
    for h in result["ranking"]:
        cal = h.get("calibration") or {}
        tier = cal.get("tier") or "未标定"
        band = cal.get("confidence_band") or "未标定"
        fals = cal.get("falsification") or "缺失"
        text = h["text"].replace("|", "\\|")
        fals_esc = str(fals).replace("|", "\\|")
        lines.append(
            f"| {h['rank']} | {h['id']} | {text} | {h['ach_score']} | "
            f"{h['counts']['strongly_inconsistent']} | {h['counts']['inconsistent']} | "
            f"{h['counts']['consistent']} | {tier} | {band} | {fals_esc} |"
        )

    lines.append("")
    lines.append("## 2. 证据诊断矩阵")
    lines.append("")
    ranked_ids = [h["id"] for h in result["ranking"]]
    header = ["证据 ID", "来源", "证据摘要", "诊断力", "区分头部假设"] + ranked_ids
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "|".join(["---"] * len(header)) + "|")
    matrix = doc["matrix"]
    for e in result["evidence_diagnostics"]:
        eid = e["id"]
        row = matrix.get(eid, {})
        summary_text = str(e["text"]).replace("|", "\\|")
        diag_str = f"{e['diagnosticity']:.2f}" + (" (无诊断力)" if e["non_diagnostic"] else "")
        sep_str = "是" if e["separates_top_hypotheses"] else "否"
        cells = [
            eid,
            str(e.get("source_id") or ""),
            summary_text,
            diag_str,
            sep_str,
        ]
        for hid in ranked_ids:
            cell = row.get(hid)
            if not cell:
                cells.append("MISSING")
            else:
                cells.append(RATING_SHORT.get(cell["rating"], cell["rating"]))
        lines.append("| " + " | ".join(cells) + " |")

    lines.append("")
    lines.append("## 3. 审计告警（Flags）")
    lines.append("")
    flags = result["flags"]
    lines.append(f"- 缺失单元格（missing_cells）：{len(flags['missing_cells'])}")
    lines.append(
        "- 无诊断力证据（non_diagnostic_evidence）："
        + (", ".join(flags["non_diagnostic_evidence"]) if flags["non_diagnostic_evidence"] else "无")
    )
    lines.append(
        "- 未标定头部假设（uncalibrated_top_hypotheses）："
        + (", ".join(flags["uncalibrated_top_hypotheses"]) if flags["uncalibrated_top_hypotheses"] else "无")
    )
    lines.append(
        "- 缺失证伪触发器（missing_falsification_triggers）："
        + (", ".join(flags["missing_falsification_triggers"]) if flags["missing_falsification_triggers"] else "无")
    )
    lines.append("")
    return "\n".join(lines)


def cmd_evaluate(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.file)
    doc = _load_ach(path)
    result = evaluate_ach(doc)
    if args.out_md:
        md_path = Path(args.out_md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown(doc, result), encoding="utf-8")
        result["out_md"] = str(md_path)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a new ACH matrix file")
    p_init.add_argument("--question", required=True)
    p_init.add_argument("--out", required=True)
    p_init.add_argument("--force", action="store_true")

    p_hyp = sub.add_parser("add-hypothesis", help="Add a competing hypothesis")
    p_hyp.add_argument("--file", required=True)
    p_hyp.add_argument("--id", required=True)
    p_hyp.add_argument("--text", required=True)
    p_hyp.add_argument("--prior", type=float, default=None)

    p_ev = sub.add_parser("add-evidence", help="Add an evidence item")
    p_ev.add_argument("--file", required=True)
    p_ev.add_argument("--id", required=True)
    p_ev.add_argument("--source-id", required=True)
    p_ev.add_argument("--text", required=True)
    p_ev.add_argument("--tier", choices=EVIDENCE_TIERS, default=None)
    p_ev.add_argument("--origin-family", default=None)
    p_ev.add_argument("--measurement-family", default=None)

    p_score = sub.add_parser("score", help="Score an evidence-hypothesis cell")
    p_score.add_argument("--file", required=True)
    p_score.add_argument("--evidence", required=True)
    p_score.add_argument("--hypothesis", required=True)
    p_score.add_argument("--rating", required=True, choices=RATINGS, type=normalize_rating)
    p_score.add_argument("--note", default=None)

    p_cal = sub.add_parser("calibrate", help="Calibrate a hypothesis with 2D confidence and falsification trigger")
    p_cal.add_argument("--file", required=True)
    p_cal.add_argument("--hypothesis", required=True)
    p_cal.add_argument("--tier", required=True, choices=EVIDENCE_TIERS)
    p_cal.add_argument("--confidence-band", required=True, type=normalize_confidence_band)
    p_cal.add_argument("--falsification", required=True)

    p_eval = sub.add_parser("evaluate", help="Evaluate ACH matrix and compute diagnosticity")
    p_eval.add_argument("--file", required=True)
    p_eval.add_argument("--out-md", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        handlers = {
            "init": cmd_init,
            "add-hypothesis": cmd_add_hypothesis,
            "add-evidence": cmd_add_evidence,
            "score": cmd_score,
            "calibrate": cmd_calibrate,
            "evaluate": cmd_evaluate,
        }
        result = handlers[args.command](args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        if code != 0:
            return 2
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
