#!/usr/bin/env python3
"""RFC-0011 External DRL Trust Gateway: portable JSON-RPC/CLI core with external hash-chained receipts."""
from __future__ import annotations
import argparse, base64, hashlib, hmac, json, os, sys, time, shlex, subprocess, re, uuid
from pathlib import Path
import research_lifecycle as lc
import research_e2e_admission as adm

def _home() -> Path:
    root=Path(os.environ.get("DRL_GATEWAY_HOME") or (Path.home()/".dsh"/"drl-gateway"))
    root.mkdir(parents=True,exist_ok=True); return root

def _key() -> bytes:
    p=_home()/"receipt.key"
    if not p.is_file():
        p.write_bytes(os.urandom(32))
        try:
            os.chmod(p,0o600)
        except Exception:
            pass
    return p.read_bytes()

def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def _receipts_path() -> Path: return _home()/"receipts.jsonl"

def _append_receipt(action: str, args: dict, result: dict) -> dict:
    rp=_receipts_path(); prev="0"*64; seq=1
    if rp.is_file():
        lines=[l for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()]
        if lines:
            last=json.loads(lines[-1]); prev=last.get("entry_hash",prev); seq=int(last.get("seq",0))+1
    body={"seq":seq,"time":time.strftime("%Y-%m-%dT%H:%M:%S%z"),"action":action,"args_hash":_sha(args),"decision":"allow" if result.get("ok",True) else "deny","result_hash":_sha(result),"prev_hash":prev,"policy":"drl-gateway-v1"}
    eh=_sha(body); sig=hmac.new(_key(),eh.encode(),hashlib.sha256).hexdigest()
    rec={**body,"entry_hash":eh,"hmac_sha256":sig}
    with rp.open("a",encoding="utf-8") as f: f.write(json.dumps(rec,ensure_ascii=False,sort_keys=True)+"\n")
    return rec

def _lease_file(): return _home()/"leases.jsonl"
def _lease_sign(payload: bytes) -> str:
    return hmac.new(_key(),payload,hashlib.sha256).hexdigest()
def issue_lease(action: str, resource: str, ttl: int=120, subject: str="agent"):
    def run():
        body={"action":action,"resource":resource,"subject":subject,"exp":int(time.time())+int(ttl),"jti":os.urandom(8).hex(),"single_use":True}
        payload=base64.urlsafe_b64encode(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).decode(); token=payload+"."+_lease_sign(payload.encode()); return {"ok":True,"token":token,"lease":body}
    return _wrap("issue_lease",{"action":action,"resource":resource,"ttl":ttl,"subject":subject},run)
def verify_lease(token: str, action: str, resource: str):
    errors=[]; body={}
    try:
        payload,sig=token.split(".",1); body=json.loads(base64.urlsafe_b64decode(payload.encode()).decode())
        if not hmac.compare_digest(_lease_sign(payload.encode()),sig): errors.append("LEASE_SIGNATURE_INVALID")
        if body.get("action")!=action: errors.append("LEASE_ACTION_MISMATCH")
        if body.get("resource")!=resource: errors.append("LEASE_RESOURCE_MISMATCH")
        if int(body.get("exp",0)) < int(time.time()): errors.append("LEASE_EXPIRED")
        used={json.loads(l).get("jti") for l in _lease_file().read_text(encoding="utf-8").splitlines() if l.strip()} if _lease_file().is_file() else set()
        if body.get("jti") in used: errors.append("LEASE_ALREADY_USED")
        if not errors:
            with _lease_file().open("a",encoding="utf-8") as f: f.write(json.dumps({"jti":body.get("jti"),"used_at":time.time()})+"\n")
    except Exception as e: errors.append(f"LEASE_INVALID:{type(e).__name__}")
    return _wrap("verify_lease",{"action":action,"resource":resource},lambda:({"ok":not errors,"errors":errors,"lease":body} if not errors else {"ok":False,"errors":errors,"lease":body}))

