"""Information Gain / Anti-Spin Monitor and Living Research Diff (stdlib only)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

FULL_CONTENT_ACCESS = {"opened", "fulltext_via_search"}
SEARCH_READ_KINDS = {"search", "read"}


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


def _load_state(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"State file must be a JSON object: {path}")
    return data


def compute_info_gain(state: dict[str, Any], window: int = 2) -> dict[str, Any]:
    if window < 1:
        raise ValueError("--window must be >= 1")

    sources_list = state.get("sources", [])
    claims_list = state.get("claims", [])
    actions_list = state.get("actions", [])
    if not isinstance(sources_list, list) or not isinstance(claims_list, list) or not isinstance(actions_list, list):
        raise ValueError("State must contain 'sources', 'claims', and 'actions' arrays")

    sources_by_id: dict[str, dict[str, Any]] = {
        s["id"]: s for s in sources_list if isinstance(s, dict) and s.get("id")
    }
    claims_by_id: dict[str, dict[str, Any]] = {
        c["id"]: c for c in claims_list if isinstance(c, dict) and c.get("id")
    }

    # Map source_id -> set of (claim_id, source_id) contradiction edges.
    contradictions_by_source: dict[str, set[tuple[str, str]]] = {}
    contradictions_by_claim: dict[str, set[tuple[str, str]]] = {}
    all_contradictions: set[tuple[str, str]] = set()
    for cid, claim in claims_by_id.items():
        for edge in claim.get("evidence", []):
            if isinstance(edge, dict) and edge.get("relation") == "contradicts" and edge.get("source_id"):
                pair = (cid, edge["source_id"])
                all_contradictions.add(pair)
                contradictions_by_claim.setdefault(cid, set()).add(pair)
                contradictions_by_source.setdefault(edge["source_id"], set()).add(pair)

    seen_origin: set[str] = set()
    seen_measurement: set[str] = set()
    seen_opened: set[str] = set()
    seen_contradictions: set[tuple[str, str]] = set()

    per_action: list[dict[str, Any]] = []
    completed_search_read: list[dict[str, Any]] = []

    effective_actions = list(actions_list)
    # Fallback for lightweight round-tagged states where actions[] has no completed search/read records
    # but sources[] carry integer round numbers (round: 1, 2, 3...).
    has_completed_sr = any(
        isinstance(a, dict)
        and str(a.get("status") or "").lower() == "completed"
        and str(a.get("kind") or "").lower() in SEARCH_READ_KINDS
        for a in effective_actions
    )
    if not has_completed_sr:
        by_round: dict[int, list[str]] = {}
        for s in sources_list:
            if isinstance(s, dict) and s.get("id") and isinstance(s.get("round"), int):
                by_round.setdefault(s["round"], []).append(str(s["id"]))
        for rnd in sorted(by_round):
            effective_actions.append({
                "id": f"R{rnd}",
                "kind": "search",
                "status": "completed",
                "result_source_ids": by_round[rnd],
            })

    for action in effective_actions:
        if not isinstance(action, dict):
            continue
        aid = action.get("id")
        kind = str(action.get("kind") or "").lower()
        status = str(action.get("status") or "").lower()

        new_origins: list[str] = []
        new_measurements: list[str] = []
        new_opened: list[str] = []
        new_contras: list[dict[str, str]] = []

        if status == "completed":
            for sid in action.get("result_source_ids", []) or []:
                src = sources_by_id.get(sid)
                if not src:
                    continue
                ofam = src.get("origin_family")
                if isinstance(ofam, str) and ofam.strip() and ofam.strip() not in seen_origin:
                    seen_origin.add(ofam.strip())
                    new_origins.append(ofam.strip())
                mfam = src.get("measurement_family")
                if isinstance(mfam, str) and mfam.strip() and mfam.strip() not in seen_measurement:
                    seen_measurement.add(mfam.strip())
                    new_measurements.append(mfam.strip())
                if src.get("access") in FULL_CONTENT_ACCESS and sid not in seen_opened:
                    seen_opened.add(sid)
                    new_opened.append(sid)
                for pair in sorted(contradictions_by_source.get(sid, set())):
                    if pair not in seen_contradictions:
                        seen_contradictions.add(pair)
                        new_contras.append({"claim_id": pair[0], "source_id": pair[1]})

            linked_claims = list(action.get("new_claim_ids", []) or []) + list(
                action.get("changed_claim_ids", []) or []
            )
            for cid in linked_claims:
                for pair in sorted(contradictions_by_claim.get(cid, set())):
                    if pair not in seen_contradictions:
                        seen_contradictions.add(pair)
                        new_contras.append({"claim_id": pair[0], "source_id": pair[1]})

        entry = {
            "action_id": aid,
            "kind": kind,
            "status": status,
            "marginal": {
                "new_origin_families": len(new_origins),
                "new_measurement_families": len(new_measurements),
                "newly_opened_sources": len(new_opened),
                "new_contradictions": len(new_contras),
                "origin_families_added": new_origins,
                "measurement_families_added": new_measurements,
                "opened_sources_added": new_opened,
                "contradictions_added": new_contras,
            },
            "cumulative": {
                "origin_families": len(seen_origin),
                "measurement_families": len(seen_measurement),
                "opened_sources": len(seen_opened),
                "contradictions": len(seen_contradictions),
            },
        }
        per_action.append(entry)
        if status == "completed" and kind in SEARCH_READ_KINDS:
            completed_search_read.append(entry)

    # Stagnation check: last `window` completed search/read actions added 0 new families and 0 new contradictions.
    recent_window = completed_search_read[-window:] if len(completed_search_read) >= window else []
    stagnant = bool(recent_window) and all(
        a["marginal"]["new_origin_families"] == 0
        and a["marginal"]["new_measurement_families"] == 0
        and a["marginal"]["new_contradictions"] == 0
        for a in recent_window
    )

    # Overall state-level totals (in case some sources weren't linked to an action).
    all_origin_families = sorted(
        {
            s["origin_family"].strip()
            for s in sources_by_id.values()
            if isinstance(s.get("origin_family"), str) and s["origin_family"].strip()
        }
    )
    all_measurement_families = sorted(
        {
            s["measurement_family"].strip()
            for s in sources_by_id.values()
            if isinstance(s.get("measurement_family"), str) and s["measurement_family"].strip()
        }
    )
    inaccessible_or_snippet = [
        sid
        for sid, s in sources_by_id.items()
        if s.get("access") in {"snippet_only", "inaccessible"}
    ]

    pivot_recommendations: list[dict[str, str]] = []
    if stagnant:
        pivot_recommendations.append({
            "strategy": "cross_lingual_primary_query",
            "reason": f"最近 {window} 轮检索/阅读未带来新独立来源族或新反证，当前关键词空间可能已饱和。",
            "action": "切换至外文/原产地语言、官方术语或标准编号（如 SEC/公告号/专利号/论文 DOI）重搜一手源。",
        })
        pivot_recommendations.append({
            "strategy": "citation_snowballing",
            "reason": "停留在二次转述层容易重复命中同一信息谱系。",
            "action": "沿已有高质量来源的参考文献、脚注或数据表反向追索原始数据集与前置研究。",
        })
        pivot_recommendations.append({
            "strategy": "primary_structured_db",
            "reason": "通用网页搜索的边际信息增益已归零。",
            "action": "转向结构化一手库（政府统计局、监管披露库、学术预印本库、代码仓 release/issue 或行业年报）。",
        })
        if len(all_contradictions) == 0:
            pivot_recommendations.append({
                "strategy": "red_team_counter_search",
                "reason": "当前账本尚无任何 contradicts 反证边，存在确认偏误风险。",
                "action": "主动构造反假设检索词（如批评、失败案例、方法论质疑、监管处罚、不同口径数据）寻找反证。",
            })
        if inaccessible_or_snippet:
            pivot_recommendations.append({
                "strategy": "access_ladder_escalation",
                "reason": f"存在 {len(inaccessible_or_snippet)} 条仅摘要或不可访问来源（{', '.join(inaccessible_or_snippet[:5])}）。",
                "action": "按访问升级梯队尝试官方镜像、开放存档、授权 API 或浏览器会话读取全文，避免基于 snippet 下结论。",
            })

    return {
        "ok": True,
        "schema": "research-info-gain-v3.0",
        "window": window,
        "stagnant": stagnant,
        "stagnant_window_actions": [a["action_id"] for a in recent_window] if stagnant else [],
        "totals": {
            "completed_search_read_actions": len(completed_search_read),
            "tracked_origin_families": len(seen_origin),
            "tracked_measurement_families": len(seen_measurement),
            "tracked_opened_sources": len(seen_opened),
            "tracked_contradictions": len(seen_contradictions),
            "state_origin_families": len(all_origin_families),
            "state_measurement_families": len(all_measurement_families),
            "state_contradictions": len(all_contradictions),
            "inaccessible_or_snippet_sources": len(inaccessible_or_snippet),
        },
        "per_action": per_action,
        "pivot_recommendations": pivot_recommendations,
    }


def _collect_contradictions(state: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for c in state.get("claims", []) or []:
        if not isinstance(c, dict) or not c.get("id"):
            continue
        cid = c["id"]
        for edge in c.get("evidence", []) or []:
            if isinstance(edge, dict) and edge.get("relation") == "contradicts" and edge.get("source_id"):
                result[(cid, edge["source_id"])] = {
                    "claim_id": cid,
                    "claim_text": c.get("text"),
                    "source_id": edge["source_id"],
                    "note": edge.get("note"),
                    "resolution": c.get("resolution"),
                }
    return result


def compute_diff(old_state: dict[str, Any], new_state: dict[str, Any]) -> dict[str, Any]:
    old_as_of = old_state.get("task", {}).get("as_of")
    new_as_of = new_state.get("task", {}).get("as_of")

    old_sources = {s["id"]: s for s in old_state.get("sources", []) or [] if isinstance(s, dict) and s.get("id")}
    new_sources = {s["id"]: s for s in new_state.get("sources", []) or [] if isinstance(s, dict) and s.get("id")}

    added_sources = [
        {"id": sid, "title": new_sources[sid].get("title"), "url": new_sources[sid].get("url"), "access": new_sources[sid].get("access")}
        for sid in sorted(set(new_sources) - set(old_sources))
    ]
    removed_sources = [
        {"id": sid, "title": old_sources[sid].get("title"), "url": old_sources[sid].get("url"), "access": old_sources[sid].get("access")}
        for sid in sorted(set(old_sources) - set(new_sources))
    ]
    changed_sources = []
    for sid in sorted(set(old_sources) & set(new_sources)):
        o, n = old_sources[sid], new_sources[sid]
        if o.get("access") != n.get("access") or o.get("content") != n.get("content"):
            changed_sources.append({
                "id": sid,
                "title": n.get("title"),
                "old_access": o.get("access"),
                "new_access": n.get("access"),
                "old_content": o.get("content"),
                "new_content": n.get("content"),
            })

    old_claims = {c["id"]: c for c in old_state.get("claims", []) or [] if isinstance(c, dict) and c.get("id")}
    new_claims = {c["id"]: c for c in new_state.get("claims", []) or [] if isinstance(c, dict) and c.get("id")}

    added_claims = [
        {"id": cid, "text": new_claims[cid].get("text"), "decision": new_claims[cid].get("decision"), "kind": new_claims[cid].get("kind")}
        for cid in sorted(set(new_claims) - set(old_claims))
    ]
    removed_claims = [
        {"id": cid, "text": old_claims[cid].get("text"), "decision": old_claims[cid].get("decision"), "kind": old_claims[cid].get("kind")}
        for cid in sorted(set(old_claims) - set(new_claims))
    ]
    decision_transitions = []
    for cid in sorted(set(old_claims) & set(new_claims)):
        o_dec = old_claims[cid].get("decision")
        n_dec = new_claims[cid].get("decision")
        if o_dec != n_dec:
            decision_transitions.append({
                "id": cid,
                "text": new_claims[cid].get("text"),
                "from": o_dec,
                "to": n_dec,
            })

    old_contras = _collect_contradictions(old_state)
    new_contras = _collect_contradictions(new_state)

    added_contradictions = [
        new_contras[k] for k in sorted(set(new_contras) - set(old_contras))
    ]
    resolved_contradictions = []
    for k in sorted(set(old_contras) - set(new_contras)):
        item = dict(old_contras[k])
        item["resolution_type"] = "edge_removed"
        resolved_contradictions.append(item)
    for k in sorted(set(old_contras) & set(new_contras)):
        old_res = str(old_contras[k].get("resolution") or "").strip()
        new_res = str(new_contras[k].get("resolution") or "").strip()
        if not old_res and new_res:
            item = dict(new_contras[k])
            item["resolution_type"] = "resolution_added"
            resolved_contradictions.append(item)

    old_questions = {q["id"]: q for q in old_state.get("questions", []) or [] if isinstance(q, dict) and q.get("id")}
    new_questions = {q["id"]: q for q in new_state.get("questions", []) or [] if isinstance(q, dict) and q.get("id")}

    open_critical = []
    answered_critical = []
    question_transitions = []
    for qid in sorted(new_questions):
        nq = new_questions[qid]
        if nq.get("critical"):
            rec = {"id": qid, "text": nq.get("text"), "status": nq.get("status")}
            if nq.get("status") == "answered":
                answered_critical.append(rec)
            else:
                open_critical.append(rec)
        if qid in old_questions and old_questions[qid].get("status") != nq.get("status"):
            question_transitions.append({
                "id": qid,
                "text": nq.get("text"),
                "critical": bool(nq.get("critical")),
                "from": old_questions[qid].get("status"),
                "to": nq.get("status"),
            })

    return {
        "ok": True,
        "schema": "research-living-diff-v3.0",
        "as_of": {"old": old_as_of, "new": new_as_of},
        "sources": {
            "added": added_sources,
            "removed": removed_sources,
            "access_changed": changed_sources,
        },
        "claims": {
            "added": added_claims,
            "removed": removed_claims,
            "decision_transitions": decision_transitions,
        },
        "contradictions": {
            "added": added_contradictions,
            "resolved": resolved_contradictions,
        },
        "critical_questions": {
            "open": open_critical,
            "answered": answered_critical,
            "transitions": question_transitions,
        },
        "summary": {
            "sources_added": len(added_sources),
            "sources_removed": len(removed_sources),
            "decision_transitions": len(decision_transitions),
            "contradictions_added": len(added_contradictions),
            "contradictions_resolved": len(resolved_contradictions),
            "open_critical_questions": len(open_critical),
            "answered_critical_questions": len(answered_critical),
        },
    }


def render_diff_markdown(diff: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Living Research Diff（研究演进对比报告）")
    lines.append("")
    lines.append(f"- 旧快照时间（as_of）：`{diff['as_of']['old']}`")
    lines.append(f"- 新快照时间（as_of）：`{diff['as_of']['new']}`")
    lines.append("")

    lines.append("## 1. 结论状态翻转（Claim Decision Transitions）")
    lines.append("")
    transitions = diff["claims"]["decision_transitions"]
    if transitions:
        lines.append("| 结论 ID | 状态变化 | 结论摘要 |")
        lines.append("|---|---|---|")
        for t in transitions:
            text = str(t.get("text") or "").replace("|", "\\|")
            lines.append(f"| {t['id']} | `{t['from']}` -> `{t['to']}` | {text} |")
    else:
        lines.append("无已有结论的状态变化。")
    lines.append("")

    lines.append("## 2. 反证变化（Contradictions）")
    lines.append("")
    added_c = diff["contradictions"]["added"]
    resolved_c = diff["contradictions"]["resolved"]
    lines.append(f"- 新增反证：{len(added_c)} 条")
    for item in added_c:
        lines.append(f"  - `{item['claim_id']}` vs `{item['source_id']}`：{item.get('note') or ''}")
    lines.append(f"- 已消解反证：{len(resolved_c)} 条")
    for item in resolved_c:
        lines.append(f"  - `{item['claim_id']}` vs `{item['source_id']}`（{item.get('resolution_type')}）：{item.get('resolution') or ''}")
    lines.append("")

    lines.append("## 3. 来源变动（Sources）")
    lines.append("")
    lines.append(f"- 新增来源：{len(diff['sources']['added'])} 条")
    for s in diff["sources"]["added"]:
        lines.append(f"  - `{s['id']}` ({s.get('access')}): {s.get('title')}")
    lines.append(f"- 移除来源：{len(diff['sources']['removed'])} 条")
    for s in diff["sources"]["removed"]:
        lines.append(f"  - `{s['id']}`: {s.get('title')}")
    lines.append(f"- 访问状态变化：{len(diff['sources']['access_changed'])} 条")
    for s in diff["sources"]["access_changed"]:
        lines.append(f"  - `{s['id']}`: `{s['old_access']}` -> `{s['new_access']}`")
    lines.append("")

    lines.append("## 4. 关键问题进展（Critical Questions）")
    lines.append("")
    lines.append(f"- 已回答关键问题：{len(diff['critical_questions']['answered'])} 个")
    lines.append(f"- 未闭环关键问题：{len(diff['critical_questions']['open'])} 个")
    for q in diff["critical_questions"]["open"]:
        lines.append(f"  - `{q['id']}` [{q['status']}]: {q.get('text') or ''}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_gain = sub.add_parser("gain", help="Compute marginal information gain and stagnation")
    p_gain.add_argument("--state", required=True)
    p_gain.add_argument("--window", type=int, default=2)

    p_diff = sub.add_parser("diff", help="Compare two research-state snapshots")
    p_diff.add_argument("--old", required=True)
    p_diff.add_argument("--new", required=True)
    p_diff.add_argument("--out-md", default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.command == "gain":
            state = _load_state(Path(args.state))
            result = compute_info_gain(state, window=args.window)
        else:
            old_state = _load_state(Path(args.old))
            new_state = _load_state(Path(args.new))
            result = compute_diff(old_state, new_state)
            if args.out_md:
                md_path = Path(args.out_md)
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_diff_markdown(result), encoding="utf-8")
                result["out_md"] = str(md_path)

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return 0 if code == 0 else 2
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
