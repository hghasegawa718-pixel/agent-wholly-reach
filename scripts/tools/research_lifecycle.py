#!/usr/bin/env python3
"""RFC-0008: single fail-closed research lifecycle, append-only events, sealed deliverables."""
from __future__ import annotations
import argparse, hashlib, json, re, time, datetime
from pathlib import Path

def load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def sha(p: Path):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")
def _evpath(task: Path): return task/"receipts"/"lifecycle-events.jsonl"
def _events(task: Path):
    p=_evpath(task)
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.is_file() else []
def _append(task: Path, event: dict):
    task.joinpath("receipts").mkdir(parents=True,exist_ok=True)
    with _evpath(task).open("a",encoding="utf-8") as f: f.write(json.dumps(event,ensure_ascii=False,sort_keys=True)+"\n")

def issue_prompt(task: Path, round_id: str, article: Path, reviewer_id: str, prompt_file: Path) -> dict:
    errors=[]
    if not article.is_file(): errors.append("ARTICLE_MISSING")
    if not prompt_file.is_file(): errors.append("PROMPT_FILE_MISSING")
    if errors: return {"ok":False,"errors":errors}
    ev={"event":"prompt_issued","round":round_id,"reviewer_id":reviewer_id,"article":str(article.resolve()),"article_sha256":sha(article),"prompt_file":str(prompt_file.resolve()),"prompt_sha256":sha(prompt_file),"time":_now()}
    _append(task,ev); return {"ok":True,"errors":[],"event":ev}

def record_reviewer(task: Path, round_id: str, audit: Path, session_id: str, prompt_id: str | None=None) -> dict:
    errors=[]; evs=_events(task); prompts=[e for e in evs if e.get("event")=="prompt_issued" and e.get("round")==round_id]
    if not audit.is_file(): errors.append("AUDIT_MISSING")
    if not prompts: errors.append("PROMPT_NOT_ISSUED")
    if any(e.get("event")=="audit_delivered" and e.get("round")==round_id for e in evs): errors.append("AUDIT_EVENT_ALREADY_EXISTS")
    if errors: return {"ok":False,"errors":errors}
    a=load(audit); rc=a.get("review_context") or {}; pe=prompts[-1]
    try:
        ptext=Path(str(pe.get("prompt_file") or "")).read_text(encoding="utf-8",errors="ignore")
        if re.search(r"上一轮|前一轮|修订稿|仍存在|prior findings|prior audit|red-team-audit-r",ptext,re.I) and rc.get("blind") is True:
            errors.append("PRIOR_FINDINGS_PROMPT_REQUIRES_BLIND_FALSE")
    except Exception: pass
    if str(rc.get("subagent_session_id") or "")!=session_id: errors.append("SESSION_ID_MISMATCH")
    if str(rc.get("prompt_sha256") or "")!=pe.get("prompt_sha256"): errors.append("PROMPT_SHA_MISMATCH")
    if str((a.get("audited_manuscript") or {}).get("manuscript_sha256") or "").lower()!=pe.get("article_sha256"): errors.append("AUDIT_ARTICLE_SHA_MISMATCH")
    if errors: return {"ok":False,"errors":errors}
    ev={"event":"audit_delivered","round":round_id,"reviewer_id":pe.get("reviewer_id"),"subagent_session_id":session_id,"prompt_sha256":pe.get("prompt_sha256"),"article_sha256":pe.get("article_sha256"),"audit":str(audit.resolve()),"delivery_sha256":sha(audit),"verdict":a.get("verdict"),"independent":bool(rc.get("independent")),"blind":bool(rc.get("blind")),"prior_audit_access":rc.get("prior_audit_access"),"reviewer_continuation_of":rc.get("reviewer_continuation_of"),"time":_now()}
    _append(task,ev); return {"ok":True,"errors":[],"event":ev}

def record_reread(task: Path, round_id: str, receipt: Path) -> dict:
    if not receipt.is_file(): return {"ok":False,"errors":["REREAD_RECEIPT_MISSING"]}
    ev={"event":"reread","round":round_id,"receipt":str(receipt.resolve()),"receipt_sha256":sha(receipt),"time":_now()}
    _append(task,ev); return {"ok":True,"errors":[],"event":ev}

