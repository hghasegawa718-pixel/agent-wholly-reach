#!/usr/bin/env python3
"""RFC-0010 Real E2E Admission: accepted only with host-journal, verified lifecycle, and host seal."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import research_lifecycle as lc

def admission(task_dir: Path, sessions_dir: Path | None=None) -> dict:
    task=Path(task_dir); errors=[]
    hj=task/"receipts"/"host-journal.jsonl"
    host_events=[]
    if not hj.is_file():
        errors.append("HOST_JOURNAL_MISSING")
    else:
        for line in hj.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try: host_events.append(json.loads(line))
                except Exception: errors.append("HOST_JOURNAL_PARSE_FAILED")
    types=[e.get("event") for e in host_events]
    for need in ("prompt_published","reviewer_spawned","reviewer_prompt_consumed","reviewer_file_written","present_requested"):
        if need not in types: errors.append(f"HOST_EVENT_MISSING:{need}")
    # ordering: prompt_published before reviewer_spawned per round
    for e in [x for x in host_events if x.get("event")=="reviewer_spawned"]:
        rd=e.get("round")
        if rd is None: continue
        ps=[x for x in host_events if x.get("event")=="prompt_published" and x.get("round")==rd]
        if not any(x.get("seq",0) < e.get("seq",0) or x.get("time","") <= e.get("time","") for x in ps):
            errors.append(f"PROMPT_NOT_BEFORE_SPAWN:{rd}")
    v=lc.verify(task,sessions_dir)
    errors += ["LIFECYCLE:"+x for x in v.get("errors") or []]
    sealed=bool(v.get("sealed"))
    if not sealed: errors.append("SEAL_MISSING")
    enf="host-enforced" if hj.is_file() else "advisory"
    accepted=not errors and enf=="host-enforced" and sealed
    return {"ok":accepted,"accepted":accepted,"enforcement_level":enf,"e2e_evidence":"real-run" if hj.is_file() else "none","delivery_status":"sealed" if accepted else ("unattested_draft" if enf=="advisory" else "draft"),"errors":errors,"lifecycle":v}

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="RFC-0010 Real E2E Admission")
    ap.add_argument("--task-dir",required=True); ap.add_argument("--sessions-dir")
    ns=ap.parse_args(argv); r=admission(Path(ns.task_dir),Path(ns.sessions_dir) if ns.sessions_dir else None)
    print(json.dumps(r,ensure_ascii=False,indent=2)); return 0 if r.get("accepted") else 1
if __name__=="__main__": raise SystemExit(main())
