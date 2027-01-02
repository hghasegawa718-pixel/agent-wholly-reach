#!/usr/bin/env python3
"""RFC-0006: canonical red-team prompt/audit, R+1 reread chain, managed manuscript and delivery preflight."""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path

def load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))

def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def _uuid(s: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", str(s or "")))

def validate_prompt(prompt_path: Path, audit_path: Path | None = None) -> dict:
    errors=[]; text=Path(prompt_path).read_text(encoding="utf-8",errors="ignore") if Path(prompt_path).is_file() else ""
    required=["输出路径","输出 schema","只输出符合 schema 的 UTF-8 JSON","audited_manuscript","review_context"]
    for s in required:
        if s not in text: errors.append(f"PROMPT_NOT_CANONICAL:{s}")
    forbidden=["只返回审查意见","不要修改文件，只返回审查意见","逐条简短回复"]
    for s in forbidden:
        if s in text: errors.append(f"PROMPT_FORBIDS_AUDIT_JSON:{s}")
    if audit_path is not None:
        if not Path(audit_path).is_file(): errors.append("AUDIT_MISSING")
        else:
            try:
                a=load(audit_path)
                if a.get("schema")!="redteam-audit-v2": errors.append("AUDIT_SCHEMA_INVALID")
                rc=a.get("review_context") or {}
                if not _uuid(str(rc.get("subagent_session_id") or "")): errors.append("AUDIT_SESSION_NOT_UUID")
                if rc.get("prompt_sha256") and Path(prompt_path).is_file() and str(rc.get("prompt_sha256")).lower()!=sha(Path(prompt_path)):
                    errors.append("PROMPT_SHA_MISMATCH")
            except Exception as e: errors.append(f"AUDIT_PARSE_FAILED:{type(e).__name__}")
    return {"ok":not errors,"errors":errors}

def reread_chain(task_dir: Path, rounds: list[str] | None = None) -> dict:
    task=Path(task_dir); errors=[]
    if rounds is None:
        rounds=sorted({m.group(1) for p in task.glob("red-team-audit-r*.json") if (m:=re.search(r"r(\d+)\.json$",p.name))}, key=lambda x:int(x))
    if not rounds: rounds=["0"]
    import research_gate as gate
    have=set()
    found=[]
    for p in (task/"receipts").glob("reread-r*.json"):
        m=re.search(r"r(\d+)\.json$",p.name)
        if m:
            found.append((int(m.group(1)),p))
    for n,p in sorted(found):
        check=gate.check_reread_for_round(p,f"R{n}")
        if check["ok"]:
            have.add(n)
        else:
            errors.append(f"REREAD_RECEIPT_INVALID:R{n}:{','.join(check['errors'])}")
    if 0 not in have: errors.append("REREAD_R0_MISSING")
    for r in rounds:
        nxt=int(r)+1
        if nxt not in have: errors.append(f"REREAD_AFTER_REDTEAM_MISSING:R{nxt}")
    return {"ok":not errors,"errors":errors,"rounds":rounds,"have":sorted(have)}

def post_review(task_dir: Path, audit_path: Path, final_md: Path) -> dict:
    errors=[]
    if not audit_path.is_file(): return {"ok":False,"errors":["FINAL_AUDIT_MISSING"]}
    if not final_md.is_file(): return {"ok":False,"errors":["FINAL_MD_MISSING"]}
    a=load(audit_path); want=str((a.get("audited_manuscript") or {}).get("manuscript_sha256") or "").lower(); got=sha(final_md)
    if not want or want!=got: errors.append("POST_REVIEW_EDIT_UNVERIFIED")
    return {"ok":not errors,"errors":errors,"audited_sha":want,"final_sha":got}

def managed_manuscript(task_dir: Path) -> dict:
    task=Path(task_dir); errors=[]
    sp=task/"research-state.json"
    if not sp.is_file(): errors.append("STATE_MISSING")
    else:
        s=load(sp)
        for k in ("sources","claims","actions"):
            if not (s.get(k) or []): errors.append(f"STATE_EMPTY:{k}")
        if str((s.get("delivery") or {}).get("status") or "") in ("","draft"): errors.append("STATE_NOT_SETTLED")
        if str((s.get("task") or {}).get("phase") or "") in ("","researching"): errors.append("STATE_PHASE_RESEARCHING")
    plan=task/"manuscript/plan.json"; result=task/"manuscript/result.json"
    if not plan.is_file(): errors.append("PLAN_MISSING")
    if not result.is_file(): errors.append("RESULT_MISSING")
    if result.is_file():
        r=load(result); ap=Path(str(r.get("artifact_path") or ""))
        if not ap.is_file(): errors.append("RESULT_ARTIFACT_MISSING")
        elif sha(ap)!=str(r.get("sha256") or "").lower(): errors.append("RESULT_ARTIFACT_SHA_MISMATCH")
    if not any((task/"manuscript").glob("drafts/v*/article.md")): errors.append("MANAGED_ARTICLES_MISSING")
    return {"ok":not errors,"errors":errors}

def _audits(task: Path):
    return sorted(list(task.glob("red-team-audit-r*.json")) + list((task/"receipts").glob("red-team-audit-r*.json")))

def reviewer_coverage(task_dir: Path) -> dict:
    task=Path(task_dir); audits=_audits(task); errors=[]; sids=set(); rounds=[]; cont=[]; final=None
    for p in audits:
        try: a=load(p)
        except Exception: errors.append(f"AUDIT_PARSE_FAILED:{p.name}"); continue
        rc=a.get("review_context") or {}; sid=str(rc.get("subagent_session_id") or ""); rid=str(rc.get("reviewer_id") or ""); sids.add(sid or rid); rounds.append(str(a.get("round") or p.stem));
        if rc.get("reviewer_continuation_of") not in (None,""): cont.append(str(a.get("round") or p.stem))
        final=(p,a)
    if not audits: errors.append("AUDIT_MISSING")
    if final:
        p,a=final; rc=a.get("review_context") or {}
        if a.get("verdict")=="pass":
            if not (rc.get("independent") is True and rc.get("blind") is True and rc.get("prior_audit_access") in (False,None,"none") and rc.get("reviewer_continuation_of") in (None,"")):
                errors.append("FINAL_PASS_NOT_INDEPENDENT")
    if len(sids)<2 and cont: errors.append("INSUFFICIENT_INDEPENDENT_REVIEWERS")
    if len(sids)==1 and len(audits)>1: errors.append("SINGLE_REVIEWER_CONTINUATION_ONLY")
    return {"ok":not errors,"errors":errors,"audit_rounds":len(audits),"reviewer_instances":len(sids),"continuation_rounds":cont}

def delivery_preflight(task_dir: Path, final_md: Path | None=None, audit_path: Path | None=None) -> dict:
    task=Path(task_dir); errors=[]
    mm=managed_manuscript(task); errors+=["MANAGED:"+e for e in mm["errors"]]
    audits=_audits(task); final=audit_path or (audits[-1] if audits else None)
    if not audits: errors.append("DELIVERY_PREFLIGHT_MISSING:redteam_audits")
    if final is None or not Path(final).is_file(): errors.append("DELIVERY_PREFLIGHT_MISSING:final_audit")
    for name,needle in [("findings_ledger","findings-ledger.json"),("closure","closure-attestation.json"),("status","status.json"),("evidence_pack","evidence-pack.json")]:
        if not (task/needle).is_file(): errors.append(f"DELIVERY_PREFLIGHT_MISSING:{name}")
    gp=sorted(task.glob("receipts/grounding*.json"))
    if not gp: errors.append("DELIVERY_PREFLIGHT_MISSING:grounding")
    md=Path(final_md) if final_md else None
    if md is None:
        rp=task/"manuscript/result.json"
        if rp.is_file():
            try:
                rr=load(rp); md=Path(str(rr.get("artifact_path") or ""))
            except Exception: pass
    # reread chain
    rr=v_reread=reread_chain(task)
    errors+=["REREAD:"+e for e in rr.get("errors") or []]
    # post-review and reviewer coverage
    if final and Path(final).is_file() and md and md.is_file():
        pr=post_review(task,Path(final),md); errors+=["POSTREVIEW:"+e for e in pr["errors"]]
    cov=reviewer_coverage(task); errors+=["COVERAGE:"+e for e in cov["errors"]]
    # grounding-to-final content binding
    md_sha=sha(md) if md and md.is_file() else ""
    bound=False; hard_ok=False
    for g in gp:
        try:
            gj=load(g)
            if str(gj.get("manuscript_sha256") or "").lower()==md_sha and md_sha:
                bound=True
                s=gj.get("summary") if isinstance(gj.get("summary"),dict) else gj
                if s.get("hard_pass") is True: hard_ok=True
        except Exception: pass
    if gp and not bound: errors.append("GROUNDING_NOT_BOUND_TO_FINAL_SHA")
    if gp and bound and not hard_ok: errors.append("GROUNDING_HARD_PASS_FALSE")
    # closure/status machine ok
    try:
        import research_gate as gate
        if (task/"closure-attestation.json").is_file():
            cr=gate.check_closure_attestation(task,task/"closure-attestation.json")
            if not cr.get("ok"): errors += ["CLOSURE:"+e for e in cr.get("errors") or ["FAILED"]]
        if (task/"status.json").is_file():
            sr=gate.check_closure_status(task,task/"status.json")
            if not sr.get("ok"): errors += ["STATUS:"+e for e in sr.get("errors") or ["FAILED"]]
    except Exception as e:
        errors.append(f"GATE_CHECK_FAILED:{type(e).__name__}")
    # evidence pack content/hash coverage
    try:
        import research_rfc0005 as v5
        maxr=0
        for ap in audits:
            m=re.search(r"red-team-audit-r(\d+)\.json$", ap.name)
            if m: maxr=max(maxr,int(m.group(1)))
        if maxr and (task/"evidence-pack.json").is_file():
            ep=v5.evidence_pack_closure(task,maxr,task/"evidence-pack.json")
            for e in ep.get("errors") or []: errors.append("EVIDENCE_PACK:"+e)
    except Exception as e:
        errors.append(f"PACK_CHECK_FAILED:{type(e).__name__}")
    # reference metrics (informational + missing/gap are errors for new delivery)
    refs={"entries":0,"used_s_ids":0,"source_count":0,"orphan_sources":[],"number_gaps":[]}
    try:
        import research_rfc0005 as v5
        if md and md.is_file() and (task/"research-state.json").is_file():
            refs=v5.references_audit(md,task/"research-state.json")
            for e in refs.get("errors") or []: errors.append("REFERENCES:"+e)
    except Exception as e:
        errors.append(f"REFERENCES_CHECK_FAILED:{type(e).__name__}")
    return {"ok":not errors,"errors":errors,"managed":mm,"coverage":cov,"reread":rr,"references":refs,"grounding_bound":bound}

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="RFC-0006 canonical redteam prompt/audit, R+1 reread, managed manuscript and preflight")
    sub=ap.add_subparsers(dest="cmd",required=True)
    pp=sub.add_parser("redteam-prompt-validate"); pp.add_argument("--prompt",required=True); pp.add_argument("--audit")
    rr=sub.add_parser("reread-chain"); rr.add_argument("--task-dir",required=True); rr.add_argument("--rounds")
    pr=sub.add_parser("post-review"); pr.add_argument("--task-dir",required=True); pr.add_argument("--audit",required=True); pr.add_argument("--final-md",required=True)
    mm=sub.add_parser("managed-manuscript"); mm.add_argument("--task-dir",required=True)
    cov=sub.add_parser("reviewer-coverage"); cov.add_argument("--task-dir",required=True)
    dp=sub.add_parser("delivery-preflight"); dp.add_argument("--task-dir",required=True); dp.add_argument("--final-md"); dp.add_argument("--audit")
    ns=ap.parse_args(argv)
    if ns.cmd=="redteam-prompt-validate": res=validate_prompt(Path(ns.prompt),Path(ns.audit) if ns.audit else None)
    elif ns.cmd=="reread-chain": res=reread_chain(Path(ns.task_dir), ns.rounds.split(",") if ns.rounds else None)
    elif ns.cmd=="post-review": res=post_review(Path(ns.task_dir),Path(ns.audit),Path(ns.final_md))
    elif ns.cmd=="managed-manuscript": res=managed_manuscript(Path(ns.task_dir))
    elif ns.cmd=="reviewer-coverage": res=reviewer_coverage(Path(ns.task_dir))
    else: res=delivery_preflight(Path(ns.task_dir),Path(ns.final_md) if ns.final_md else None,Path(ns.audit) if ns.audit else None)
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok") else 1
if __name__=="__main__": raise SystemExit(main())