def _policy():
    p=_home()/"policy.json"
    if not p.is_file(): return {"version":1,"default":"allow","allow_actions":["*"]}
    try: return json.loads(p.read_text(encoding="utf-8"))
    except Exception: return {"version":1,"default":"deny","allow_actions":[],"error":"POLICY_PARSE_FAILED"}

def _policy_allow(action):
    pol=_policy(); allow=pol.get("allow_actions") or []
    if pol.get("policy_command"):
        try:
            cmd=shlex.split(str(pol["policy_command"])) if isinstance(pol["policy_command"],str) else list(pol["policy_command"])
            cp=subprocess.run(cmd,input=json.dumps({"action":action,"policy":pol}),text=True,capture_output=True,timeout=10)
            out=json.loads((cp.stdout or "").strip() or "{}")
            return bool(out.get("allow")) and cp.returncode==0,pol
        except Exception:
            return False,pol
    if "*" in allow or action in allow: return True,pol
    return (pol.get("default","deny")=="allow"),pol

def _wrap(action, args, fn):
    allowed,pol=_policy_allow(action)
    if allowed:
        try: res=fn()
        except Exception as e: res={"ok":False,"errors":[f"GATEWAY_ERROR:{type(e).__name__}:{e}"]}
    else:
        res={"ok":False,"errors":[f"GATEWAY_POLICY_DENY:{action}"],"policy":pol}
    rec=_append_receipt(action,args,res); res=dict(res); res["gateway_receipt"]={"seq":rec["seq"],"entry_hash":rec["entry_hash"],"hmac_sha256":rec["hmac_sha256"]}; return res

def prompt_issue(task_dir, round_id, article, reviewer_id, prompt_file):
    return _wrap("prompt_issue",locals(),lambda:lc.issue_prompt(Path(task_dir),round_id,Path(article),reviewer_id,Path(prompt_file)))
def reviewer_event(task_dir, round_id, audit, session_id):
    return _wrap("reviewer_event",locals(),lambda:lc.record_reviewer(Path(task_dir),round_id,Path(audit),session_id))
def reread(task_dir, round_id, receipt):
    return _wrap("reread",locals(),lambda:lc.record_reread(Path(task_dir),round_id,Path(receipt)))
def status(task_dir, sessions_dir=None):
    return _wrap("status",locals(),lambda:lc.verify(Path(task_dir),Path(sessions_dir) if sessions_dir else None))
def _lease_gate(action, resource, token):
    req=(_policy().get("require_lease_actions") or [])
    if action not in req: return None
    if not token: return {"ok":False,"errors":[f"LEASE_REQUIRED:{action}"]}
    r=verify_lease(token,action,resource)
    return None if r.get("ok") else {"ok":False,"errors":[f"LEASE_DENIED:{action}"]+list(r.get("errors") or [])}
def seal(task_dir, final_md=None, lease_token=None):
    gate=_lease_gate("seal",str(Path(task_dir).resolve()),lease_token)
    if gate: return _wrap("seal",{"task_dir":task_dir,"final_md":final_md,"lease_token":lease_token},lambda:gate)
    return _wrap("seal",locals(),lambda:lc.seal(Path(task_dir),Path(final_md) if final_md else None))
def present_verify(task_dir, path, lease_token=None):
    gate=_lease_gate("present_verify",str(Path(task_dir).resolve()),lease_token)
    if gate: return _wrap("present_verify",{"task_dir":task_dir,"path":path,"lease_token":lease_token},lambda:gate)
    return _wrap("present_verify",locals(),lambda:lc.verify_path(Path(task_dir),Path(path)))
def admit(task_dir, sessions_dir=None):
    return _wrap("admit",locals(),lambda:adm.admission(Path(task_dir),Path(sessions_dir) if sessions_dir else None))
def capabilities(adapter="generic", hooks=None, can_block_present=None):
    hooks=hooks or []; block=bool(can_block_present)
    level="host-enforced" if (block and "present" in hooks and "session_event" in hooks) else ("gateway-enforced" if adapter in ("gateway","mcp") else "advisory")
    res={"ok":True,"adapter":adapter,"hooks":hooks,"can_block_present":block,"enforcement_level":level,"e2e_evidence":"none"}
    return _wrap("capabilities",locals(),lambda:res)

