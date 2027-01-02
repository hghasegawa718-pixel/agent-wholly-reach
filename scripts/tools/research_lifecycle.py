#!/usr/bin/env python3
"""RFC-0008: single fail-closed research lifecycle, append-only events, sealed deliverables."""
from __future__ import annotations
import argparse, hashlib, json, re, time, datetime
from pathlib import Path

if __package__:
    from . import research_host_evidence as evidence, research_harness as harness
else:
    import research_host_evidence as evidence
    import research_harness as harness


def _audits(task):
    paths = [p for directory in (task, task/'receipts') for p in directory.glob('red-team-audit-r*.json')]
    def order(p):
        match = re.fullmatch(r'red-team-audit-r([0-9]{1,9})', p.stem)
        return int(match[1]) if match else -1
    return sorted(paths, key=order)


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
        prompt = Path(pe['prompt_file']).read_bytes()
        if hashlib.sha256(prompt).hexdigest() != pe['prompt_sha256']:
            errors.append('PROMPT_FILE_CHANGED')
        ptext = prompt.decode('utf-8-sig')
        # A canonical prompt must name its own output and may show the rN pattern.
        # Neither is evidence of a previous review.
        current = re.fullmatch(r'R([0-9]{1,9})', round_id)
        refs = re.findall(r'red-team-audit-r([0-9]{1,9})\b', ptext, re.I)
        earlier = current and any(int(n) < int(current[1]) for n in refs)
        if rc.get('blind') is True and (earlier or re.search(
                r'上一轮|前一轮|修订稿|仍存在|prior findings|prior audit', ptext, re.I)):
            errors.append('PRIOR_FINDINGS_PROMPT_REQUIRES_BLIND_FALSE')
    except (OSError, UnicodeError, ValueError, KeyError, TypeError):
        errors.append('PROMPT_FILE_INVALID')
    if a.get('round') != round_id:
        errors.append('AUDIT_ROUND_MISMATCH')
    if str(rc.get("subagent_session_id") or "")!=session_id: errors.append("SESSION_ID_MISMATCH")
    if str(rc.get("prompt_sha256") or "")!=pe.get("prompt_sha256"): errors.append("PROMPT_SHA_MISMATCH")
    if str((a.get("audited_manuscript") or {}).get("manuscript_sha256") or "").lower()!=pe.get("article_sha256"): errors.append("AUDIT_ARTICLE_SHA_MISMATCH")
    if errors: return {"ok":False,"errors":errors}
    ev={"event":"audit_delivered","round":round_id,"reviewer_id":pe.get("reviewer_id"),"subagent_session_id":session_id,"prompt_sha256":pe.get("prompt_sha256"),"article_sha256":pe.get("article_sha256"),"audit":str(audit.resolve()),"delivery_sha256":sha(audit),"verdict":a.get("verdict"),"independent":bool(rc.get("independent")),"blind":bool(rc.get("blind")),"prior_audit_access":rc.get("prior_audit_access"),"reviewer_continuation_of":rc.get("reviewer_continuation_of"),"time":_now()}
    _append(task,ev); return {"ok":True,"errors":[],"event":ev}

def record_reread(task: Path, round_id: str, receipt: Path) -> dict:
    if not receipt.is_file(): return {"ok":False,"errors":["REREAD_RECEIPT_MISSING"]}
    check = _reread_check(receipt, round_id)
    if not check["ok"]:
        return {"ok":False,"errors":check["errors"]}
    ev={"event":"reread","round":round_id,"receipt":str(receipt.resolve()),"receipt_sha256":sha(receipt),"time":_now()}
    _append(task,ev); return {"ok":True,"errors":[],"event":ev}


def _reread_check(receipt: Path, round_id) -> dict:
    """Validate reread content through the single gate implementation."""
    try:
        import research_gate as gate
        return gate.check_reread_for_round(Path(receipt), round_id)
    except Exception as exc:  # fail closed: a missing validator cannot approve a receipt
        return {"ok":False,"errors":[f"REREAD_VALIDATOR_UNAVAILABLE:{type(exc).__name__}"]}


