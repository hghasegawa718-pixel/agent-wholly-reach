#!/usr/bin/env python3
"""RFC-0010: project generic DSH host journal (drl-host-journal-v1) into semantic lifecycle host events."""
from __future__ import annotations
import argparse, json, re, time
from pathlib import Path

def load_generic(path: Path):
    out=[]
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            try: out.append(json.loads(line))
            except Exception: pass
    return out

def _args(ev):
    c=ev.get("event") or {}
    d=c.get("data") or {}
    a=d.get("arguments") if isinstance(d,dict) else None
    if isinstance(a,str):
        try: a=json.loads(a)
        except Exception: a={}
    return d.get("name") or d.get("tool_name"), a or {}

def project(generic_path: Path, task_dir: Path | None=None, out_path: Path | None=None):
    recs=load_generic(generic_path); events=[]; seq=0
    if task_dir is not None:
        needle=Path(task_dir).name.lower(); keep=set()
        for r in recs:
            if needle in json.dumps(r,ensure_ascii=False).lower(): keep.add(r.get("session_id"))
        recs=[r for r in recs if r.get("session_id") in keep]
    def emit(kind, sid, **kw):
        nonlocal seq
        seq+=1; e={"event":kind,"reviewer_session_id":sid,"time":kw.pop("time",None) or time.strftime("%Y-%m-%dT%H:%M:%S%z"),"seq":seq,"source":"host-journal-projection"}; e.update(kw); events.append(e)
    # first pass descriptors/new sessions labels
    labels={}
    for r in recs:
        sid=r.get("session_id"); et=r.get("event_type"); c=r.get("event") or {}; d=c.get("data") or {}
        if et=="subagent/descriptor":
            label=d.get("label"); labels[sid]=label
            if label: emit("reviewer_spawned",sid,label=label,round=(re.search(r"R(\d+)",label).group(0) if re.search(r"R(\d+)",label) else None))
    for r in recs:
        sid=r.get("session_id"); et=r.get("event_type"); c=r.get("event") or {}; d=c.get("data") or {}; ts=r.get("host_time")
        if et=="tool/call":
            name,args=_args(r); fp=args.get("file_path") or args.get("path") or ""
            if name in ("write","edit") and re.search(r"redteam-prompt-r(\d+)\.json$",str(fp)):
                rd=re.search(r"redteam-prompt-r(\d+)\.json$",str(fp)); emit("prompt_published",sid,round="R"+rd.group(1),path=str(fp),time=ts)
            if name in ("write","edit") and re.search(r"red-team-audit-r(\d+)\.json$",str(fp)):
                rd=re.search(r"red-team-audit-r(\d+)\.json$",str(fp)); emit("reviewer_file_written",sid,round="R"+rd.group(1),path=str(fp),delivery_sha256=None,time=ts)
            if name in ("read",) and re.search(r"redteam-prompt-r(\d+)",str(fp)):
                rd=re.search(r"redteam-prompt-r(\d+)",str(fp)); emit("reviewer_prompt_consumed",sid,round="R"+rd.group(1),path=str(fp),time=ts)
            if name=="present":
                files=args.get("files") or []; emit("present_requested",sid,files=files,time=ts)
        elif et=="turn/end":
            if sid in labels: emit("reviewer_turn_ended",sid,label=labels.get(sid),time=ts)
    if task_dir is not None:
        dest=Path(out_path) if out_path else Path(task_dir)/"receipts"/"host-journal.jsonl"
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("a",encoding="utf-8") as f:
            for e in events: f.write(json.dumps(e,ensure_ascii=False,sort_keys=True)+"\n")
    return {"ok":bool(events),"events":events,"count":len(events)}

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="Project generic DSH host journal into semantic host events")
    ap.add_argument("--generic",required=True); ap.add_argument("--task-dir"); ap.add_argument("--out")
    ns=ap.parse_args(argv); r=project(Path(ns.generic),Path(ns.task_dir) if ns.task_dir else None,Path(ns.out) if ns.out else None)
    print(json.dumps(r,ensure_ascii=False,indent=2)); return 0 if r.get("ok") else 1
if __name__=="__main__": raise SystemExit(main())
