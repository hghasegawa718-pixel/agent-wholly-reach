#!/usr/bin/env python3
"""RFC-0011 External DRL Trust Gateway: portable JSON-RPC/CLI core with external hash-chained receipts."""
from __future__ import annotations
import argparse, base64, hashlib, hmac, json, os, sys, time, shlex, subprocess, re, uuid
from pathlib import Path
from contextlib import contextmanager
if __package__:
    from . import research_lifecycle as lc, research_e2e_admission as adm, research_harness as harness
else:
    import research_lifecycle as lc
    import research_e2e_admission as adm
    import research_harness as harness

def _home() -> Path:
    root=harness.gateway_home()
    root.mkdir(parents=True,exist_ok=True); return root

def _key() -> bytes:
    p=_home()/"receipt.key"
    if not p.is_file():
        if (_home() / 'receipts.jsonl').is_file():
            raise ValueError('RECEIPT_KEY_MISSING')
        try:
            with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
                f.write(os.urandom(32))
        except FileExistsError:
            pass
    key = p.read_bytes()
    if len(key) < 32:
        raise ValueError('RECEIPT_KEY_INVALID')
    return key


@contextmanager
def _receipt_lock():
    # The two role servers and short-lived CLI clients share a single sequence.
    with (_home() / 'receipts.lock').open('a+b') as lock:
        lock.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),default=os.fspath).encode()).hexdigest()

def _receipts_path() -> Path: return _home()/"receipts.jsonl"

def _append_receipt(action: str, args: dict, result: dict) -> dict:
    with _receipt_lock():
        return _append_locked(action, args, result)


def _append_locked(action, args, result):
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
    try:
        rec = _append_receipt(action, args, res)
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return {'ok': False, 'accepted': False, 'enforcement_level': 'advisory',
                'delivery_status': 'unattested_draft', 'errors': ['GATEWAY_RECEIPT_WRITE_FAILED']}
    return {**res, 'gateway_receipt': {k: rec[k] for k in ('seq', 'entry_hash', 'hmac_sha256')}}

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
    args = {'task_dir': str(task_dir), 'path': str(path)}
    def run():
        check = lc.verify_path(Path(task_dir), Path(path))
        if not check.get('ok'):
            return {**check, 'accepted': False, 'enforcement_level': 'advisory',
                    'delivery_status': 'unattested_draft', 'e2e_evidence': 'none'}
        return _verified_delivery(task_dir, check)
    return _wrap('present_verify', args, run)
def admit(task_dir, sessions_dir=None):
    return _wrap("admit",locals(),lambda:adm.admission(Path(task_dir),Path(sessions_dir) if sessions_dir else None))
CAPABILITY_FLAGS = ("can_block_present", "can_block_final", "can_observe_subagent_spawn",
                    "can_observe_tool_calls", "can_force_final_tool", "can_proxy_output",
                    "can_ui_sanitize", "can_post_scan")

def _capability_plan(args):
    # A plan describes available controls, never evidence that they ran.
    hooks = args.get("hooks") or []
    if isinstance(hooks, str):
        hooks = hooks.split(",")
    hooks = [str(h).strip() for h in hooks if str(h).strip()]
    names = {h.lower() for h in hooks}
    flags = {k: args.get(k) is True for k in CAPABILITY_FLAGS}
    if args.get("can_observe_subagent_spawn") is None:
        flags["can_observe_subagent_spawn"] = bool(names & {"session_event", "subagent_spawn", "reviewer_spawned"})
    if args.get("can_observe_tool_calls") is None:
        flags["can_observe_tool_calls"] = bool(names & {"session_event", "tool_call", "tool/call"})
    # Names describe possible observation points, never a pre-send veto.
    method = "advisory"
    if flags["can_block_present"] and flags["can_observe_subagent_spawn"] and flags["can_observe_tool_calls"]:
        method = "host-enforced"
    final = ("host-enforced" if flags["can_block_final"] else
             "gateway-enforced" if flags["can_force_final_tool"] or flags["can_proxy_output"] else "advisory")
    return {"ok": True, "adapter": args["adapter"], "hooks": hooks, **flags,
            "method_channel_enforcement": method, "final_channel_enforcement": final, "e2e_evidence": "none",
            "scope": "capability-plan", "enforcement_level": "advisory", "accepted": False,
            "delivery_status": "unattested_draft"}

def capabilities(adapter="generic", hooks=None, can_block_present=None, can_block_final=False,
                 can_observe_subagent_spawn=None, can_observe_tool_calls=None, can_force_final_tool=False,
                 can_proxy_output=False, can_ui_sanitize=False, can_post_scan=False):
    args = locals().copy()
    res = _capability_plan(args)
    return _wrap("capabilities", args, lambda: res)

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
        sealed = D is not None and _is_sealed_link(D, raw)
        if not sealed: errors.append(f"UNSEALED_DELIVERY_LINK:{raw}")
    return {"ok":not errors,"errors":errors,"links":links,"enforcement_level":"advisory","delivery_status":"unattested_draft","e2e_evidence":"none","accepted":False}