def verify(task_dir: Path, sessions_dir: Path | None=None) -> dict:
    task = Path(task_dir).resolve()
    errors = []
    audits = _audits(task)
    bindings = {}
    task_id = None
    try:
        task_id = load(task / 'research-state.json').get('gateway_task_id')
    except (OSError, ValueError, AttributeError):
        pass
    if not task_id:
        errors.append('CASE_NOT_GATEWAY_OPENED')
    evs, events_hash = [], None
    try:
        raw = _evpath(task).read_bytes() if _evpath(task).is_file() else b''
        events_hash = hashlib.sha256(raw).hexdigest() if raw else None
        evs = [json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
        if not all(isinstance(e, dict) and isinstance(e.get('round'), str) and e.get('event') in ('prompt_issued', 'audit_delivered', 'reread') for e in evs):
            raise ValueError('invalid event')
    except (ValueError, OSError, RecursionError):
        evs = []
        errors.append('LIFECYCLE_EVENTS_INVALID')
    try:
        if not any((task/"manuscript").glob("drafts/v*/article.md")) and any(task.parent.glob("*report*.md")):
            errors.append("REPORT_OUTSIDE_MANAGED_MANUSCRIPT")
    except Exception: pass
    if not evs: errors.append("LIFECYCLE_EVENTS_MISSING")
    prompt_rounds={e.get("round"):e for e in evs if e.get("event")=="prompt_issued"}
    delivered={e.get("round"):e for e in evs if e.get("event")=="audit_delivered"}
    rereads={e.get("round") for e in evs if e.get("event")=="reread"}
    for e in evs:
        if e['event'] == 'reread':
            label = str(e.get('round') or '?')
            try:
                receipt = Path(e['receipt']).resolve(strict=True)
                if not receipt.is_relative_to(task) or sha(receipt) != e['receipt_sha256']:
                    errors.append('REREAD_RECEIPT_CHANGED:' + label)
                    continue
            except (KeyError, OSError, TypeError, ValueError, RuntimeError):
                errors.append('REREAD_RECEIPT_INVALID:' + label)
                continue
            check = _reread_check(receipt, label)
            if not check["ok"]:
                errors.append('REREAD_RECEIPT_INVALID:' + label + ':' + ','.join(check["errors"]))
    if not audits: errors.append("AUDIT_MISSING")
    final=None
    for p in audits:
        try:
            a = load(p)
            rc0 = a['review_context']
            if not isinstance(rc0, dict) or not isinstance(a.get('audited_manuscript'), dict):
                raise ValueError('audit context')
        except (OSError, ValueError, KeyError, TypeError):
            errors.append(f'AUDIT_PARSE_FAILED:{p.name}')
            continue
        rd = str(a.get('round') or '')
        if not re.fullmatch(r'R[0-9]{1,9}', rd) or p.stem != 'red-team-audit-r' + rd[1:] or rd in bindings:
            errors.append(f'AUDIT_ROUND_INVALID:{p.name}')
            continue
        final = (p, a)
        ev=delivered.get(rd)
        if not ev: errors.append(f"AUDIT_EVENT_MISSING:{rd}"); continue
        if ev.get("delivery_sha256")!=sha(p): errors.append(f"AUDIT_MUTATED:{rd}")
        sid = rc0.get('subagent_session_id')
        if not harness.stable_id(sid) or sid != ev.get('subagent_session_id'):
            errors.append(f'SESSION_ID_MISMATCH:{rd}')
        elif sessions_dir is not None:
            root = Path(sessions_dir).resolve()
            candidate = (root / sid).resolve()
            if candidate.parent != root or not candidate.is_dir():
                errors.append(f'REVIEWER_SESSION_NOT_FOUND:{sid}')
        pe=prompt_rounds.get(rd)
        if not pe: errors.append(f"PROMPT_EVENT_MISSING:{rd}")
        else:
            bindings[rd] = {'session_id': sid, 'prompt': Path(str(pe.get('prompt_file') or '')).resolve(),
                            'prompt_sha256': pe.get('prompt_sha256'), 'audit': p.resolve(), 'audit_sha256': sha(p)}
            if (a['audited_manuscript'].get('manuscript_sha256') != pe.get('article_sha256')
                    or rc0.get('prompt_sha256') != pe.get('prompt_sha256')):
                errors.append(f'AUDIT_BINDING_MISMATCH:{rd}')
            if ev.get("prompt_sha256")!=pe.get("prompt_sha256"): errors.append(f"PROMPT_SHA_MISMATCH:{rd}")
            if ev.get("article_sha256")!=pe.get("article_sha256"): errors.append(f"ARTICLE_SHA_MISMATCH:{rd}")
            try:
                pt=datetime.datetime.fromisoformat(str(pe.get("time") or "")).timestamp()
                if pt > p.stat().st_mtime + 1: errors.append(f"PROMPT_EVENT_BACKFILLED:{rd}")
            except Exception: pass
        nxt=int(re.search(r"(\d+)$",rd).group(1))+1 if re.search(r"(\d+)$",rd) else None
        if nxt is not None and not ({str(nxt), f"R{nxt}"} & {str(x) for x in rereads}): errors.append(f"REREAD_AFTER_AUDIT_MISSING:{rd}->R{nxt}")
    if (set(bindings) != set(delivered) or set(bindings) != set(prompt_rounds)
            or len(delivered) != sum(e.get('event') == 'audit_delivered' for e in evs)
            or len(prompt_rounds) != sum(e.get('event') == 'prompt_issued' for e in evs)):
        errors.append('LIFECYCLE_ROUND_SET_MISMATCH')
    if final:
        p,a=final; rc=a.get("review_context") or {}
        if a.get('verdict') != 'pass':
            errors.append('FINAL_VERDICT_NOT_PASS')
        if a.get("verdict")=="pass":
            if not (rc.get("independent") is True and rc.get("blind") is True and rc.get("prior_audit_access") in (False,None,"none") and rc.get("reviewer_continuation_of") in (None,"")):
                errors.append("FINAL_PASS_NOT_INDEPENDENT")
        # ledger closure
        lp=task/"findings-ledger.json"
        if not lp.is_file(): errors.append("FINDINGS_LEDGER_MISSING")
        else:
            try:
                led = load(lp)
                if not isinstance(led.get('rounds'), list) or not isinstance(led.get('findings'), list):
                    raise ValueError('ledger fields')
                open_ids = [f.get('id') for f in led['findings'] if f.get('status') != 'closed']
            except (OSError, TypeError, ValueError, AttributeError, RecursionError):
                errors.append('FINDINGS_LEDGER_INVALID')
                led, open_ids = {}, []
            rd=str(a.get("round") or "")
            if rd not in [str(x) for x in led.get("rounds") or []]: errors.append(f"LEDGER_MISSING_AUDIT_ROUND:{rd}")
            if a.get("verdict")=="pass" and open_ids: errors.append(f"FINAL_PASS_WITH_OPEN_FINDINGS:{len(open_ids)}")
        # managed/preflight via rfc0006 if available
        try:
            if __package__:
                from . import research_rfc0006 as r6
            else:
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
    disp = task / 'deliverables/lifecycle-manifest.json'
    sealed = False
    manifest_sha = artifact = None
    if disp.is_file():
        try:
            if disp.resolve(strict=True) != disp:
                raise ValueError('redirected manifest')
            raw_manifest = disp.read_bytes()
            m = json.loads(raw_manifest)
            manifest_sha = hashlib.sha256(raw_manifest).hexdigest()
            artifact = Path(m['artifact_path']).resolve(strict=True)
            sealed = (final is not None and m.get('schema') == 'research-lifecycle-seal-v1'
                      and m.get('sealed_by') == 'research_lifecycle.seal' and m.get('task_dir') == str(task)
                      and artifact.parent == task/'deliverables' and m.get('events_sha256') == events_hash
                      and m.get('artifact_sha256') == sha(artifact) == final[1]['audited_manuscript']['manuscript_sha256']
                      and m.get('final_audit_sha256') == sha(final[0]) and m.get('final_audit') == str(final[0].resolve())
                      and m.get('ledger_sha256') == sha(task/'findings-ledger.json')
                      and m.get('closure_sha256') == sha(task/'closure-attestation.json')
                      and m.get('status_sha256') == sha(task/'status.json'))
            if not sealed:
                errors.append('SEAL_BINDING_MISMATCH')
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, AttributeError):
            errors.append('SEAL_INVALID')
    level, proof_errors = evidence.verify(task, task_id, bindings, events_hash, manifest_sha, artifact)
    errors.extend(proof_errors)
    if not errors:
        if __package__:
            from . import research_gateway as gateway
        else:
            import research_gateway as gateway
        opened = {'ok': True, 'task_id': task_id, 'task_dir': str(task), 'gateway_task_opened': True,
                  'article': str((task/'manuscript/drafts/v0001/article.md').resolve())}
        required = [('task_open', gateway._sha(opened))]
        for event in evs:
            action = {'prompt_issued':'prompt_issue', 'audit_delivered':'reviewer_event', 'reread':'reread'}.get(event['event'])
            if action:
                required.append((action, gateway._sha({'ok': True, 'errors': [], 'event': event})))
        if sealed:
            required.append(('seal', gateway._sha(_seal_result(disp, artifact, m, manifest_sha))))
        errors.extend(gateway.verify_receipts(required=required)['errors'])
    accepted = bool(sealed and not errors and level != 'advisory')
    return {'ok': accepted, 'accepted': accepted, 'errors': errors, 'audit_rounds': len(audits), 'sealed': sealed,
            'manifest_sha256': manifest_sha, 'events_sha256': events_hash,
            'enforcement_level': level if accepted else 'advisory',
            'delivery_status': 'sealed' if accepted else 'unattested_draft',
            'e2e_evidence': 'signed-delivery' if accepted else 'none',
            'next': 'seal' if not errors and not sealed else 'verify'}


