#!/usr/bin/env python3
"""RFC-0005: immutable red-team audit handoff, strict all-round schema, independent final and final-artifact binding."""
from __future__ import annotations
import argparse, hashlib, json, re, time
from pathlib import Path

if __package__:
    from .research_harness import stable_id
else:
    from research_harness import stable_id

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")

def load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))

def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def validate_audit_strict(audit_path: Path, roles_path: Path | None = None) -> dict:
    errors=[]; a=load(audit_path); am=a.get("audited_manuscript") or {}; rc=a.get("review_context") or {}
    if not HEX64.fullmatch(str(am.get("composite_sha256") or "")):
        errors.append("AUDITED_COMPOSITE_MISSING")
    for k in ("reviewer_id","subagent_session_id","independent","blind","prior_audit_access","reviewer_continuation_of","prompt_sha256","roles_sha256","fresh_refetch"):
        if k not in rc: errors.append(f"REVIEW_CONTEXT_MISSING:{k}")
    sid = rc.get("subagent_session_id")
    if not stable_id(sid) or sid == rc.get("reviewer_id"): errors.append("SUBAGENT_SESSION_ID_NOT_UUID")
    for k in ("prompt_sha256","roles_sha256"):
        if rc.get(k) and not HEX64.fullmatch(str(rc[k])): errors.append(f"REVIEW_HASH_INVALID:{k}")
    if roles_path is not None and rc.get("roles_sha256") != sha(roles_path):
        errors.append("ROLES_SHA256_MISMATCH")
    ind=rc.get("independent"); blind=rc.get("blind"); prior=rc.get("prior_audit_access"); cont=rc.get("reviewer_continuation_of")
    if ind is True and prior not in (False,"none",None): errors.append("INDEPENDENT_WITH_PRIOR_AUDIT_ACCESS")
    if blind is True and prior not in (False,"none",None): errors.append("BLIND_WITH_PRIOR_AUDIT_ACCESS")
    if cont not in (None,"") and (ind is True or blind is True): errors.append("CONTINUATION_MARKED_INDEPENDENT")
    fr=rc.get("fresh_refetch")
    if not isinstance(fr,dict): errors.append("FRESH_REFETCH_NOT_OBJECT")
    else:
        if fr.get("scope") not in ("full","partial","limited","none"): errors.append("FRESH_REFETCH_SCOPE_INVALID")
        if rc.get("fresh_native_refetch_performed") is True and not isinstance(fr.get("sources_refetched"),list): errors.append("FRESH_REFETCH_SOURCES_MISSING")
    res=a.get("resolves") or {}; notes=a.get("resolve_notes") or {}
    if isinstance(res,dict) and res and not isinstance(notes,dict): errors.append("RESOLVE_NOTES_MISSING")
    if isinstance(res,dict) and isinstance(notes,dict) and res and set(res)!=set(notes): errors.append("RESOLVE_NOTES_KEY_MISMATCH")
    return {"ok":not errors,"errors":errors,"schema":a.get("schema"),"round":a.get("round")}

def _handoff_path(task_dir: Path) -> Path:
    return task_dir/"receipts"/"reviewer-handoffs.jsonl"