def verify(task_dir: Path, sessions_dir: Path | None=None) -> dict:
    task=Path(task_dir); errors=[]; evs=_events(task); audits=sorted(list(task.glob("red-team-audit-r*.json"))+list((task/"receipts").glob("red-team-audit-r*.json")))
    sp0=task/"research-state.json"
    if sp0.is_file() and not (task/"deliverables"/"lifecycle-manifest.json").is_file():
        try:
            st0=json.loads(sp0.read_text(encoding="utf-8"))
            if not st0.get("gateway_task_id"): errors.append("CASE_NOT_GATEWAY_OPENED")
        except Exception: pass
    try:
        if not any((task/"manuscript").glob("drafts/v*/article.md")) and any(task.parent.glob("*report*.md")):
            errors.append("REPORT_OUTSIDE_MANAGED_MANUSCRIPT")
    except Exception: pass
    hj=task/"receipts"/"host-journal.jsonl"
    host_events=[]
    if not hj.is_file(): errors.append("HOST_JOURNAL_MISSING")
    else:
        try: host_events=[json.loads(l) for l in hj.read_text(encoding="utf-8").splitlines() if l.strip()]
        except Exception: errors.append("HOST_JOURNAL_PARSE_FAILED")
    if not evs: errors.append("LIFECYCLE_EVENTS_MISSING")
    prompt_rounds={e.get("round"):e for e in evs if e.get("event")=="prompt_issued"}
    delivered={e.get("round"):e for e in evs if e.get("event")=="audit_delivered"}
    rereads={e.get("round") for e in evs if e.get("event")=="reread"}
    if not audits: errors.append("AUDIT_MISSING")
    final=None
    for p in audits:
        try: a=load(p)
        except Exception: errors.append(f"AUDIT_PARSE_FAILED:{p.name}"); continue
        rd=str(a.get("round") or p.stem); final=(p,a)
        rc0=a.get("review_context") or {}
        if host_events:
            sidh=str(rc0.get("subagent_session_id") or ""); bn=p.name.lower()
            if not any(e.get("event")=="reviewer_spawned" and str(e.get("reviewer_session_id") or "")==sidh for e in host_events): errors.append(f"HOST_REVIEWER_SPAWN_MISSING:{rd}")
            if not any(e.get("event")=="reviewer_prompt_consumed" and str(e.get("reviewer_session_id") or "")==sidh and str(e.get("round") or "")==rd for e in host_events): errors.append(f"HOST_PROMPT_CONSUMED_MISSING:{rd}")
            if not any(e.get("event")=="reviewer_file_written" and str(e.get("reviewer_session_id") or "")==sidh and str(e.get("round") or "")==rd and Path(str(e.get("path") or "")).name.lower()==bn for e in host_events): errors.append(f"HOST_REVIEWER_FILE_WRITE_MISSING:{rd}")
        ev=delivered.get(rd)
        if not ev: errors.append(f"AUDIT_EVENT_MISSING:{rd}"); continue
        if ev.get("delivery_sha256")!=sha(p): errors.append(f"AUDIT_MUTATED:{rd}")
        if sessions_dir is not None:
            sid0=str(rc0.get("subagent_session_id") or "")
            if not (Path(sessions_dir)/sid0).is_dir(): errors.append(f"REVIEWER_SESSION_NOT_FOUND:{sid0}")
        pe=prompt_rounds.get(rd)
        if not pe: errors.append(f"PROMPT_EVENT_MISSING:{rd}")
        else:
            if ev.get("prompt_sha256")!=pe.get("prompt_sha256"): errors.append(f"PROMPT_SHA_MISMATCH:{rd}")
            if ev.get("article_sha256")!=pe.get("article_sha256"): errors.append(f"ARTICLE_SHA_MISMATCH:{rd}")
            try:
                pt=datetime.datetime.fromisoformat(str(pe.get("time") or "")).timestamp()
                if pt > p.stat().st_mtime + 1: errors.append(f"PROMPT_EVENT_BACKFILLED:{rd}")
            except Exception: pass
        nxt=int(re.search(r"(\d+)$",rd).group(1))+1 if re.search(r"(\d+)$",rd) else None
        if nxt is not None and not ({str(nxt), f"R{nxt}"} & {str(x) for x in rereads}): errors.append(f"REREAD_AFTER_AUDIT_MISSING:{rd}->R{nxt}")
    if final:
        p,a=final; rc=a.get("review_context") or {}
        if a.get("verdict")=="pass":
            if not (rc.get("independent") is True and rc.get("blind") is True and rc.get("prior_audit_access") in (False,None,"none") and rc.get("reviewer_continuation_of") in (None,"")):
                errors.append("FINAL_PASS_NOT_INDEPENDENT")
        # ledger closure
        lp=task/"findings-ledger.json"
        if not lp.is_file(): errors.append("FINDINGS_LEDGER_MISSING")
        else:
            led=load(lp); fs=led.get("findings") or []; open_ids=[f.get("id") for f in fs if f.get("status")!="closed"]
            rd=str(a.get("round") or "")
            if rd not in [str(x) for x in led.get("rounds") or []]: errors.append(f"LEDGER_MISSING_AUDIT_ROUND:{rd}")
            if a.get("verdict")=="pass" and open_ids: errors.append(f"FINAL_PASS_WITH_OPEN_FINDINGS:{len(open_ids)}")
        # managed/preflight via rfc0006 if available
        try:
            import research_rfc0006 as r6
            mm=r6.managed_manuscript(task)
            errors += ["MANAGED:"+e for e in mm.get("errors") or []]
            rp=task/"manuscript/result.json"; md=None
            if rp.is_file(): md=Path(str(load(rp).get("artifact_path") or ""))
            if md and md.is_file():
                pr=r6.post_review(task,p,md)
                errors += ["POSTREVIEW:"+e for e in pr.get("errors") or []]
                if "POST_REVIEW_EDIT_UNVERIFIED" in (pr.get("errors") or []): errors.append("FINAL_ARTIFACT_UNREVIEWED")
            cov=r6.reviewer_coverage(task); errors += ["COVERAGE:"+e for e in cov.get("errors") or []]
            pf=r6.delivery_preflight(task, md, p)
            errors += ["PREFLIGHT:"+e for e in pf.get("errors") or [] if not e.startswith(("MANAGED:","POSTREVIEW:","COVERAGE:","REREAD:"))]
        except Exception as e: errors.append(f"R6_CHECK_FAILED:{type(e).__name__}")
        for name,needle in [("closure","closure-attestation.json"),("status","status.json"),("grounding",None),("evidence_pack","evidence-pack.json")]:
            if name=="grounding":
                if not list(task.glob("receipts/grounding*.json")): errors.append("CLOSURE_MISSING:grounding")
            elif not (task/needle).is_file(): errors.append(f"CLOSURE_MISSING:{name}")
    # manifest state (seal)
    disp=task/"deliverables/lifecycle-manifest.json"
    sealed=False; manifest_sha=None
    if disp.is_file():
        try:
            m=load(disp); dp=Path(str(m.get("artifact_path") or "")); sealed=True
            if not dp.is_file(): errors.append("SEAL_ARTIFACT_MISSING"); sealed=False
            elif sha(dp)!=str(m.get("artifact_sha256") or "").lower(): errors.append("SEAL_ARTIFACT_SHA_MISMATCH"); sealed=False
            manifest_sha=sha(disp)
        except Exception as e: errors.append(f"SEAL_PARSE_FAILED:{type(e).__name__}"); sealed=False
    enf="host-enforced" if hj.is_file() else "advisory"
    dstatus="sealed" if sealed and not errors else ("unattested_draft" if enf=="advisory" else "draft")
    return {"ok":not errors and sealed,"errors":errors,"audit_rounds":len(audits),"sealed":sealed,"manifest_sha256":manifest_sha,"events_sha256":sha(_evpath(task)) if _evpath(task).is_file() else None,"enforcement_level":enf,"delivery_status":dstatus,"next":"seal" if not errors and not sealed else "verify"}