def _manifest_for(task_dir):
    D=Path(task_dir); mp=D/'deliverables/lifecycle-manifest.json'
    if not mp.is_file(): return None
    try:
        m=json.loads(mp.read_text(encoding='utf-8')); ap=Path(str(m.get('artifact_path') or ''))
        if (m.get('sealed_by') == 'research_lifecycle.seal' and ap.is_file()
                and ap.resolve().parent == D.resolve() / 'deliverables'
                and hashlib.sha256(ap.read_bytes()).hexdigest() == str(m.get('artifact_sha256') or '').lower()):
            return m
    except Exception: pass
    return None

def _is_sealed_link(task_dir, raw):
    D=Path(task_dir); p=Path(raw).expanduser()
    if not p.is_absolute(): p=D/p
    m=_manifest_for(D)
    if not m or not p.is_file(): return False
    return p.resolve()==Path(str(m.get('artifact_path') or '')).resolve() and hashlib.sha256(p.read_bytes()).hexdigest()==str(m.get('artifact_sha256') or '').lower()

def _verified_delivery(task_dir, result):
    """Bind a transport's artifact check to the same manifest verified at admission."""
    v = adm.admission(Path(task_dir))
    accepted = v['accepted'] and v['lifecycle']['manifest_sha256'] == result['manifest_sha256']
    return {**result, 'ok': accepted, 'accepted': accepted, 'e2e_accepted': accepted,
            'acceptance_scope': 'artifact', 'enforcement_level': v['enforcement_level'] if accepted else 'advisory',
            'final_channel_enforcement': 'advisory', 'delivery_status': 'sealed' if accepted else 'unattested_draft',
            'e2e_evidence': v['e2e_evidence'] if accepted else 'none',
            'errors': [] if accepted else v['errors'] or ['SEAL_BINDING_MISMATCH']}


def _check_final_links(task_dir, text):
    task = Path(task_dir)
    errors = list(final_guard(text, task)['errors'])
    manifest = _manifest_for(task)
    if not manifest:
        errors.append('LIFECYCLE_SEAL_MISSING')
    return {'ok': not errors, 'accepted': not errors, 'errors': errors,
            'text_sha256': hashlib.sha256(str(text).encode()).hexdigest(),
            'manifest_sha256': lc.sha(task/'deliverables/lifecycle-manifest.json') if manifest else None,
            'enforcement_level': 'advisory', 'delivery_status': 'unattested_draft' if errors else 'sealed',
            'acceptance_scope': 'manifest-link-check', 'e2e_accepted': False, 'e2e_evidence': 'none'}


def submit_final(task_dir, text):
    """RFC-0013 Python compatibility: local link integrity only, not delivery."""
    args = {'task_dir': str(task_dir), 'text_sha256': hashlib.sha256(str(text).encode()).hexdigest()}
    return _wrap('submit_final', args, lambda: _check_final_links(task_dir, text))


def sanitize_final(task_dir, text):
    def run():
        D=Path(task_dir); removed=[]; 
        def repl(m):
            label=m.group(1); raw=m.group(2).strip()
            if re.search(r"\.(md|markdown)$",raw,re.I) and not _is_sealed_link(D,raw):
                removed.append(raw); return f"{label}（未封签链接已移除）"
            return m.group(0)
        sanitized=re.sub(r"\[([^\]]+)\]\(<?([^)>]+)>?\)",repl,str(text))
        return {"ok":True,"sanitized_text":sanitized,"removed_links":removed,"defense_in_depth":True,"enforcement_level":"advisory","delivery_status":"unattested_draft","accepted":False}
    return _wrap("sanitize_final",{"task_dir":str(task_dir),"text_sha256":hashlib.sha256(str(text).encode()).hexdigest()},run)

def output_guard_plan(adapter="generic", hooks=None, can_block_present=False, can_block_final=False,
                      can_force_final_tool=False, can_proxy_output=False, can_ui_sanitize=False,
                      can_post_scan=False, can_observe_subagent_spawn=None, can_observe_tool_calls=None):
    args = locals().copy()
    res = _capability_plan(args)
    layers = [("P0_host_presend_hook", "can_block_final"),
              ("P1_gateway_submit_final", "can_force_final_tool"),
              ("P2_external_output_proxy", "can_proxy_output"),
              ("P3_ui_renderer_or_endpoint_dlp", "can_ui_sanitize"),
              ("P4_post_emission_scanner", "can_post_scan")]
    available = [name for name, flag in layers if res[flag]]
    accepted_capable = res["final_channel_enforcement"] != "advisory"
    res.update(available_layers=available, missing_layers=[name for name, flag in layers if not res[flag]],
               selected_layer=available[0] if available else "none", accepted_capable=accepted_capable,
               fallback_order=[name for name, _ in layers])
    return _wrap("output_guard_plan", args, lambda: res)