def append_handoff(task_dir: Path, audit_path: Path, reviewer_id: str, session_id: str, transcript_path: Path | None = None) -> dict:
    errors=[]; a=load(audit_path); rd=str(a.get("round") or ""); hp=_handoff_path(task_dir); existing=[]
    if hp.exists():
        existing=[json.loads(l) for l in hp.read_text(encoding="utf-8").splitlines() if l.strip()]
    if any(x.get("round")==rd for x in existing): errors.append("HANDOFF_ALREADY_EXISTS")
    if not stable_id(session_id) or session_id == reviewer_id: errors.append("SESSION_ID_NOT_UUID")
    if (a.get('review_context') or {}).get('subagent_session_id') != session_id:
        errors.append('SESSION_ID_MISMATCH')
    if errors: return {"ok":False,"errors":errors}
    rec={"schema":"drl-reviewer-handoff-v1","round":rd,"reviewer_id":reviewer_id,"subagent_session_id":session_id,"delivery_sha256":sha(audit_path),"audit":str(audit_path),"transcript_sha256":sha(transcript_path) if transcript_path and transcript_path.exists() else None,"recorded_at":time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    hp.parent.mkdir(parents=True,exist_ok=True)
    with hp.open("a",encoding="utf-8") as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
    return {"ok":True,"errors":[],"record":rec}

def verify_handoff(task_dir: Path, audit_path: Path) -> dict:
    a=load(audit_path); rd=str(a.get("round") or ""); hp=_handoff_path(task_dir); errors=[]
    records=[json.loads(l) for l in hp.read_text(encoding="utf-8").splitlines() if l.strip()] if hp.exists() else []
    rec=next((x for x in records if x.get("round")==rd),None)
    if rec is None: errors.append("HANDOFF_MISSING")
    elif rec.get("delivery_sha256")!=sha(audit_path): errors.append("AUDIT_MUTATED_AFTER_DELIVERY")
    return {"ok":not errors,"errors":errors,"round":rd,"delivery_sha256":rec.get("delivery_sha256") if rec else None,"current_sha256":sha(audit_path)}

def check_all_audits(task_dir: Path, roles_path: Path | None=None) -> dict:
    errors=[]; results={}
    for p in sorted(task_dir.glob("red-team-audit-r*.json")):
        r=validate_audit_strict(p,roles_path); h=verify_handoff(task_dir,p); results[p.name]={"audit":r,"handoff":h}
        errors += [f"{p.name}:{e}" for e in r["errors"]] + [f"{p.name}:{e}" for e in h["errors"]]
    if not results: errors.append("NO_AUDITS")
    return {"ok":not errors,"errors":errors,"results":results}

def final_independence(audit_path: Path) -> dict:
    a=load(audit_path); rc=a.get("review_context") or {}; errors=[]; ind=bool(rc.get("independent")); blind=bool(rc.get("blind")); cont=rc.get("reviewer_continuation_of")
    if a.get("verdict")=="pass":
        if not ind or not blind or cont not in (None,""): errors.append("FINAL_PASS_NOT_INDEPENDENT")
    return {"ok":not errors,"errors":errors,"independent_final_pass": bool(a.get("verdict")=="pass" and ind and blind and cont in (None,""))}

def grounding_binding(grounding_path: Path, result_path: Path) -> dict:
    g=load(grounding_path); r=load(result_path); errors=[]; req=("manuscript_sha256","result_sha256","research_state_sha256","revision")
    for k in req:
        if not g.get(k): errors.append(f"GROUNDING_BINDING_MISSING:{k}")
    if g.get("manuscript_sha256") != r.get("sha256"): errors.append("GROUNDING_MANUSCRIPT_SHA_MISMATCH")
    if g.get("result_sha256") != sha(result_path): errors.append("GROUNDING_RESULT_SHA_MISMATCH")
    if g.get("research_state_sha256") != r.get("ledger_sha256"): errors.append("GROUNDING_STATE_SHA_MISMATCH")
    if str(g.get("revision")) != str(r.get("version")): errors.append("GROUNDING_REVISION_MISMATCH")
    return {"ok":not errors,"errors":errors}

def references_audit(manuscript_path: Path, state_path: Path) -> dict:
    md=Path(manuscript_path).read_text(encoding="utf-8"); state=load(state_path); errors=[]
    refs=md.split("## 参考文献",1)[1] if "## 参考文献" in md else ""
    nums=[int(x) for x in re.findall(r"^\[(\d+)\]",refs,re.M)]; used=set(re.findall(r"\[(S\d{3})\]",md)); ids={x.get("id") for x in state.get("sources") or []}; orphan=sorted(ids-used)
    if not nums: errors.append("REFERENCES_MISSING")
    if len(nums)!=len(set(nums)): errors.append("REFERENCES_DUPLICATE_NUMBERS")
    gaps=[i for i in range(1,max(nums)+1) if i not in nums] if nums else []
    if gaps: errors.append("REFERENCES_NUMBER_GAPS")
    if orphan: errors.append("ORPHAN_SOURCES:"+",".join(orphan))
    return {"ok":not errors,"errors":errors,"entries":len(nums),"used_s_ids":len(used),"source_count":len(ids),"orphan_sources":orphan,"number_gaps":gaps}

def evidence_pack_closure(task_dir: Path, final_round: int, pack_path: Path | None=None) -> dict:
    p=pack_path or task_dir/"evidence-pack.json"; ep=load(p); paths=[str(x.get("path")) for x in ep.get("files") or []]; joined="\n".join(paths); errors=[]
    for i in range(1,final_round+1):
        if f"red-team-audit-r{i}.json" not in joined: errors.append(f"PACK_MISSING_AUDIT_R{i}")
    for k,needle in [("closure_attestation","closure-attestation"),("findings_ledger","findings-ledger.json"),("result","result.json"),("grounding","grounding"),("proofreading","proofreading"),("plan","plan.json")]:
        if needle not in joined: errors.append(f"PACK_MISSING:{k}")
    bad=[]
    for x in ep.get("files") or []:
        q=Path(x.get("path") or ""); q=q if q.is_absolute() else task_dir/q
        if not q.exists(): bad.append(f"MISSING:{x.get('path')}")
        elif sha(q)!=x.get("sha256") or q.stat().st_size!=x.get("bytes"): bad.append(f"HASH_MISMATCH:{x.get('path')}")
    errors+=bad
    return {"ok":not errors,"errors":errors,"members":len(paths),"final_round":final_round}

def main(argv=None) -> int:
    ap=argparse.ArgumentParser(description="RFC-0005 immutable handoff / strict all-audits / final independence / artifact binding")
    sub=ap.add_subparsers(dest="cmd",required=True)
    sa=sub.add_parser("strict-audit"); sa.add_argument("--audit",required=True); sa.add_argument("--roles")
    ca=sub.add_parser("check-all"); ca.add_argument("--task-dir",required=True); ca.add_argument("--roles")
    hd=sub.add_parser("handoff"); hd.add_argument("--task-dir",required=True); hd.add_argument("--audit",required=True); hd.add_argument("--reviewer-id",required=True); hd.add_argument("--session-id",required=True); hd.add_argument("--transcript")
    vh=sub.add_parser("verify-handoff"); vh.add_argument("--task-dir",required=True); vh.add_argument("--audit",required=True)
    fi=sub.add_parser("final-independence"); fi.add_argument("--audit",required=True)
    gb=sub.add_parser("grounding-binding"); gb.add_argument("--grounding",required=True); gb.add_argument("--result",required=True)
    ra=sub.add_parser("references"); ra.add_argument("--manuscript",required=True); ra.add_argument("--state",required=True)
    ec=sub.add_parser("pack-closure"); ec.add_argument("--task-dir",required=True); ec.add_argument("--final-round",type=int,required=True); ec.add_argument("--pack")
    ns=ap.parse_args(argv)
    if ns.cmd=="strict-audit": res=validate_audit_strict(Path(ns.audit),Path(ns.roles) if ns.roles else None)
    elif ns.cmd=="check-all": res=check_all_audits(Path(ns.task_dir),Path(ns.roles) if ns.roles else None)
    elif ns.cmd=="handoff": res=append_handoff(Path(ns.task_dir),Path(ns.audit),ns.reviewer_id,ns.session_id,Path(ns.transcript) if ns.transcript else None)
    elif ns.cmd=="verify-handoff": res=verify_handoff(Path(ns.task_dir),Path(ns.audit))
    elif ns.cmd=="final-independence": res=final_independence(Path(ns.audit))
    elif ns.cmd=="grounding-binding": res=grounding_binding(Path(ns.grounding),Path(ns.result))
    elif ns.cmd=="references": res=references_audit(Path(ns.manuscript),Path(ns.state))
    else: res=evidence_pack_closure(Path(ns.task_dir),ns.final_round,Path(ns.pack) if ns.pack else None)
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok") else 1
if __name__=="__main__": raise SystemExit(main())