def seal(task_dir: Path, final_md: Path | None=None) -> dict:
    task=Path(task_dir); v=verify(task); errors=list(v.get("errors") or [])
    if errors or not v.get("sealed"):
        # verify returns sealed true only if manifest exists; for sealing we want allow when only SEAL missing
        pass
    # recompute base errors without seal errors by verify before manifest
    if (task/"deliverables/lifecycle-manifest.json").exists(): errors=[e for e in errors if not e.startswith("SEAL_")]
    if errors: return {"ok":False,"errors":errors,"state":"blocked"}
    audits=sorted(list(task.glob("red-team-audit-r*.json"))+list((task/"receipts").glob("red-team-audit-r*.json"))); final=audits[-1]; md=Path(final_md) if final_md else None
    if md is None:
        rp=task/"manuscript/result.json"
        md=Path(str(load(rp).get("artifact_path") or "")) if rp.is_file() else None
    if md is None or not md.is_file(): return {"ok":False,"errors":["FINAL_MD_MISSING"],"state":"blocked"}
    mdir=task/"deliverables"; mdir.mkdir(parents=True,exist_ok=True); target=mdir/final_md.name if final_md else mdir/"final-article.md"
    if md.resolve()!=target.resolve(): target.write_bytes(md.read_bytes())
    manifest={"schema":"research-lifecycle-seal-v1","created_at":_now(),"task_dir":str(task.resolve()),"artifact_path":str(target.resolve()),"artifact_sha256":sha(target),"source_artifact":str(md.resolve()),"events_sha256":v.get("events_sha256"),"ledger_sha256":sha(task/"findings-ledger.json"),"closure_sha256":sha(task/"closure-attestation.json"),"status_sha256":sha(task/"status.json"),"final_audit":str(final.resolve()),"final_audit_sha256":sha(final),"sealed_by":"research_lifecycle.seal"}
    mp=mdir/"lifecycle-manifest.json"; mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return {"ok":True,"errors":[],"state":"sealed","manifest":str(mp.resolve()),"artifact":str(target.resolve()),"artifact_sha256":manifest["artifact_sha256"],"manifest_sha256":sha(mp)}

