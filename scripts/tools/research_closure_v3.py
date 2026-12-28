#!/usr/bin/env python3
"""RFC-0003 research truthfulness / closure integrity validators.

Read-only validators for:
- reviewer independence (session tool history vs review_context claims)
- reread timing before first retrieval
- final grounding binding to the final manuscript
- canonical research-state and source provenance
- evidence manifest v2 kinds/encoding/content semantics
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
VALID_ACCESS = {"fulltext_via_search", "inaccessible", "metadata_only", "opened", "snippet_only", "snippet_verified"}
EVIDENCE_ERROR_RE = re.compile(
    r"Wikimedia Error|Just a moment|Checking your browser|cf-challenge|Access Denied|"
    r"Enable JavaScript and cookies|turn on JavaScript and cookies|JavaScript と Cookie|"
    r"Please turn on JavaScript|Attention Required|DDoS-Guard|429 Too Many|"
    r"Sign In</title>|站点错误", re.I)


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _iter_jsonl(path: Path):
    raw = path.read_bytes()
    text = None
    if path.suffix == ".zstd":
        try:
            import zstandard as zstd
            import io
            with path.open("rb") as fh:
                text = io.TextIOWrapper(zstd.ZstdDecompressor().stream_reader(fh), encoding="utf-8", errors="replace").read()
        except Exception:
            return
    else:
        text = raw.decode("utf-8", errors="replace")
    for line in text.splitlines():
        try:
            yield json.loads(line)
        except Exception:
            continue


def _tool_calls(session_path: Path):
    for o in _iter_jsonl(session_path):
        if o.get("type") != "tool/call":
            continue
        d = o.get("data") or {}
        name = d.get("name") or d.get("toolName") or ""
        args = d.get("arguments") or d.get("input") or d.get("args") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {"raw": args}
        yield name, args, o.get("time")


def _round_num(value) -> int:
    m = re.search(r"(\d+)", str(value or ""))
    return int(m.group(1)) if m else 0


def scan_session_prior_audit_access(session_path: Path, round_id: str) -> dict:
    """Look for actual read/pwsh references to audits from earlier rounds."""
    cur = _round_num(round_id)
    hits = []
    for name, args, ts in _tool_calls(session_path):
        txt = json.dumps(args, ensure_ascii=False)
        low = txt.lower()
        prior_words = any(w in low for w in ("prior round", "prior audit", "earlier audit", "previous audit", "前轮审计", "上一轮"))
        refs = [int(x) for x in re.findall(r"red-team-audit-r(\d+)", txt, re.I)]
        older = [x for x in refs if cur and x < cur]
        # A read/write to its own audit (rN) is not prior access.
        if prior_words or older:
            # description-only temp script reads count; ignore writing own audit JSON
            if name == "write" and "red-team-audit-r" in low and not prior_words:
                continue
            hits.append({"name": name, "time": ts, "older_audits": older, "prior_words": prior_words, "snippet": txt[:300]})
    return {"ok": not hits, "prior_audit_access": bool(hits), "hits": hits}


def validate_independence(audit: dict, session_path: Path | None = None) -> dict:
    errors = []
    ctx = audit.get("review_context") if isinstance(audit.get("review_context"), dict) else {}
    review_id = ctx.get("reviewer_id")
    sid = ctx.get("subagent_session_id")
    independent = ctx.get("independent")
    blind = ctx.get("blind")
    prior = ctx.get("prior_audit_access")
    cont = ctx.get("reviewer_continuation_of")
    if not review_id or not sid:
        errors.append("REVIEWER_IDENTITY_MISSING")
    if type(independent) is not bool or type(blind) is not bool or type(prior) is not bool:
        errors.append("INDEPENDENCE_BOOLEANS_REQUIRED")
    if independent is True and (prior is True or cont):
        errors.append("INDEPENDENCE_CLAIM_CONTRADICTS_HISTORY")
    if blind is True and prior is True:
        errors.append("BLIND_CLAIM_CONTRADICTS_PRIOR_ACCESS")
    if cont:
        if independent is not False or blind is not False:
            errors.append("SELF_RECHECK_MISLABELED_AS_INDEPENDENT")
    prompt_sha = str(ctx.get("prompt_sha256") or "")
    if not HEX64.fullmatch(prompt_sha):
        errors.append("PROMPT_SHA256_MISSING")
    scan = None
    if session_path is not None and session_path.is_file() and not errors:
        scan = scan_session_prior_audit_access(session_path, str(audit.get("round") or ""))
        if scan["prior_audit_access"] and (independent is True or blind is True):
            errors.append("INDEPENDENCE_CLAIM_CONTRADICTS_SESSION_HISTORY")
    return {"ok": not errors, "errors": errors, "session_scan": scan}


def check_reread_timing(session_path: Path, receipt_path: Path | None = None) -> dict:
    errors = []
    calls = list(_tool_calls(session_path))
    first_retrieval = None
    reread = None
    for i, (name, args, ts) in enumerate(calls):
        txt = json.dumps(args, ensure_ascii=False)
        low = txt.lower()
        if first_retrieval is None and (name in ("web_search", "web_fetch") or
                                        (name == "pwsh" and any(k in low for k in ("awr.py find", "awr.py get", "research_awr", "searxng")))):
            first_retrieval = (i, name, ts)
        if reread is None and name == "pwsh" and "gate reread" in low and "--help" not in low:
            reread = (i, name, ts)
    if reread is None:
        errors.append("REREAD_NOT_FOUND_IN_SESSION")
    if first_retrieval is not None and reread is not None and reread[0] > first_retrieval[0]:
        errors.append("REREAD_NOT_PRECEDING_FIRST_RETRIEVAL")
    if receipt_path is not None:
        if not receipt_path.is_file():
            errors.append("REREAD_RECEIPT_MISSING")
        elif reread is not None and reread[2] is not None:
            # Tool-call event time must not be after receipt mtime by more than 5 min.
            mtime_ms = receipt_path.stat().st_mtime * 1000
            if reread[2] > mtime_ms + 300000:
                errors.append("REREAD_TOOL_CALL_AFTER_RECEIPT_MTIME")
    return {"ok": not errors, "errors": errors, "first_retrieval": first_retrieval, "reread": reread}


def check_final_grounding(final_md: Path, grounding_path: Path, result_path: Path | None = None) -> dict:
    errors = []
    if not final_md.is_file():
        return {"ok": False, "errors": ["FINAL_MANUSCRIPT_MISSING"]}
    if not grounding_path.is_file():
        return {"ok": False, "errors": ["FINAL_GROUNDING_MISSING"]}
    final_sha = sha_file(final_md)
    g = json.loads(grounding_path.read_text(encoding="utf-8-sig"))
    s = g.get("summary") if isinstance(g.get("summary"), dict) else g
    g_sha = str(g.get("manuscript_sha256") or (g.get("summary") or {}).get("manuscript_sha256") or "").lower()
    if not g_sha:
        errors.append("GROUNDING_NOT_BOUND_TO_FINAL")
    elif g_sha != final_sha:
        errors.append("GROUNDING_VERSION_MISMATCH")
    if result_path is not None and result_path.is_file():
        r = json.loads(result_path.read_text(encoding="utf-8"))
        if str(r.get("sha256") or "").lower() != final_sha:
            errors.append("RESULT_SHA_MISMATCH")
        gs = s.get("manuscript_sha256")
        if gs and str(gs).lower() != final_sha:
            errors.append("GROUNDING_VERSION_MISMATCH")
    if s.get("hard_pass") is not True:
        errors.append("DELIVERY_NOT_GROUNDABLE")
    return {"ok": not errors, "errors": errors, "manuscript_sha256": final_sha,
            "hard_pass": s.get("hard_pass"), "strict_pass": s.get("strict_pass")}


def check_research_state_v3(state_path: Path) -> dict:
    errors = []
    if not state_path.is_file():
        return {"ok": False, "errors": ["STATE_MISSING"]}
    s = json.loads(state_path.read_text(encoding="utf-8-sig"))
    delivery = s.get("delivery") or {}
    if delivery.get("status") in (None, "draft", "researching"):
        errors.append("FINAL_STATE_NOT_SETTLED")
    if (s.get("task") or {}).get("phase") in (None, "researching"):
        errors.append("FINAL_TASK_STILL_RESEARCHING")
    for key in ("questions", "sources", "claims", "actions", "open_gaps"):
        if not isinstance(s.get(key), list):
            errors.append(f"STATE_FIELD_NOT_LIST:{key}")
    if not s.get("claims"):
        errors.append("STATE_CLAIMS_EMPTY")
    for i, src in enumerate(s.get("sources") or []):
        if not isinstance(src, dict):
            errors.append(f"SOURCE_NOT_OBJECT:{i}")
            continue
        sid = src.get("id") or src.get("key") or f"#{i}"
        if src.get("access") not in VALID_ACCESS:
            errors.append(f"INVALID_SOURCE_ACCESS:{sid}")
        if not src.get("content"):
            errors.append(f"MISSING_SOURCE_CONTENT:{sid}")
        sh = src.get("sha256") or src.get("content_sha256")
        if not sh:
            errors.append(f"MISSING_SOURCE_SHA256:{sid}")
        lp = src.get("local_path") or src.get("path")
        if not lp:
            errors.append(f"MISSING_SOURCE_LOCAL_PATH:{sid}")
        else:
            p = Path(lp) if Path(lp).is_absolute() else state_path.parent / lp
            if not p.is_file():
                errors.append(f"SOURCE_LOCAL_PATH_MISSING:{sid}")
            elif sh and str(sh).lower() != sha_file(p):
                errors.append(f"SOURCE_SHA_MISMATCH:{sid}")
    return {"ok": not errors, "errors": errors, "sources": len(s.get("sources") or []),
            "claims": len(s.get("claims") or [])}


def check_evidence_manifest_v3(manifest_path: Path, root: Path | None = None) -> dict:
    errors = []
    if not manifest_path.is_file():
        return {"ok": False, "errors": ["MANIFEST_MISSING"]}
    m = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    files = m.get("files") or []
    root = root or manifest_path.parents[1]
    for i, x in enumerate(files):
        if not isinstance(x, dict):
            errors.append(f"MEMBER_NOT_OBJECT:{i}")
            continue
        rel = str(x.get("path") or "")
        p = root / rel
        if not p.is_file():
            errors.append(f"MEMBER_MISSING:{rel}")
            continue
        if sha_file(p) != str(x.get("sha256") or "").lower() or p.stat().st_size != x.get("bytes"):
            errors.append(f"MEMBER_HASH_OR_SIZE_MISMATCH:{rel}")
        kind = x.get("kind")
        if kind not in {"raw_html", "raw_json", "raw_text", "raw_binary", "derived_text", "command_output", "log",
                        "audit", "proofreading", "manifest", "receipt", "failed_probe_429_not_used",
                        "invalid_or_failed_probe_not_used"}:
            # Old raw manifests use html/json/text; v3 still verifies semantics below.
            pass
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        if kind in ("json", "html") and EVIDENCE_ERROR_RE.search(text[:20000]):
            errors.append(f"ERROR_OR_CHALLENGE_PAGE_MISLABELED:{rel}:{kind}")
        if kind == "json" and raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            errors.append(f"EVIDENCE_ENCODING_UNDECLARED_UTF16:{rel}")
        if kind == "json":
            try:
                obj = json.loads(raw.decode("utf-8-sig"))
            except Exception:
                errors.append(f"INVALID_JSON_MEMBER:{rel}")
                obj = None
            if isinstance(obj, dict):
                routes = obj.get("routes")
                if obj.get("ok") is True and obj.get("empty") is False and obj.get("unique") == 0 and obj.get("returned") == 0:
                    errors.append(f"SEMANTIC_FALSE_SUCCESS:{rel}")
                if isinstance(routes, list) and routes and all(isinstance(r, dict) and r.get("ok") is False for r in routes):
                    errors.append(f"ALL_ROUTES_FAILED:{rel}")
        if kind == "text" and not x.get("derived_from"):
            # Generated logs/derived text must declare provenance in v3.
            errors.append(f"DERIVED_OR_TEXT_PROVENANCE_MISSING:{rel}")
        if kind in ("derived_text", "command_output", "log") and not x.get("derived_from"):
            errors.append(f"DERIVED_TEXT_PROVENANCE_MISSING:{rel}")
    return {"ok": not errors, "errors": errors, "members": len(files)}



def _member(path: Path, root: Path, kind: str) -> dict:
    p = path if path.is_absolute() else root / path
    return {"path": str(p.resolve().relative_to(root.resolve())).replace("\\", "/"),
            "bytes": p.stat().st_size, "sha256": sha_file(p), "kind": kind,
            "encoding": "utf-8", "content_status": "ok", "derived_from": None}


def build_closure_manifest_v3(task_dir: Path, final_md: Path, grounding: Path, out_path: Path, proofreading: Path | None = None) -> dict:
    """Build a full RFC-0003 closure manifest (not raw-only) and verify every required artifact exists."""
    errors = []
    entries = []
    required = {"final_manuscript": final_md, "result": task_dir / "manuscript/result.json",
                "research_state": task_dir / "research-state.json",
                "findings_ledger": task_dir / "findings-ledger.json",
                "closure_attestation": task_dir / "closure-attestation.json",
                "grounding": grounding}
    if proofreading is None:
        cands = sorted((task_dir / "manuscript/proofreading").glob("v*.json")) if (task_dir / "manuscript/proofreading").is_dir() else []
        cands += sorted((task_dir / "raw").glob("proofreading-v*.json")) if (task_dir / "raw").is_dir() else []
        proofreading = cands[-1] if cands else None
    if proofreading is not None:
        required["proofreading"] = proofreading
    for kind, p in required.items():
        if not p.is_file():
            errors.append(f"CLOSURE_REQUIRED_ARTIFACT_MISSING:{kind}:{p}")
        else:
            entries.append(_member(p, task_dir, kind if kind in ("final_manuscript", "result", "research_state", "findings_ledger", "closure_attestation", "grounding", "proofreading") else "manifest"))
    for ap in sorted(task_dir.glob("red-team-audit-r*.json")):
        entries.append(_member(ap, task_dir, "audit"))
    if not any(x.get("kind") == "audit" for x in entries):
        errors.append("CLOSURE_AUDITS_MISSING")
    if errors:
        raise ValueError("CLOSURE_MANIFEST_BUILD_FAILED:" + ";".join(errors))
    m = {"schema": "drl-closure-manifest-v3", "manifest_type": "closure", "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
         "task_dir": str(task_dir.resolve()), "files": entries, "file_count": len(entries)}
    out_path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return m


def check_closure_manifest_v3(manifest_path: Path, task_dir: Path) -> dict:
    errors = []
    if not manifest_path.is_file():
        return {"ok": False, "errors": ["CLOSURE_MANIFEST_MISSING"]}
    m = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if m.get("schema") != "drl-closure-manifest-v3" or m.get("manifest_type") != "closure":
        errors.append("CLOSURE_MANIFEST_SCHEMA_NOT_V3")
    files = m.get("files") or []
    kinds = {x.get("kind") for x in files if isinstance(x, dict)}
    for req in ("final_manuscript", "result", "research_state", "findings_ledger", "closure_attestation", "grounding", "audit"):
        if req not in kinds:
            errors.append(f"CLOSURE_MANIFEST_INCOMPLETE:{req}")
    # generated_at must not predate latest audit mtime
    try:
        gen = _dt.datetime.fromisoformat(str(m.get("generated_at")).replace("Z", "+00:00")).timestamp()
        latest = max((p.stat().st_mtime for p in task_dir.glob("red-team-audit-r*.json")), default=0)
        if gen + 1 < latest:
            errors.append("CLOSURE_MANIFEST_PREDATES_FINAL_AUDIT")
    except Exception:
        errors.append("CLOSURE_MANIFEST_GENERATED_AT_INVALID")
    for x in files:
        if not isinstance(x, dict) or not x.get("path"):
            errors.append("CLOSURE_MEMBER_INVALID"); continue
        p = task_dir / x["path"]
        if not p.is_file():
            errors.append(f"CLOSURE_MEMBER_MISSING:{x['path']}")
        elif sha_file(p) != str(x.get("sha256") or "").lower() or p.stat().st_size != x.get("bytes"):
            errors.append(f"CLOSURE_MEMBER_CHANGED:{x['path']}")
    return {"ok": not errors, "errors": errors, "members": len(files), "kinds": sorted(k for k in kinds if k)}


def check_final_report_text(report: str, final_status: dict) -> dict:
    errors = []
    required = ["delivery_grade", "red_team_independence", "grounding_hard_pass", "grounding_strict_pass", "quality_status"]
    for k in required:
        if k not in report:
            errors.append(f"FINAL_REPORT_FIELD_MISSING:{k}")
    st = final_status
    if st.get("red_team_independence") in ("nonblind", "self_recheck") and "独立红队" in report:
        errors.append("FINAL_REPORT_OVERCLAIMS_INDEPENDENT_REDTEAM")
    if st.get("grounding_strict_pass") is False and ("full grounding" in report.lower() or "全量 grounded" in report):
        errors.append("FINAL_REPORT_OVERCLAIMS_FULL_GROUNDING")
    if st.get("quality_status") == "not_semantically_validated" and "研究已完成" in report and "not_semantically_validated" not in report:
        errors.append("FINAL_REPORT_HIDES_UNVALIDATED_QUALITY")
    if st.get("delivery_grade") in ("partial", "bounded") and "研究已完成" in report and "bounded" not in report.lower() and "partial" not in report.lower():
        errors.append("FINAL_REPORT_HIDES_BOUNDED_GRADE")
    return {"ok": not errors, "errors": errors}


def check_closure_delivery_v3(task_dir: Path, audit_path: Path, attestation_path: Path,
                              grounding_path: Path, result_path: Path, final_md: Path,
                              *, session_path: Path | None = None, manifest_path: Path | None = None,
                              report_path: Path | None = None, grade: str = "bounded") -> dict:
    """Joint RFC-0003 closure delivery gate."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    import research_gate as rg
    errors = []
    audit = json.loads(audit_path.read_text(encoding="utf-8-sig")) if audit_path.is_file() else {}
    red = rg.validate_audit(audit, audit_path=audit_path, task_dir=task_dir, ignore_settled_findings_ledger=True)
    ind = validate_independence(audit, session_path)
    try:
        att = rg.check_closure_attestation(task_dir, attestation_path)
    except Exception as exc:
        att = {"ok": False, "errors": [f"ATTESTATION_ERROR:{exc}"]}
    gr = check_final_grounding(final_md, grounding_path, result_path)
    st = check_research_state_v3(task_dir / "research-state.json")
    sub = {"redteam": red, "independence": ind, "attestation": att, "grounding": gr, "state": st}
    for name, r in sub.items():
        if not r.get("ok"):
            errors.extend(f"{name.upper()}:{e}" for e in (r.get("errors") or ["FAILED"]))
    if red.get("verdict") != "pass":
        errors.append("REDTEAM_VERDICT_NOT_PASS")
    if audit.get("schema") != "redteam-audit-v2":
        errors.append("DELIVERY_REQUIRES_CANONICAL_V2_AUDIT")
    if grade == "full" and gr.get("strict_pass") is not True:
        errors.append("FULL_DELIVERY_REQUIRES_STRICT_PASS")
    if grade == "bounded" and gr.get("hard_pass") is not True:
        errors.append("BOUNDED_DELIVERY_REQUIRES_HARD_PASS")
    manifest = None
    if manifest_path is not None:
        manifest = check_closure_manifest_v3(manifest_path, task_dir)
        if not manifest.get("ok"):
            errors.extend(f"MANIFEST:{e}" for e in manifest.get("errors") or [])
    report = None
    if report_path is not None:
        status = {"delivery_grade": grade, "red_team_independence": ("independent" if ind.get("ok") and not ind.get("session_scan", {}).get("prior_audit_access") else "self_recheck"),
                  "grounding_hard_pass": gr.get("hard_pass"), "grounding_strict_pass": gr.get("strict_pass"),
                  "quality_status": (json.loads(result_path.read_text(encoding="utf-8")).get("quality_status") if result_path.is_file() else None)}
        report = check_final_report_text(report_path.read_text(encoding="utf-8"), status)
        if not report.get("ok"):
            errors.extend(f"REPORT:{e}" for e in report.get("errors") or [])
    return {"ok": not errors, "errors": errors, "grade": grade, "red_team_verdict": red.get("verdict"),
            "grounding_hard_pass": gr.get("hard_pass"), "grounding_strict_pass": gr.get("strict_pass"),
            "state_ok": st.get("ok"), "manifest_ok": manifest.get("ok") if manifest else None,
            "report_ok": report.get("ok") if report else None}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RFC-0003 closure/independence/evidence validators")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("independence"); a.add_argument("--audit", required=True); a.add_argument("--session")
    r = sub.add_parser("reread-timing"); r.add_argument("--session", required=True); r.add_argument("--receipt")
    g = sub.add_parser("grounding"); g.add_argument("--final-md", required=True); g.add_argument("--grounding", required=True); g.add_argument("--result")
    s = sub.add_parser("state"); s.add_argument("--state", required=True)
    e = sub.add_parser("evidence"); e.add_argument("--manifest", required=True); e.add_argument("--root")
    bm = sub.add_parser("manifest-build"); bm.add_argument("--task-dir", required=True); bm.add_argument("--final-md", required=True); bm.add_argument("--grounding", required=True); bm.add_argument("--out", required=True); bm.add_argument("--proofreading")
    cm = sub.add_parser("manifest-check"); cm.add_argument("--manifest", required=True); cm.add_argument("--task-dir", required=True)
    fr = sub.add_parser("report-check"); fr.add_argument("--report-file", required=True); fr.add_argument("--final-status", required=True)
    cd = sub.add_parser("closure-delivery"); cd.add_argument("--task-dir", required=True); cd.add_argument("--audit", required=True); cd.add_argument("--attestation", required=True); cd.add_argument("--grounding", required=True); cd.add_argument("--result", required=True); cd.add_argument("--final-md", required=True); cd.add_argument("--session"); cd.add_argument("--manifest"); cd.add_argument("--report"); cd.add_argument("--grade", default="bounded")
    ns = ap.parse_args(argv)
    if ns.cmd == "independence":
        audit = json.loads(Path(ns.audit).read_text(encoding="utf-8-sig"))
        res = validate_independence(audit, Path(ns.session) if ns.session else None)
    elif ns.cmd == "reread-timing":
        res = check_reread_timing(Path(ns.session), Path(ns.receipt) if ns.receipt else None)
    elif ns.cmd == "grounding":
        res = check_final_grounding(Path(ns.final_md), Path(ns.grounding), Path(ns.result) if ns.result else None)
    elif ns.cmd == "state":
        res = check_research_state_v3(Path(ns.state))
    elif ns.cmd == "manifest-build":
        try:
            m = build_closure_manifest_v3(Path(ns.task_dir), Path(ns.final_md), Path(ns.grounding), Path(ns.out), Path(ns.proofreading) if ns.proofreading else None)
            res = {"ok": True, "errors": [], "file_count": m["file_count"], "path": ns.out}
        except Exception as exc:
            res = {"ok": False, "errors": [str(exc)]}
    elif ns.cmd == "manifest-check":
        res = check_closure_manifest_v3(Path(ns.manifest), Path(ns.task_dir))
    elif ns.cmd == "report-check":
        res = check_final_report_text(Path(ns.report_file).read_text(encoding="utf-8"), json.loads(Path(ns.final_status).read_text(encoding="utf-8")))
    elif ns.cmd == "closure-delivery":
        res = check_closure_delivery_v3(Path(ns.task_dir), Path(ns.audit), Path(ns.attestation), Path(ns.grounding), Path(ns.result), Path(ns.final_md),
                                        session_path=Path(ns.session) if ns.session else None, manifest_path=Path(ns.manifest) if ns.manifest else None,
                                        report_path=Path(ns.report) if ns.report else None, grade=ns.grade)
    else:
        res = check_evidence_manifest_v3(Path(ns.manifest), Path(ns.root) if ns.root else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
