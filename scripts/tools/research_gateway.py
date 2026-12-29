#!/usr/bin/env python3
"""RFC-0011 External DRL Trust Gateway: portable JSON-RPC/CLI core with external hash-chained receipts."""
from __future__ import annotations
import argparse, hashlib, hmac, json, os, sys, time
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

def _wrap(action, args, fn):
    try: res=fn()
    except Exception as e: res={"ok":False,"errors":[f"GATEWAY_ERROR:{type(e).__name__}:{e}"]}
    rec=_append_receipt(action,args,res); res=dict(res); res["gateway_receipt"]={"seq":rec["seq"],"entry_hash":rec["entry_hash"],"hmac_sha256":rec["hmac_sha256"]}; return res

def prompt_issue(task_dir, round_id, article, reviewer_id, prompt_file):
    return _wrap("prompt_issue",locals(),lambda:lc.issue_prompt(Path(task_dir),round_id,Path(article),reviewer_id,Path(prompt_file)))
def reviewer_event(task_dir, round_id, audit, session_id):
    return _wrap("reviewer_event",locals(),lambda:lc.record_reviewer(Path(task_dir),round_id,Path(audit),session_id))
def reread(task_dir, round_id, receipt):
    return _wrap("reread",locals(),lambda:lc.record_reread(Path(task_dir),round_id,Path(receipt)))
def status(task_dir, sessions_dir=None):
    return _wrap("status",locals(),lambda:lc.verify(Path(task_dir),Path(sessions_dir) if sessions_dir else None))
def seal(task_dir, final_md=None):
    return _wrap("seal",locals(),lambda:lc.seal(Path(task_dir),Path(final_md) if final_md else None))
def present_verify(task_dir, path):
    return _wrap("present_verify",locals(),lambda:lc.verify_path(Path(task_dir),Path(path)))
def admit(task_dir, sessions_dir=None):
    return _wrap("admit",locals(),lambda:adm.admission(Path(task_dir),Path(sessions_dir) if sessions_dir else None))
def capabilities(adapter="generic", hooks=None, can_block_present=None):
    hooks=hooks or []; block=bool(can_block_present)
    level="host-enforced" if (block and "present" in hooks and "session_event" in hooks) else ("gateway-enforced" if adapter in ("gateway","mcp") else "advisory")
    res={"ok":True,"adapter":adapter,"hooks":hooks,"can_block_present":block,"enforcement_level":level,"e2e_evidence":"none"}
    return _wrap("capabilities",locals(),lambda:res)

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
    return {"ok":False,"errors":[f"UNKNOWN_METHOD:{method}"]}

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
    for name in ["status","prompt_issue","reviewer_event","reread","seal","present_verify","admit"]:
        p=sub.add_parser(name)
        p.add_argument("--task-dir",required=True)
        if name=="status" or name=="admit": p.add_argument("--sessions-dir")
        if name=="prompt_issue": p.add_argument("--round",required=True); p.add_argument("--article",required=True); p.add_argument("--reviewer-id",required=True); p.add_argument("--prompt-file",required=True)
        if name=="reviewer_event": p.add_argument("--round",required=True); p.add_argument("--audit",required=True); p.add_argument("--session-id",required=True)
        if name=="reread": p.add_argument("--round",required=True); p.add_argument("--receipt",required=True)
        if name=="seal": p.add_argument("--final-md")
        if name=="present_verify": p.add_argument("--path",required=True)
    c=sub.add_parser("capabilities"); c.add_argument("--adapter",default="generic"); c.add_argument("--hooks",default=""); c.add_argument("--can-block-present",action="store_true")
    sub.add_parser("verify_receipts"); sub.add_parser("serve_jsonrpc")
    ns=ap.parse_args(argv)
    if ns.cmd=="serve_jsonrpc": return serve_jsonrpc()
    d=vars(ns); cmd=d.pop("cmd"); d.pop("rpc",None)
    if cmd=="capabilities": res=capabilities(adapter=d.get("adapter","generic"),hooks=[x for x in str(d.get("hooks","")).split(",") if x],can_block_present=d.get("can_block_present",False))
    elif cmd=="verify_receipts": res=verify_receipts()
    else: res=dispatch(cmd,d)
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok",True) else 1
if __name__=="__main__": raise SystemExit(main())