def _seal_result(mp, target, manifest, digest):
    return {'ok': True, 'errors': [], 'state': 'sealed', 'manifest': str(mp.resolve()),
            'artifact': str(target.resolve()), 'artifact_sha256': manifest['artifact_sha256'], 'manifest_sha256': digest}


def seal(task_dir: Path, final_md: Path | None=None) -> dict:
    task=Path(task_dir); v=verify(task); errors=list(v.get("errors") or [])
    if v.get('sealed'):
        errors.append('ALREADY_SEALED')
    if errors: return {"ok":False,"errors":errors,"state":"blocked"}
    final = _audits(task)[-1]
    md = Path(final_md) if final_md else None
    if md is None:
        rp=task/"manuscript/result.json"
        md=Path(str(load(rp).get("artifact_path") or "")) if rp.is_file() else None
    if md is None or not md.is_file(): return {"ok":False,"errors":["FINAL_MD_MISSING"],"state":"blocked"}
    mdir=task/"deliverables"; mdir.mkdir(parents=True,exist_ok=True); target=mdir/final_md.name if final_md else mdir/"final-article.md"
    data = md.read_bytes()
    if hashlib.sha256(data).hexdigest() != load(final)['audited_manuscript']['manuscript_sha256']:
        return {'ok': False, 'errors': ['FINAL_ARTIFACT_UNREVIEWED'], 'state': 'blocked'}
    if target.resolve().parent != task.resolve() / 'deliverables' or target.name.lower() == 'lifecycle-manifest.json':
        return {'ok': False, 'errors': ['DELIVERY_PATH_INVALID'], 'state': 'blocked'}
    if md.resolve() != target.resolve():
        target.write_bytes(data)
    manifest={"schema":"research-lifecycle-seal-v1","created_at":_now(),"task_dir":str(task.resolve()),"artifact_path":str(target.resolve()),"artifact_sha256":sha(target),"source_artifact":str(md.resolve()),"events_sha256":v.get("events_sha256"),"ledger_sha256":sha(task/"findings-ledger.json"),"closure_sha256":sha(task/"closure-attestation.json"),"status_sha256":sha(task/"status.json"),"final_audit":str(final.resolve()),"final_audit_sha256":sha(final),"sealed_by":"research_lifecycle.seal"}
    mp=mdir/"lifecycle-manifest.json"; mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return _seal_result(mp, target, manifest, sha(mp))

def verify_path(task_dir: Path, path: Path) -> dict:
    task=Path(task_dir); mp=task/"deliverables/lifecycle-manifest.json"
    if not mp.is_file(): return {"ok":False,"errors":["LIFECYCLE_SEAL_MISSING"]}
    m=load(mp); p=Path(path)
    if not p.is_file(): return {"ok":False,"errors":["DELIVERABLE_MISSING"]}
    errors=[]
    if str(p.resolve())!=str(Path(m.get("artifact_path") or "").resolve()):
        errors.append("DELIVERABLE_NOT_SEALED")
    if sha(p)!=m.get("artifact_sha256"): errors.append("DELIVERABLE_SHA_MISMATCH")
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
