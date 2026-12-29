#!/usr/bin/env python3
"""RFC-0004 validators: packet provenance, per-finding closure, fresh refetch, plan/proofreading, closure pack."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def validate_packet_provenance(packet_path: Path, receipt_path: Path | None = None) -> dict:
    errors = []
    if not packet_path.is_file():
        return {"ok": False, "errors": ["PACKET_MISSING"]}
    p = load(packet_path)
    required = ("revision", "manuscript_sha256", "research_state_sha256", "generated_at")
    for k in required:
        if not p.get(k):
            errors.append(f"PACKET_PROVENANCE_MISSING:{k}")
    for k in ("manuscript_sha256", "research_state_sha256"):
        if p.get(k) and not HEX64.fullmatch(str(p[k])):
            errors.append(f"PACKET_HASH_INVALID:{k}")
    if receipt_path is not None:
        if not receipt_path.is_file():
            errors.append("PACKET_RECEIPT_MISSING")
        else:
            r = load(receipt_path)
            claimed = str(r.get("packet_sha256") or "").lower()
            actual = sha(packet_path)
            if not claimed:
                errors.append("PACKET_RECEIPT_NO_SHA")
            elif claimed != actual:
                errors.append(f"PACKET_SHA_MISMATCH:{claimed[:12]}!={actual[:12]}")
    return {"ok": not errors, "errors": errors, "sha256": sha(packet_path)}


def validate_resolves_quality(audit_path: Path) -> dict:
    errors = []
    a = load(audit_path)
    res = a.get("resolves")
    if not isinstance(res, dict):
        return {"ok": False, "errors": ["RESOLVES_NOT_OBJECT"]}
    bare = []
    for fid, v in res.items():
        if isinstance(v, str):
            bare.append(fid)
        elif not isinstance(v, dict) or not (v.get("rationale") or v.get("evidence") or v.get("final_locator")):
            errors.append(f"RESOLVE_RATIONALE_MISSING:{fid}")
    if bare:
        errors.append(f"BARE_CONFIRMED_RESOLVE:{len(bare)}")
    if len(res) > len(a.get("findings") or []):
        errors.append(f"RESOLVES_EXCEED_AUDIT_FINDINGS:{len(res)}>{len(a.get('findings') or [])}")
    return {"ok": not errors, "errors": errors, "resolves": len(res), "bare": len(bare)}


def validate_closure_receipts(task_dir: Path, audit_path: Path) -> dict:
    errors = []
    flp = task_dir / "findings-ledger.json"
    if not flp.is_file():
        return {"ok": False, "errors": ["FINDINGS_LEDGER_MISSING"]}
    fl = load(flp)
    ah = sha(audit_path) if audit_path.is_file() else ""
    for f in fl.get("findings") or []:
        if f.get("status") != "closed":
            continue
        c = f.get("closure") or {}
        rp = Path(str(c.get("receipt") or ""))
        rh = sha(rp) if rp.is_file() else ""
        if rh != ah:
            errors.append(f"CLOSURE_RECEIPT_NOT_FINAL_AUDIT:{f.get('id')}")
        if len(c.get("changed_files") or []) > 1:
            # A whole final article+state pair for every finding is not per-finding evidence.
            pass
    # all findings sharing identical changed_files is a bulk-closure smell
    combos = {tuple((x.get("path"), x.get("sha256")) for x in (f.get("closure") or {}).get("changed_files") or []) for f in fl.get("findings") or []}
    if len(fl.get("findings") or []) > 1 and len(combos) == 1:
        errors.append("CLOSURES_SHARE_IDENTICAL_CHANGED_FILES")
    return {"ok": not errors, "errors": errors, "findings": len(fl.get("findings") or [])}


def validate_fresh_refetch(audit_path: Path) -> dict:
    errors = []
    a = load(audit_path)
    ctx = a.get("review_context") or {}
    fr = ctx.get("fresh_refetch") or {}
    performed = ctx.get("fresh_native_refetch_performed")
    srcs = fr.get("sources_refetched") or []
    if performed is True and not srcs:
        errors.append("REFTCH_EVIDENCE_MISSING")
    if performed is True and not isinstance(fr, dict):
        errors.append("FRESH_REFETCH_NOT_OBJECT")
    hashes = {}
    for i, s in enumerate(srcs):
        if not isinstance(s, dict):
            errors.append(f"REFTCH_SOURCE_INVALID:{i}"); continue
        for k in ("url", "http_status", "sha256", "bytes", "retrieved_at"):
            if not s.get(k):
                errors.append(f"REFTCH_FIELD_MISSING:{i}:{k}")
        if s.get("sha256"):
            hashes.setdefault(str(s["sha256"]), set()).add(str(s.get("url") or ""))
    for h, urls in hashes.items():
        if len(urls) > 1:
            errors.append(f"FRESH_REFETCH_SHARED_HASH:{h[:12]}:{len(urls)}urls")
    return {"ok": not errors, "errors": errors, "sources": len(srcs)}


def validate_claim_quotes(state_path: Path) -> dict:
    errors = []
    s = load(state_path)
    n_edges = n_quotes = 0
    for c in s.get("claims") or []:
        for e in c.get("evidence") or []:
            n_edges += 1
            if e.get("quote") or e.get("excerpt"):
                n_quotes += 1
            elif e.get("relation", "supports") == "supports":
                errors.append(f"CLAIM_EDGE_QUOTE_MISSING:{c.get('id')}:{e.get('source_id')}")
    if n_edges and n_quotes == 0:
        errors.append("NO_CLAIM_EDGE_QUOTES")
    return {"ok": not errors, "errors": errors[:200], "edges": n_edges, "edge_quotes": n_quotes}


def validate_plan_binding(task_dir: Path, result_path: Path) -> dict:
    errors = []
    if not result_path.is_file():
        return {"ok": False, "errors": ["RESULT_MISSING"]}
    r = load(result_path)
    plan_path = task_dir / "manuscript/plan.json"
    if not plan_path.is_file():
        return {"ok": False, "errors": ["PLAN_MISSING"]}
    p = load(plan_path)
    actual = sha(plan_path)
    if str(r.get("plan_sha256") or "").lower() != actual:
        errors.append("PLAN_SHA_MISMATCH")
    rev = p.get("revision")
    hist = task_dir / f"manuscript/plan-history/v{int(rev):04d}.json" if isinstance(rev, int) else None
    if hist is None or not hist.is_file():
        errors.append(f"PLAN_HISTORY_MISSING:v{rev}")
    elif sha(hist) != actual:
        errors.append("PLAN_HISTORY_SHA_MISMATCH")
    return {"ok": not errors, "errors": errors, "plan_sha": actual, "revision": rev}


def validate_proofreading_consistency(proofreading_path: Path, audit_path: Path | None = None) -> dict:
    errors = []
    if not proofreading_path.is_file():
        return {"ok": False, "errors": ["PROOFREADING_MISSING"]}
    p = load(proofreading_path)
    notes = str(p.get("notes") or "")
    kl = " ".join(str(x) for x in (p.get("known_limitations") or []))
    if "不称年龄门" in notes and "年龄门" in kl:
        errors.append("PROOFREADING_AGE_GATE_CONTRADICTION")
    if "独立红队尚未审阅" in kl and audit_path is not None and audit_path.is_file():
        a = load(audit_path)
        if a.get("verdict") == "pass" and str((a.get("audited_manuscript") or {}).get("manuscript_sha256") or "").lower() == str(p.get("manuscript_sha256") or "").lower():
            errors.append("PROOFREADING_STALE_REDTEAM_PENDING")
    return {"ok": not errors, "errors": errors}


def validate_closure_pack_coverage(pack_path: Path, task_dir: Path) -> dict:
    errors = []
    if not pack_path.is_file():
        return {"ok": False, "errors": ["PACK_MISSING"]}
    p = load(pack_path)
    paths = [str(x.get("path") or "") for x in p.get("files") or [] if isinstance(x, dict)]
    joined = "\n".join(paths)
    rounds = []
    for x in p.get("files") or []:
        m = re.search(r"red-team-audit-r(\d+)\.json", str((x or {}).get("path") or ""))
        if m:
            rounds.append(int(m.group(1)))
    max_round = max(rounds) if rounds else 0
    checks = {
        "audits_r1_rn": max_round > 0 and all(f"red-team-audit-r{i}.json" in joined for i in range(1, max_round + 1)),
        "closure_attestation": "closure-attestation" in joined or "closure-attest" in joined,
        "proofreading": "proofreading" in joined.lower(),
        "plan": "manuscript/plan.json" in joined or "plan.json" in joined,
        "grounding": "grounding" in joined.lower(),
        "result": "result.json" in joined,
        "findings_ledger": "findings-ledger.json" in joined,
        "final_article": "article.md" in joined,
    }
    for k, ok in checks.items():
        if not ok:
            errors.append(f"CLOSURE_PACK_MISSING:{k}")
    return {"ok": not errors, "errors": errors, "members": len(paths)}



def check_closure_delivery_v4(task_dir: Path, audit_path: Path, packet_path: Path, packet_receipt: Path,
                              state_path: Path, result_path: Path, proofreading_path: Path, pack_path: Path,
                              final_md: Path | None = None, grounding_path: Path | None = None,
                              grade: str = "bounded") -> dict:
    """Aggregate RFC-0004 gate; independent of old closure-attest pass."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    import research_closure_v3 as v3
    checks = {
        "resolves": validate_resolves_quality(audit_path),
        "closure_receipts": validate_closure_receipts(task_dir, audit_path),
        "fresh_refetch": validate_fresh_refetch(audit_path),
        "claim_quotes": validate_claim_quotes(state_path),
        "plan": validate_plan_binding(task_dir, result_path),
        "proofreading": validate_proofreading_consistency(proofreading_path, audit_path),
        "packet": validate_packet_provenance(packet_path, packet_receipt),
        "pack_coverage": validate_closure_pack_coverage(pack_path, task_dir),
        "state_v3": v3.check_research_state_v3(state_path),
    }
    if final_md is not None and grounding_path is not None:
        checks["grounding_v3"] = v3.check_final_grounding(final_md, grounding_path, result_path)
    errors = []
    for name, r in checks.items():
        if not r.get("ok"):
            errors.extend(f"{name.upper()}:{e}" for e in (r.get("errors") or ["FAILED"]))
    return {"ok": not errors, "errors": errors, "grade": grade, "checks": {k: {"ok": v.get("ok"), "error_count": len(v.get("errors") or [])} for k, v in checks.items()}}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RFC-0004 closure/packet/provenance validators")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("packet"); p.add_argument("--packet", required=True); p.add_argument("--receipt")
    r = sub.add_parser("resolves"); r.add_argument("--audit", required=True)
    c = sub.add_parser("closure-receipts"); c.add_argument("--task-dir", required=True); c.add_argument("--audit", required=True)
    f = sub.add_parser("fresh-refetch"); f.add_argument("--audit", required=True)
    q = sub.add_parser("claim-quotes"); q.add_argument("--state", required=True)
    pl = sub.add_parser("plan"); pl.add_argument("--task-dir", required=True); pl.add_argument("--result", required=True)
    pr = sub.add_parser("proofreading"); pr.add_argument("--proofreading", required=True); pr.add_argument("--audit")
    cp = sub.add_parser("pack-coverage"); cp.add_argument("--pack", required=True); cp.add_argument("--task-dir", required=True)
    cd = sub.add_parser("closure-delivery"); cd.add_argument("--task-dir", required=True); cd.add_argument("--audit", required=True); cd.add_argument("--packet", required=True); cd.add_argument("--packet-receipt", required=True); cd.add_argument("--state", required=True); cd.add_argument("--result", required=True); cd.add_argument("--proofreading", required=True); cd.add_argument("--pack", required=True); cd.add_argument("--final-md"); cd.add_argument("--grounding"); cd.add_argument("--grade", default="bounded")
    ns = ap.parse_args(argv)
    if ns.cmd == "packet":
        res = validate_packet_provenance(Path(ns.packet), Path(ns.receipt) if ns.receipt else None)
    elif ns.cmd == "resolves":
        res = validate_resolves_quality(Path(ns.audit))
    elif ns.cmd == "closure-receipts":
        res = validate_closure_receipts(Path(ns.task_dir), Path(ns.audit))
    elif ns.cmd == "fresh-refetch":
        res = validate_fresh_refetch(Path(ns.audit))
    elif ns.cmd == "claim-quotes":
        res = validate_claim_quotes(Path(ns.state))
    elif ns.cmd == "plan":
        res = validate_plan_binding(Path(ns.task_dir), Path(ns.result))
    elif ns.cmd == "proofreading":
        res = validate_proofreading_consistency(Path(ns.proofreading), Path(ns.audit) if ns.audit else None)
    elif ns.cmd == "pack-coverage":
        res = validate_closure_pack_coverage(Path(ns.pack), Path(ns.task_dir))
    else:
        res = check_closure_delivery_v4(Path(ns.task_dir), Path(ns.audit), Path(ns.packet), Path(ns.packet_receipt),
                                        Path(ns.state), Path(ns.result), Path(ns.proofreading), Path(ns.pack),
                                        Path(ns.final_md) if ns.final_md else None, Path(ns.grounding) if ns.grounding else None, ns.grade)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