def task_open(task_dir, question, title="", mode="academic-tech", as_of=None):
    def run():
        D=Path(task_dir); sp=D/'research-state.json'
        if sp.exists(): return {"ok":False,"errors":["TASK_ALREADY_EXISTS"]}
        (D/'receipts').mkdir(parents=True,exist_ok=True); (D/'manuscript/drafts/v0001').mkdir(parents=True,exist_ok=True)
        tid=uuid.uuid4().hex
        state={"version":1,"schema":"research-state-v1","gateway_task_id":tid,"task":{"question":question,"title":title or question[:60],"mode":mode,"as_of":as_of,"phase":"researching"},"questions":[],"sources":[],"claims":[],"actions":[],"open_gaps":[],"delivery":{"status":"draft"}}
        sp.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
        art=D/'manuscript/drafts/v0001/article.md'; art.write_text(f"# {title or 'Untitled DRL Task'}\n\n<!-- managed manuscript; write via gateway/ managed manuscript only -->\n\n## 参考文献\n\n[1] Source [S001]\n",encoding='utf-8')
        (D/'manuscript/plan.json').write_text(json.dumps({"revision":1,"assemblies":[]},ensure_ascii=False,indent=2),encoding='utf-8')
        return {"ok":True,"task_id":tid,"task_dir":str(D.resolve()),"article":str(art.resolve()),"gateway_task_opened":True}
    return _wrap("task_open",{"task_dir":str(task_dir),"question":question,"title":title,"mode":mode,"as_of":as_of},run)

def final_guard(text, task_dir=None):
    errors=[]; links=[]; D=Path(task_dir) if task_dir else None
    for m in re.finditer(r"\[[^\]]+\]\(<?([^)>]+)>?\)",str(text)):
        raw=m.group(1).strip(); links.append(raw)
        if not re.search(r"\.(md|markdown)$",raw,re.I): continue
        p=Path(raw).expanduser()
        if not p.is_absolute() and D is not None: p=(D/p)
        if not p.is_file(): errors.append(f"DELIVERY_LINK_TARGET_MISSING:{raw}"); continue
        sealed=False
        if D is not None and (D/'deliverables/lifecycle-manifest.json').is_file():
            try:
                mf=json.loads((D/'deliverables/lifecycle-manifest.json').read_text(encoding='utf-8')); ap=Path(str(mf.get('artifact_path') or ''))
                if ap.is_file() and p.resolve()==ap.resolve() and hashlib.sha256(p.read_bytes()).hexdigest()==str(mf.get('artifact_sha256') or '').lower(): sealed=True
            except Exception: pass
        if not sealed: errors.append(f"UNSEALED_DELIVERY_LINK:{raw}")
    return {"ok":not errors,"errors":errors,"links":links,"enforcement_level":"advisory" if errors else "host-enforced","delivery_status":"unattested_draft" if errors else "sealed"}

def _manifest_for(task_dir):
    D=Path(task_dir); mp=D/'deliverables/lifecycle-manifest.json'
    if not mp.is_file(): return None
    try:
        m=json.loads(mp.read_text(encoding='utf-8')); ap=Path(str(m.get('artifact_path') or ''))
        if ap.is_file() and hashlib.sha256(ap.read_bytes()).hexdigest()==str(m.get('artifact_sha256') or '').lower(): return m
    except Exception: pass
    return None

def _is_sealed_link(task_dir, raw):
    D=Path(task_dir); p=Path(raw).expanduser()
    if not p.is_absolute(): p=D/p
    m=_manifest_for(D)
    if not m or not p.is_file(): return False
    return p.resolve()==Path(str(m.get('artifact_path') or '')).resolve() and hashlib.sha256(p.read_bytes()).hexdigest()==str(m.get('artifact_sha256') or '').lower()