def verify_receipts(*, required=(), reference=None):
    """Read-only chain check. Optionally bind an ordered set of allowed results or one reviewer receipt."""
    root = harness.gateway_home()
    path = root / 'receipts.jsonl'
    if not path.is_file():
        return {'ok': False, 'errors': ['RECEIPTS_MISSING']}
    if not (root / 'receipt.key').is_file():
        return {'ok': False, 'errors': ['RECEIPT_KEY_MISSING']}
    prev, count, matched = '0' * 64, 0, 0
    found = reference is None
    errors = []
    fields = ('seq','time','action','args_hash','decision','result_hash','prev_hash','policy')
    try:
        with _receipt_lock():
            key = (root / 'receipt.key').read_bytes()
            if len(key) < 32:
                return {'ok': False, 'errors': ['RECEIPT_KEY_INVALID']}
            lines = path.read_bytes().splitlines()
        for line in lines:
            if not line.strip():
                continue
            r = json.loads(line)
            count += 1
            body = {k: r[k] for k in fields}
            if type(r['seq']) is not int or r['seq'] != count:
                errors.append(f'RECEIPT_SEQUENCE_INVALID:{count}')
            if r['prev_hash'] != prev:
                errors.append(f'RECEIPT_PREV_MISMATCH:{count}')
            if _sha(body) != r['entry_hash']:
                errors.append(f'RECEIPT_HASH_MISMATCH:{count}')
            expected = hmac.new(key, r['entry_hash'].encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, r['hmac_sha256']):
                errors.append(f'RECEIPT_HMAC_MISMATCH:{count}')
            prev = r['entry_hash']
            if r['decision'] == 'allow' and r['policy'] == 'drl-gateway-v1':
                if matched < len(required) and (r['action'], r['result_hash']) == required[matched]:
                    matched += 1
                if reference and r['action'] == 'reviewer_event' and all(
                        reference.get(k) == r[k] for k in ('seq','entry_hash','hmac_sha256')):
                    found = True
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError):
        return {'ok': False, 'errors': ['RECEIPTS_INVALID']}
    if not count:
        errors.append('RECEIPTS_EMPTY')
    if matched != len(required) or not found:
        errors.append('RECEIPT_BINDING_MISSING')
    return {'ok': not errors, 'errors': errors, 'count': count, 'head': prev}


def _submit_transport(task_dir, text):
    # Sign the actual transport decision, including a failed proof, not an intermediate link check.
    def run():
        result = _check_final_links(task_dir, text)
        return _verified_delivery(task_dir, result) if result['ok'] else result
    args = {'task_dir': str(task_dir), 'text_sha256': hashlib.sha256(str(text).encode()).hexdigest()}
    return _wrap('submit_final', args, run)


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
    if method in ("gateway.submit_final","submit_final"): return _submit_transport(**params)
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
            if rid is None: continue
            if method == 'ping': res={}
            elif method=="initialize": res={"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"drl-trust-gateway","version":"0.1.0"}}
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
            req=json.loads(line); rid=req.get('id')
            if rid is None: continue
            res=dispatch(str(req.get('method') or ''),req.get('params') or {})
            out={'jsonrpc':'2.0','id':rid,'result':res}
        except Exception as e: out={"jsonrpc":"2.0","id":None,"error":{"code":-32603,"message":str(e)}}
        sys.stdout.write(json.dumps(out,ensure_ascii=False)+"\n"); sys.stdout.flush()
    return 0

def main(argv=None)->int:
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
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
    for name in ("capabilities", "output_guard_plan"):
        p = sub.add_parser(name)
        p.add_argument("--adapter", default="generic")
        p.add_argument("--hooks", default="")
        for flag in CAPABILITY_FLAGS:
            p.add_argument("--" + flag.replace("_", "-"), action="store_true", default=None)
    sub.add_parser("verify_receipts"); sub.add_parser("serve_jsonrpc"); sub.add_parser("mcp")
    ns=ap.parse_args(argv)
    if ns.cmd=="serve_jsonrpc": return serve_jsonrpc()
    if ns.cmd=="mcp": return serve_mcp()
    d=vars(ns); cmd=d.pop("cmd"); d.pop("rpc",None)
    if cmd=="verify_receipts": res=verify_receipts()
    else:
        if cmd in ("prompt_issue","reviewer_event","reread"): d["round_id"]=d.pop("round",None)
        res=dispatch(cmd,d)
    print(json.dumps(res,ensure_ascii=False,indent=2)); return 0 if res.get("ok",True) else 1
if __name__=="__main__": raise SystemExit(main())
