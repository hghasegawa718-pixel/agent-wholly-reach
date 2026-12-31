#!/usr/bin/env python3
"""RFC-0010 Real E2E Admission: accepted only with host-journal, verified lifecycle, and host seal."""
from __future__ import annotations
import argparse, json
from pathlib import Path
if __package__:
    from . import research_lifecycle as lc
else:
    import research_lifecycle as lc


def admission(task_dir: Path, sessions_dir: Path | None = None) -> dict:
    # One verifier and one journal snapshot; no independent promotion by file presence.
    v = lc.verify(Path(task_dir), sessions_dir)
    errors = list(v['errors'])
    if not v['sealed']:
        errors.append('SEAL_MISSING')
    accepted = v['accepted'] and not errors
    return {'ok': accepted, 'accepted': accepted, 'enforcement_level': v['enforcement_level'],
            'e2e_evidence': v['e2e_evidence'], 'delivery_status': v['delivery_status'],
            'errors': errors, 'lifecycle': v}


def main(argv=None)->int:
    ap=argparse.ArgumentParser(description="RFC-0010 Real E2E Admission")
    ap.add_argument("--task-dir",required=True); ap.add_argument("--sessions-dir")
    ns=ap.parse_args(argv); r=admission(Path(ns.task_dir),Path(ns.sessions_dir) if ns.sessions_dir else None)
    print(json.dumps(r,ensure_ascii=False,indent=2)); return 0 if r.get("accepted") else 1
if __name__=="__main__": raise SystemExit(main())