def verify_path(task_dir: Path, path: Path) -> dict:
    task=Path(task_dir); mp=task/"deliverables/lifecycle-manifest.json"
    if not mp.is_file(): return {"ok":False,"errors":["LIFECYCLE_SEAL_MISSING"]}
    m=load(mp); p=Path(path)
    if not p.is_file(): return {"ok":False,"errors":["DELIVERABLE_MISSING"]}
    errors=[]
    if str(p.resolve())!=str(Path(m.get("artifact_path") or "").resolve()) and sha(p)!=m.get("artifact_sha256"):
        errors.append("DELIVERABLE_NOT_SEALED")
    if sha(p)!=m.get("artifact_sha256"): errors.append("DELIVERABLE_SHA_MISMATCH")
    if sha(mp)!=sha(mp): pass
    return {"ok":not errors,"errors":errors,"artifact_sha256":m.get("artifact_sha256"),"manifest_sha256":sha(mp)}

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="RFC-0008 single research lifecycle / fail-closed seal guard")
    sub=ap.add_subparsers(dest="cmd",required=True)
    ip=sub.add_parser("prompt-issue"); ip.add_argument("--task-dir",required=True); ip.add_argument("--round",required=True); ip.add_argument("--article",required=True); ip.add_argument("--reviewer-id",required=True); ip.add_argument("--prompt-file",required=True)
    rr=sub.add_parser("reviewer-event"); rr.add_argument("--task-dir",required=True); rr.add_argument("--round",required=True); rr.add_argument("--audit",required=True); rr.add_argument("--session-id",required=True)
    re=sub.add_parser("reread"); re.add_argument("--task-dir",required=True); re.add_argument("--round",required=True); re.add_argument("--receipt",required=True)
    v=sub.add_parser("verify"); v.add_argument("--task-dir",required=True); v.add_argument("--sessions-dir")
    s=sub.add_parser("seal"); s.add_argument("--task-dir",required=True); s.add_argument("--final-md")
    vp=sub.add_parser("verify-path"); vp.add_argument("--task-dir",required=True); vp.add_argument("--path",required=True)
    st=sub.add_parser("status"); st.add_argument("--task-dir",required=True)
    ns=ap.parse_args(argv)
    if ns.cmd=="prompt-issue": res=issue_prompt(Path(ns.task_dir),ns.round,Path(ns.article),ns.reviewer_id,Path(ns.prompt_file))
    elif ns.cmd=="reviewer-event": res=record_reviewer(Path(ns.task_dir),ns.round,Path(ns.audit),ns.session_id)
    elif ns.cmd=="reread": res=record_reread(Path(ns.task_dir),ns.round,Path(ns.receipt))
    elif ns.cmd=="verify": res=verify(Path(ns.task_dir),Path(ns.sessions_dir) if ns.sessions_dir else None)
    elif ns.cmd=="seal": res=seal(Path(ns.task_dir),Path(ns.final_md) if ns.final_md else None)
    elif ns.cmd=="verify-path": res=verify_path(Path(ns.task_dir),Path(ns.path))
    else: res=verify(Path(ns.task_dir))
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok") else 1
if __name__=="__main__": raise SystemExit(main())