def submit_final(task_dir, text):
    def run():
        errors=[]; D=Path(task_dir)
        fg=final_guard(text,D); errors += list(fg.get('errors') or [])
        m=_manifest_for(D)
        if not m: errors.append('LIFECYCLE_SEAL_MISSING')
        accepted=not errors
        return {"ok":accepted,"accepted":accepted,"errors":errors,"text_sha256":hashlib.sha256(str(text).encode()).hexdigest(),"manifest_sha256":hashlib.sha256((D/'deliverables/lifecycle-manifest.json').read_bytes()).hexdigest() if m else None,"enforcement_level":"gateway-enforced" if accepted else "advisory","delivery_status":"sealed" if accepted else "unattested_draft"}
    return _wrap("submit_final",{"task_dir":str(task_dir),"text_sha256":hashlib.sha256(str(text).encode()).hexdigest()},run)

def sanitize_final(task_dir, text):
    def run():
        D=Path(task_dir); removed=[]; 
        def repl(m):
            label=m.group(1); raw=m.group(2).strip()
            if re.search(r"\.(md|markdown)$",raw,re.I) and not _is_sealed_link(D,raw):
                removed.append(raw); return f"{label}（未封签链接已移除）"
            return m.group(0)
        sanitized=re.sub(r"\[([^\]]+)\]\(<?([^)>]+)>?\)",repl,str(text))
        return {"ok":True,"sanitized_text":sanitized,"removed_links":removed,"defense_in_depth":True,"enforcement_level":"advisory","delivery_status":"unattested_draft" if removed else "sealed"}
    return _wrap("sanitize_final",{"task_dir":str(task_dir),"text_sha256":hashlib.sha256(str(text).encode()).hexdigest()},run)

def output_guard_plan(adapter="generic", hooks=None, can_block_present=False, can_block_final=False, can_force_final_tool=False, can_proxy_output=False, can_ui_sanitize=False, can_post_scan=False):
    hooks=hooks or []; available=[]; missing=[]
    hookset={str(h).lower() for h in hooks}
    p0=bool(can_block_final or (hookset & {"stop","subagent_stop","output_guardrail","output_guardrails","pre_send","presend","final_response"}))
    if p0: available.append("P0_host_presend_hook")
    else: missing.append("P0_host_presend_hook")
    if can_force_final_tool: available.append("P1_gateway_submit_final")
    else: missing.append("P1_gateway_submit_final")
    if can_proxy_output: available.append("P2_external_output_proxy")
    else: missing.append("P2_external_output_proxy")
    if can_ui_sanitize: available.append("P3_ui_renderer_or_endpoint_dlp")
    else: missing.append("P3_ui_renderer_or_endpoint_dlp")
    if can_post_scan: available.append("P4_post_emission_scanner")
    else: missing.append("P4_post_emission_scanner")
    selected=None; final_level="advisory"; accepted_capable=False
    if p0: selected="P0_host_presend_hook"; final_level="host-enforced"; accepted_capable=True
    elif can_force_final_tool: selected="P1_gateway_submit_final"; final_level="gateway-enforced"; accepted_capable=True
    elif can_proxy_output: selected="P2_external_output_proxy"; final_level="gateway-enforced"; accepted_capable=True
    elif can_ui_sanitize: selected="P3_ui_renderer_or_endpoint_dlp"; final_level="advisory"; accepted_capable=False
    elif can_post_scan: selected="P4_post_emission_scanner"; final_level="advisory"; accepted_capable=False
    else: selected="none"; final_level="advisory"; accepted_capable=False
    method_level="host-enforced" if (can_block_present and hookset & {"present","session_event"}) else "advisory"
    res={"ok":True,"adapter":adapter,"hooks":hooks,"available_layers":available,"missing_layers":missing,"selected_layer":selected,"final_channel_enforcement":final_level,"method_channel_enforcement":method_level,"accepted_capable":accepted_capable,"delivery_status":"sealed" if accepted_capable else "unattested_draft","fallback_order":["P0_host_presend_hook","P1_gateway_submit_final","P2_external_output_proxy","P3_ui_renderer_or_endpoint_dlp","P4_post_emission_scanner"]}
    return _wrap("output_guard_plan",{"adapter":adapter,"hooks":hooks,"can_block_present":can_block_present,"can_block_final":can_block_final,"can_force_final_tool":can_force_final_tool,"can_proxy_output":can_proxy_output,"can_ui_sanitize":can_ui_sanitize,"can_post_scan":can_post_scan},lambda:res)

def verify_receipts():
    rp=_receipts_path(); errors=[]; prev="0"*64
    if not rp.is_file(): return {"ok":False,"errors":["RECEIPTS_MISSING"]}
    recs=[json.loads(l) for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in recs:
        body={k:r[k] for k in ["seq","time","action","args_hash","decision","result_hash","prev_hash","policy"]}
        if r.get("prev_hash")!=prev: errors.append(f"RECEIPT_PREV_MISMATCH:{r.get('seq')}")
        if _sha(body)!=r.get("entry_hash"): errors.append(f"RECEIPT_HASH_MISMATCH:{r.get('seq')}")
        exp=hmac.new(_key(),str(r.get("entry_hash")).encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(exp,str(r.get("hmac_sha256") or "")): errors.append(f"RECEIPT_HMAC_MISMATCH:{r.get('seq')}")
        prev=r.get("entry_hash",prev)
    return {"ok":not errors,"errors":errors,"count":len(recs),"head":prev}

def dispatch(method: str, params: dict):
    if method in ("gateway.status","status"): return status(**params)
    if method in ("gateway.prompt_issue","prompt_issue"): return prompt_issue(**params)
    if method in ("gateway.reviewer_event","reviewer_event"): return reviewer_event(**params)
    if method in ("gateway.reread","reread"): return reread(**params)
    if method in ("gateway.seal","seal"): return seal(**params)
    if method in ("gateway.present_verify","present_verify"): return present_verify(**params)
    if method in ("gateway.admit","admit"): return admit(**params)
    if method in ("gateway.capabilities","capabilities"): return capabilities(**params)
    if method in ("gateway.verify_receipts","verify_receipts"): return verify_receipts()
    if method in ("gateway.task_open","task_open"): return task_open(**params)
    if method in ("gateway.final_guard","final_guard"): return final_guard(**params)
    if method in ("gateway.submit_final","submit_final"): return submit_final(**params)
    if method in ("gateway.sanitize_final","sanitize_final"): return sanitize_final(**params)
    if method in ("gateway.output_guard_plan","output_guard_plan"): return output_guard_plan(**params)
    if method in ("gateway.issue_lease","issue_lease"): return issue_lease(**params)
    if method in ("gateway.verify_lease","verify_lease"): return verify_lease(**params)
    return {"ok":False,"errors":[f"UNKNOWN_METHOD:{method}"]}

MCP_TOOLS=["status","prompt_issue","reviewer_event","reread","seal","present_verify","admit","capabilities","verify_receipts","issue_lease","verify_lease","task_open","final_guard","submit_final","sanitize_final","output_guard_plan"]

def serve_mcp():
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            req=json.loads(line); rid=req.get("id"); method=req.get("method"); params=req.get("params") or {}
            if method=="initialize": res={"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"drl-trust-gateway","version":"0.1.0"}}
            elif method in ("notifications/initialized","initialized"):
                if rid is None: continue
                res={}
            elif method=="tools/list": res={"tools":[{"name":n,"description":"DRL gateway "+n,"inputSchema":{"type":"object"}} for n in MCP_TOOLS]}
            elif method=="tools/call":
                name=str(params.get("name") or "").removeprefix("gateway."); result=dispatch(name,params.get("arguments") or {}); res={"content":[{"type":"text","text":json.dumps(result,ensure_ascii=False)}],"isError":not bool(result.get("ok",True))}
            else:
                out={"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":f"Method not found: {method}"}}; sys.stdout.write(json.dumps(out,ensure_ascii=False)+"\n"); sys.stdout.flush(); continue
            out={"jsonrpc":"2.0","id":rid,"result":res}
        except Exception as e: out={"jsonrpc":"2.0","id":None,"error":{"code":-32603,"message":str(e)}}
        sys.stdout.write(json.dumps(out,ensure_ascii=False)+"\n"); sys.stdout.flush()
    return 0

def serve_jsonrpc():
    for line in sys.stdin:
        if not line.strip(): continue
        try:
            req=json.loads(line); rid=req.get("id"); res=dispatch(str(req.get("method") or ""),req.get("params") or {}); out={"jsonrpc":"2.0","id":rid,"result":res}
        except Exception as e: out={"jsonrpc":"2.0","id":None,"error":{"code":-32603,"message":str(e)}}
        sys.stdout.write(json.dumps(out,ensure_ascii=False)+"\n"); sys.stdout.flush()
    return 0

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="RFC-0011 External DRL Trust Gateway (CLI + JSON-RPC stdio)")
    sub=ap.add_subparsers(dest="cmd",required=True)
    ap.add_argument("--rpc",action="store_true",help=argparse.SUPPRESS)
    for name in ["status","prompt_issue","reviewer_event","reread","seal","present_verify","admit","task_open","final_guard","submit_final","sanitize_final"]:
        p=sub.add_parser(name)
        p.add_argument("--task-dir",required=True)
        if name=="status" or name=="admit": p.add_argument("--sessions-dir")
        if name=="prompt_issue": p.add_argument("--round",required=True); p.add_argument("--article",required=True); p.add_argument("--reviewer-id",required=True); p.add_argument("--prompt-file",required=True)
        if name=="reviewer_event": p.add_argument("--round",required=True); p.add_argument("--audit",required=True); p.add_argument("--session-id",required=True)
        if name=="reread": p.add_argument("--round",required=True); p.add_argument("--receipt",required=True)
        if name=="seal": p.add_argument("--final-md"); p.add_argument("--lease-token")
        if name=="present_verify": p.add_argument("--path",required=True); p.add_argument("--lease-token")
        if name=="task_open": p.add_argument("--question",required=True); p.add_argument("--title"); p.add_argument("--mode",default="academic-tech"); p.add_argument("--as-of")
        if name in ("final_guard","submit_final","sanitize_final"): p.add_argument("--text",required=True)
    c=sub.add_parser("capabilities"); c.add_argument("--adapter",default="generic"); c.add_argument("--hooks",default=""); c.add_argument("--can-block-present",action="store_true")
    og=sub.add_parser("output_guard_plan"); og.add_argument("--adapter",default="generic"); og.add_argument("--hooks",default=""); og.add_argument("--can-block-present",action="store_true"); og.add_argument("--can-block-final",action="store_true"); og.add_argument("--can-force-final-tool",action="store_true"); og.add_argument("--can-proxy-output",action="store_true"); og.add_argument("--can-ui-sanitize",action="store_true"); og.add_argument("--can-post-scan",action="store_true")
    sub.add_parser("verify_receipts"); sub.add_parser("serve_jsonrpc"); sub.add_parser("mcp")
    ns=ap.parse_args(argv)
    if ns.cmd=="serve_jsonrpc": return serve_jsonrpc()
    if ns.cmd=="mcp": return serve_mcp()
    d=vars(ns); cmd=d.pop("cmd"); d.pop("rpc",None)
    if cmd=="capabilities": res=capabilities(adapter=d.get("adapter","generic"),hooks=[x for x in str(d.get("hooks","")).split(",") if x],can_block_present=d.get("can_block_present",False))
    elif cmd=="verify_receipts": res=verify_receipts()
    elif cmd=="output_guard_plan": res=output_guard_plan(adapter=d.get("adapter","generic"),hooks=[x for x in str(d.get("hooks","")).split(",") if x],can_block_present=d.get("can_block_present",False),can_block_final=d.get("can_block_final",False),can_force_final_tool=d.get("can_force_final_tool",False),can_proxy_output=d.get("can_proxy_output",False),can_ui_sanitize=d.get("can_ui_sanitize",False),can_post_scan=d.get("can_post_scan",False))
    else:
        if cmd in ("prompt_issue","reviewer_event","reread"): d["round_id"]=d.pop("round",None)
        res=dispatch(cmd,d)
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok",True) else 1
if __name__=="__main__": raise SystemExit(main())
