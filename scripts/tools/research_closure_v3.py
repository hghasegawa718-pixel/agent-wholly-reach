#!/usr/bin/env python3
"""RFC-0003 research truthfulness / closure integrity validators.

Read-only validators for:
- reviewer independence (session tool history vs review_context claims)
- reread timing before first retrieval
- final grounding binding to the final manuscript
- canonical research-state and source provenance
- evidence manifest v2 kinds/encoding/content semantics
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import io
import json
import math
import re
from pathlib import Path

if __package__:
    from . import research_host_journal as journal
else:  # Direct invocation, including scripts/drl.py closure ...
    import research_host_journal as journal

# Case-insensitive aliases. Callers may override individual groups via tool_map
# without changing the process-wide defaults or the decoder for other hosts.
TOOL_MAP = {
    "shell": ("pwsh", "powershell", "bash", "shell", "exec_command", "shell_command", "run_command", "terminal"),
    "retrieval": ("web_search", "web_fetch", "WebSearch", "WebFetch", "web_search_call", "web_run", "search_web", "web.run"),
    "retrieval_commands": ("awr.py find", "awr.py get", "awr.py search", "awr.py route", "awr.py analyze", "awr.py run",
                           "research_awr", "research_awr.py", "searxng", "agent-wholly-reach find", "agent-wholly-reach get",
                           "drl.py websearch", "drl.py fetch"),
    "reread": ("reread", "drl_reread", "gateway_reread"),
    "reread_commands": ("gate reread", "gateway reread", "lifecycle reread"),
    "read": ("read", "read_file", "open_file", "grep", "glob", "search_files", "edit", "apply_patch"),
    "write": ("write", "write_file", "create_file"),
    "prior_words": ("prior round", "prior audit", "earlier audit", "previous audit", "前轮审计", "上一轮"),
}


def _tool_map(overrides):
    if overrides is not None and not isinstance(overrides, dict):
        raise ValueError("tool map must be a JSON object")
    groups = {**TOOL_MAP, **(overrides or {})}
    for group, aliases in groups.items():
        if (group not in TOOL_MAP or not isinstance(aliases, (list, tuple, set)) or not aliases
                or not all(isinstance(x, str) and x.strip() for x in aliases)):
            raise ValueError(f"Invalid tool map group {group!r}: expected a nonempty array of aliases")
    return {key: {alias.strip().casefold() for alias in aliases} for key, aliases in groups.items()}


def _parse_tool_map(value):
    """Accept a JSON object inline, or a path to a UTF-8 JSON object."""
    try:
        text = value if value.lstrip().startswith(('{', '[')) else Path(value).read_text(encoding="utf-8-sig")
        overrides = json.loads(text)
        if not isinstance(overrides, dict):
            raise ValueError("tool map must be a JSON object")
        _tool_map(overrides)
        return overrides
    except (OSError, ValueError) as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
VALID_ACCESS = {"fulltext_via_search", "inaccessible", "metadata_only", "opened", "snippet_only", "snippet_verified"}
EVIDENCE_ERROR_RE = re.compile(
    r"Wikimedia Error|Just a moment|Checking your browser|cf-challenge|Access Denied|"
    r"Enable JavaScript and cookies|turn on JavaScript and cookies|JavaScript と Cookie|"
    r"Please turn on JavaScript|Attention Required|DDoS-Guard|429 Too Many|"
    r"Sign In</title>|站点错误", re.I)


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _iter_jsonl(path: Path):
    if path.suffix in (".zstd", ".zst"):
        try:
            import zstandard as zstd
        except ImportError:
            return
        try:
            with path.open("rb") as fh, zstd.ZstdDecompressor().stream_reader(fh) as reader:
                yield from journal.read_records(io.TextIOWrapper(reader, encoding="utf-8-sig", errors="replace"))
        except zstd.ZstdError:
            return
    else:
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            yield from journal.read_records(stream)


def _tool_calls(session_path: Path, transcript_schema: str = "auto"):
    """Retain source times and names; count each correlated Claude call once."""
    seen = set()
    for item in journal.iter_transcript(_iter_jsonl(session_path), transcript_schema):
        if not item["name"]:
            continue
        if item["call_id"]:
            key = (item["sid"], str(item["call_id"]))
            if key in seen:
                continue
            seen.add(key)
        yield item["name"], item["args"], item["time"]


def _epoch_ms(value):
    """Compare ISO-8601 and Unix s/ms/µs/ns timestamps to a receipt's mtime."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        try:
            dt = _dt.datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=_dt.timezone.utc)
            return dt.timestamp() * 1000
        except (ValueError, OSError, OverflowError):
            return None
    if not math.isfinite(number) or isinstance(value, bool):
        return None
    if abs(number) < 1e11:
        return number * 1000
    if abs(number) >= 1e17:
        return number / 1e6
    return number / 1000 if abs(number) >= 1e14 else number


def _round_num(value) -> int:
    m = re.search(r"(\d+)", str(value or ""))
    return int(m.group(1)) if m else 0


def scan_session_prior_audit_access(session_path: Path, round_id: str, transcript_schema: str = "auto",
                                    *, tool_map: dict | None = None) -> dict:
    """Report references to earlier audits in read and command tools, not output text."""
    cur = _round_num(round_id)
    tools = _tool_map(tool_map)
    readers = (tools["read"] | tools["shell"]) - tools["write"]
    hits = []
    for name, args, ts in _tool_calls(session_path, transcript_schema):
        if name.casefold() not in readers:
            continue
        txt = json.dumps(args, ensure_ascii=False)
        low = txt.casefold()
        prior_words = any(w in low for w in tools["prior_words"])
        refs = [int(x) for x in re.findall(r"red-team-audit-r(\d+)", txt, re.I)]
        older = [x for x in refs if cur and x < cur]
        if prior_words or older:
            hits.append({"name": name, "time": ts, "older_audits": older, "prior_words": prior_words, "snippet": txt[:300]})
    return {"ok": not hits, "prior_audit_access": bool(hits), "hits": hits}


def validate_independence(audit: dict, session_path: Path | None = None, transcript_schema: str = "auto",
                          *, tool_map: dict | None = None) -> dict:
    errors = []
    ctx = audit.get("review_context") if isinstance(audit.get("review_context"), dict) else {}
    review_id = ctx.get("reviewer_id")
    sid = ctx.get("subagent_session_id")
    independent = ctx.get("independent")
    blind = ctx.get("blind")
    prior = ctx.get("prior_audit_access")
    cont = ctx.get("reviewer_continuation_of")
    if not review_id or not sid:
        errors.append("REVIEWER_IDENTITY_MISSING")
    if type(independent) is not bool or type(blind) is not bool or type(prior) is not bool:
        errors.append("INDEPENDENCE_BOOLEANS_REQUIRED")
    if independent is True and (prior is True or cont):
        errors.append("INDEPENDENCE_CLAIM_CONTRADICTS_HISTORY")
    if blind is True and prior is True:
        errors.append("BLIND_CLAIM_CONTRADICTS_PRIOR_ACCESS")
    if cont:
        if independent is not False or blind is not False:
            errors.append("SELF_RECHECK_MISLABELED_AS_INDEPENDENT")
    prompt_sha = str(ctx.get("prompt_sha256") or "")
    if not HEX64.fullmatch(prompt_sha):
        errors.append("PROMPT_SHA256_MISSING")
    scan = None
    if session_path is not None and session_path.is_file() and not errors:
        scan = scan_session_prior_audit_access(session_path, str(audit.get("round") or ""),
                                               transcript_schema, tool_map=tool_map)
        if scan["prior_audit_access"] and (independent is True or blind is True):
            errors.append("INDEPENDENCE_CLAIM_CONTRADICTS_SESSION_HISTORY")
    return {"ok": not errors, "errors": errors, "session_scan": scan}


def _command_text(args):
    """Descriptions, results and arbitrary metadata are not shell commands."""
    for key in ("command", "cmd", "argv", "script", "raw"):
        value = args.get(key)
        if isinstance(value, list):
            value = " ".join(str(x) for x in value)
        if isinstance(value, str) and value.strip():
            return " ".join(value.casefold().split())
    return ""


def _matches_command(command, aliases):
    return bool(command) and any(re.search(r"(?<![\w.-])" + re.escape(alias) + r"(?![\w.-])", command)
                                 for alias in aliases)


def check_reread_timing(session_path: Path, receipt_path: Path | None = None,
                        transcript_schema: str = "auto", *, tool_map: dict | None = None) -> dict:
    """Compare first retrieval request to the first *completed* reread, in log order."""
    tools = _tool_map(tool_map)
    first_retrieval = reread = None
    errors = []
    rows = journal.iter_transcript(_iter_jsonl(session_path), transcript_schema)
    for i, item in enumerate(row for row in rows if row["name"]):
        name = item["name"].casefold()
        command = _command_text(item["args"]) if name in tools["shell"] else ""
        event = (i, item["name"], item["time"])
        if first_retrieval is None and (name in tools["retrieval"] or
                                         _matches_command(command, tools["retrieval_commands"])):
            first_retrieval = event
        if reread is not None or item["phase"] != "complete":
            continue
        if name not in tools["reread"] and not _matches_command(command, tools["reread_commands"]):
            continue
        if (re.search(r"(?:^|\s)(?:--help|-h)(?:\s|$)", command)
                or re.match(r"^(?:echo|printf|write-(?:output|host))\s", command)
                or item["args"].get("help") is True):
            continue
        reread = event
    if reread is None:
        errors.append("REREAD_NOT_FOUND_IN_SESSION")
    if first_retrieval is not None and reread is not None and reread[0] >= first_retrieval[0]:
        errors.append("REREAD_NOT_PRECEDING_FIRST_RETRIEVAL")
    if receipt_path is not None:
        if not receipt_path.is_file():
            errors.append("REREAD_RECEIPT_MISSING")
        elif reread is not None and reread[2] is not None:
            ts = _epoch_ms(reread[2])
            if ts is None:
                errors.append("REREAD_TOOL_CALL_TIME_INVALID")
            elif ts > receipt_path.stat().st_mtime * 1000 + 300000:
                errors.append("REREAD_TOOL_CALL_AFTER_RECEIPT_MTIME")
    return {"ok": not errors, "errors": errors, "first_retrieval": first_retrieval, "reread": reread}


def check_final_grounding(final_md: Path, grounding_path: Path, result_path: Path | None = None) -> dict:
    errors = []
    if not final_md.is_file():
        return {"ok": False, "errors": ["FINAL_MANUSCRIPT_MISSING"]}
    if not grounding_path.is_file():
        return {"ok": False, "errors": ["FINAL_GROUNDING_MISSING"]}
    final_sha = sha_file(final_md)
    g = json.loads(grounding_path.read_text(encoding="utf-8-sig"))
    s = g.get("summary") if isinstance(g.get("summary"), dict) else g
    g_sha = str(g.get("manuscript_sha256") or (g.get("summary") or {}).get("manuscript_sha256") or "").lower()
    if not g_sha:
        errors.append("GROUNDING_NOT_BOUND_TO_FINAL")
    elif g_sha != final_sha:
        errors.append("GROUNDING_VERSION_MISMATCH")
    if result_path is not None and result_path.is_file():
        r = json.loads(result_path.read_text(encoding="utf-8"))
        if str(r.get("sha256") or "").lower() != final_sha:
            errors.append("RESULT_SHA_MISMATCH")
        gs = s.get("manuscript_sha256")
        if gs and str(gs).lower() != final_sha:
            errors.append("GROUNDING_VERSION_MISMATCH")
    if s.get("hard_pass") is not True:
        errors.append("DELIVERY_NOT_GROUNDABLE")
    return {"ok": not errors, "errors": errors, "manuscript_sha256": final_sha,
            "hard_pass": s.get("hard_pass"), "strict_pass": s.get("strict_pass")}


def check_research_state_v3(state_path: Path) -> dict:
    errors = []
    if not state_path.is_file():
        return {"ok": False, "errors": ["STATE_MISSING"]}
    s = json.loads(state_path.read_text(encoding="utf-8-sig"))
    delivery = s.get("delivery") or {}
    if delivery.get("status") in (None, "draft", "researching"):
        errors.append("FINAL_STATE_NOT_SETTLED")
    if (s.get("task") or {}).get("phase") in (None, "researching"):
        errors.append("FINAL_TASK_STILL_RESEARCHING")
    for key in ("questions", "sources", "claims", "actions", "open_gaps"):
        if not isinstance(s.get(key), list):
            errors.append(f"STATE_FIELD_NOT_LIST:{key}")
    if not s.get("claims"):
        errors.append("STATE_CLAIMS_EMPTY")
    for i, src in enumerate(s.get("sources") or []):
        if not isinstance(src, dict):
            errors.append(f"SOURCE_NOT_OBJECT:{i}")
            continue
        sid = src.get("id") or src.get("key") or f"#{i}"
        if src.get("access") not in VALID_ACCESS:
            errors.append(f"INVALID_SOURCE_ACCESS:{sid}")
        if not src.get("content"):
            errors.append(f"MISSING_SOURCE_CONTENT:{sid}")
        sh = src.get("sha256") or src.get("content_sha256")
        if not sh:
            errors.append(f"MISSING_SOURCE_SHA256:{sid}")
        lp = src.get("local_path") or src.get("path")
        if not lp:
            errors.append(f"MISSING_SOURCE_LOCAL_PATH:{sid}")
        else:
            p = Path(lp) if Path(lp).is_absolute() else state_path.parent / lp
            if not p.is_file():
                errors.append(f"SOURCE_LOCAL_PATH_MISSING:{sid}")
            elif sh and str(sh).lower() != sha_file(p):
                errors.append(f"SOURCE_SHA_MISMATCH:{sid}")
    return {"ok": not errors, "errors": errors, "sources": len(s.get("sources") or []),
            "claims": len(s.get("claims") or [])}


def check_evidence_manifest_v3(manifest_path: Path, root: Path | None = None) -> dict:
    errors = []
    if not manifest_path.is_file():
        return {"ok": False, "errors": ["MANIFEST_MISSING"]}
    m = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    files = m.get("files") or []
    root = root or manifest_path.parents[1]
    for i, x in enumerate(files):
        if not isinstance(x, dict):
            errors.append(f"MEMBER_NOT_OBJECT:{i}")
            continue
        rel = str(x.get("path") or "")
        p = root / rel
        if not p.is_file():
            errors.append(f"MEMBER_MISSING:{rel}")
            continue
        if sha_file(p) != str(x.get("sha256") or "").lower() or p.stat().st_size != x.get("bytes"):
            errors.append(f"MEMBER_HASH_OR_SIZE_MISMATCH:{rel}")
        kind = x.get("kind")
        if kind not in {"raw_html", "raw_json", "raw_text", "raw_binary", "derived_text", "command_output", "log",
                        "audit", "proofreading", "manifest", "receipt", "failed_probe_429_not_used",
                        "invalid_or_failed_probe_not_used"}:
            # Old raw manifests use html/json/text; v3 still verifies semantics below.
            pass
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        if kind in ("json", "html") and EVIDENCE_ERROR_RE.search(text[:20000]):
            errors.append(f"ERROR_OR_CHALLENGE_PAGE_MISLABELED:{rel}:{kind}")
        if kind == "json" and raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            errors.append(f"EVIDENCE_ENCODING_UNDECLARED_UTF16:{rel}")
        if kind == "json":
            try:
                obj = json.loads(raw.decode("utf-8-sig"))
            except Exception:
                errors.append(f"INVALID_JSON_MEMBER:{rel}")
                obj = None
            if isinstance(obj, dict):
                routes = obj.get("routes")
                if obj.get("ok") is True and obj.get("empty") is False and obj.get("unique") == 0 and obj.get("returned") == 0:
                    errors.append(f"SEMANTIC_FALSE_SUCCESS:{rel}")
                if isinstance(routes, list) and routes and all(isinstance(r, dict) and r.get("ok") is False for r in routes):
                    errors.append(f"ALL_ROUTES_FAILED:{rel}")
        if kind == "text" and not x.get("derived_from"):
            # Generated logs/derived text must declare provenance in v3.
            errors.append(f"DERIVED_OR_TEXT_PROVENANCE_MISSING:{rel}")
        if kind in ("derived_text", "command_output", "log") and not x.get("derived_from"):
            errors.append(f"DERIVED_TEXT_PROVENANCE_MISSING:{rel}")
    return {"ok": not errors, "errors": errors, "members": len(files)}



def _member(path: Path, root: Path, kind: str) -> dict:
    p = path if path.is_absolute() else root / path
    return {"path": str(p.resolve().relative_to(root.resolve())).replace("\\", "/"),
            "bytes": p.stat().st_size, "sha256": sha_file(p), "kind": kind,
            "encoding": "utf-8", "content_status": "ok", "derived_from": None}


def build_closure_manifest_v3(task_dir: Path, final_md: Path, grounding: Path, out_path: Path, proofreading: Path | None = None) -> dict:
    """Build a full RFC-0003 closure manifest (not raw-only) and verify every required artifact exists."""
    errors = []
    entries = []
    required = {"final_manuscript": final_md, "result": task_dir / "manuscript/result.json",
                "research_state": task_dir / "research-state.json",
                "findings_ledger": task_dir / "findings-ledger.json",
                "closure_attestation": task_dir / "closure-attestation.json",
                "grounding": grounding}
    if proofreading is None:
        cands = sorted((task_dir / "manuscript/proofreading").glob("v*.json")) if (task_dir / "manuscript/proofreading").is_dir() else []
        cands += sorted((task_dir / "raw").glob("proofreading-v*.json")) if (task_dir / "raw").is_dir() else []
        proofreading = cands[-1] if cands else None
    if proofreading is not None:
        required["proofreading"] = proofreading
    for kind, p in required.items():
        if not p.is_file():
            errors.append(f"CLOSURE_REQUIRED_ARTIFACT_MISSING:{kind}:{p}")
        else:
            entries.append(_member(p, task_dir, kind if kind in ("final_manuscript", "result", "research_state", "findings_ledger", "closure_attestation", "grounding", "proofreading") else "manifest"))
    for ap in sorted(task_dir.glob("red-team-audit-r*.json")):
        entries.append(_member(ap, task_dir, "audit"))
    if not any(x.get("kind") == "audit" for x in entries):
        errors.append("CLOSURE_AUDITS_MISSING")
    if errors:
        raise ValueError("CLOSURE_MANIFEST_BUILD_FAILED:" + ";".join(errors))
    m = {"schema": "drl-closure-manifest-v3", "manifest_type": "closure", "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
         "task_dir": str(task_dir.resolve()), "files": entries, "file_count": len(entries)}
    out_path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return m


def check_closure_manifest_v3(manifest_path: Path, task_dir: Path) -> dict:
    errors = []
    if not manifest_path.is_file():
        return {"ok": False, "errors": ["CLOSURE_MANIFEST_MISSING"]}
    m = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if m.get("schema") != "drl-closure-manifest-v3" or m.get("manifest_type") != "closure":
        errors.append("CLOSURE_MANIFEST_SCHEMA_NOT_V3")
    files = m.get("files") or []
    kinds = {x.get("kind") for x in files if isinstance(x, dict)}
    for req in ("final_manuscript", "result", "research_state", "findings_ledger", "closure_attestation", "grounding", "audit"):
        if req not in kinds:
            errors.append(f"CLOSURE_MANIFEST_INCOMPLETE:{req}")
    # generated_at must not predate latest audit mtime
    try:
        gen = _dt.datetime.fromisoformat(str(m.get("generated_at")).replace("Z", "+00:00")).timestamp()
        latest = max((p.stat().st_mtime for p in task_dir.glob("red-team-audit-r*.json")), default=0)
        if gen + 1 < latest:
            errors.append("CLOSURE_MANIFEST_PREDATES_FINAL_AUDIT")
    except Exception:
        errors.append("CLOSURE_MANIFEST_GENERATED_AT_INVALID")
    for x in files:
        if not isinstance(x, dict) or not x.get("path"):
            errors.append("CLOSURE_MEMBER_INVALID"); continue
        p = task_dir / x["path"]
        if not p.is_file():
            errors.append(f"CLOSURE_MEMBER_MISSING:{x['path']}")
        elif sha_file(p) != str(x.get("sha256") or "").lower() or p.stat().st_size != x.get("bytes"):
            errors.append(f"CLOSURE_MEMBER_CHANGED:{x['path']}")
    return {"ok": not errors, "errors": errors, "members": len(files), "kinds": sorted(k for k in kinds if k)}


def check_final_report_text(report: str, final_status: dict) -> dict:
    errors = []
    required = ["delivery_grade", "red_team_independence", "grounding_hard_pass", "grounding_strict_pass", "quality_status"]
    for k in required:
        if k not in report:
            errors.append(f"FINAL_REPORT_FIELD_MISSING:{k}")
    st = final_status
    if st.get("red_team_independence") in ("nonblind", "self_recheck") and "独立红队" in report:
        errors.append("FINAL_REPORT_OVERCLAIMS_INDEPENDENT_REDTEAM")
    if st.get("grounding_strict_pass") is False and ("full grounding" in report.lower() or "全量 grounded" in report):
        errors.append("FINAL_REPORT_OVERCLAIMS_FULL_GROUNDING")
    if st.get("quality_status") == "not_semantically_validated" and "研究已完成" in report and "not_semantically_validated" not in report:
        errors.append("FINAL_REPORT_HIDES_UNVALIDATED_QUALITY")
    if st.get("delivery_grade") in ("partial", "bounded") and "研究已完成" in report and "bounded" not in report.lower() and "partial" not in report.lower():
        errors.append("FINAL_REPORT_HIDES_BOUNDED_GRADE")
    return {"ok": not errors, "errors": errors}


def check_closure_delivery_v3(task_dir: Path, audit_path: Path, attestation_path: Path,
                              grounding_path: Path, result_path: Path, final_md: Path,
                              *, session_path: Path | None = None, manifest_path: Path | None = None,
                              report_path: Path | None = None, grade: str = "bounded",
                              transcript_schema: str = "auto", tool_map: dict | None = None) -> dict:
    """Joint RFC-0003 closure delivery gate."""
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parent))
    import research_gate as rg
    errors = []
    audit = json.loads(audit_path.read_text(encoding="utf-8-sig")) if audit_path.is_file() else {}
    red = rg.validate_audit(audit, audit_path=audit_path, task_dir=task_dir, ignore_settled_findings_ledger=True)
    ind = validate_independence(audit, session_path, transcript_schema, tool_map=tool_map)
    try:
        att = rg.check_closure_attestation(task_dir, attestation_path)
    except Exception as exc:
        att = {"ok": False, "errors": [f"ATTESTATION_ERROR:{exc}"]}
    gr = check_final_grounding(final_md, grounding_path, result_path)
    st = check_research_state_v3(task_dir / "research-state.json")
    sub = {"redteam": red, "independence": ind, "attestation": att, "grounding": gr, "state": st}
    for name, r in sub.items():
        if not r.get("ok"):
            errors.extend(f"{name.upper()}:{e}" for e in (r.get("errors") or ["FAILED"]))
    if red.get("verdict") != "pass":
        errors.append("REDTEAM_VERDICT_NOT_PASS")
    if audit.get("schema") != "redteam-audit-v2":
        errors.append("DELIVERY_REQUIRES_CANONICAL_V2_AUDIT")
    if grade == "full" and gr.get("strict_pass") is not True:
        errors.append("FULL_DELIVERY_REQUIRES_STRICT_PASS")
    if grade == "bounded" and gr.get("hard_pass") is not True:
        errors.append("BOUNDED_DELIVERY_REQUIRES_HARD_PASS")
    manifest = None
    if manifest_path is not None:
        manifest = check_closure_manifest_v3(manifest_path, task_dir)
        if not manifest.get("ok"):
            errors.extend(f"MANIFEST:{e}" for e in manifest.get("errors") or [])
    report = None
    if report_path is not None:
        status = {"delivery_grade": grade, "red_team_independence": ("independent" if ind.get("ok") and not (ind.get("session_scan") or {}).get("prior_audit_access") else "self_recheck"),
                  "grounding_hard_pass": gr.get("hard_pass"), "grounding_strict_pass": gr.get("strict_pass"),
                  "quality_status": (json.loads(result_path.read_text(encoding="utf-8")).get("quality_status") if result_path.is_file() else None)}
        report = check_final_report_text(report_path.read_text(encoding="utf-8"), status)
        if not report.get("ok"):
            errors.extend(f"REPORT:{e}" for e in report.get("errors") or [])
    return {"ok": not errors, "errors": errors, "grade": grade, "red_team_verdict": red.get("verdict"),
            "grounding_hard_pass": gr.get("hard_pass"), "grounding_strict_pass": gr.get("strict_pass"),
            "state_ok": st.get("ok"), "manifest_ok": manifest.get("ok") if manifest else None,
            "report_ok": report.get("ok") if report else None}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RFC-0003 closure/independence/evidence validators")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("independence"); a.add_argument("--audit", required=True); a.add_argument("--session")
    r = sub.add_parser("reread-timing"); r.add_argument("--session", required=True); r.add_argument("--receipt")
    g = sub.add_parser("grounding"); g.add_argument("--final-md", required=True); g.add_argument("--grounding", required=True); g.add_argument("--result")
    s = sub.add_parser("state"); s.add_argument("--state", required=True)
    e = sub.add_parser("evidence"); e.add_argument("--manifest", required=True); e.add_argument("--root")
    bm = sub.add_parser("manifest-build"); bm.add_argument("--task-dir", required=True); bm.add_argument("--final-md", required=True); bm.add_argument("--grounding", required=True); bm.add_argument("--out", required=True); bm.add_argument("--proofreading")
    cm = sub.add_parser("manifest-check"); cm.add_argument("--manifest", required=True); cm.add_argument("--task-dir", required=True)
    fr = sub.add_parser("report-check"); fr.add_argument("--report-file", required=True); fr.add_argument("--final-status", required=True)
    cd = sub.add_parser("closure-delivery"); cd.add_argument("--task-dir", required=True); cd.add_argument("--audit", required=True); cd.add_argument("--attestation", required=True); cd.add_argument("--grounding", required=True); cd.add_argument("--result", required=True); cd.add_argument("--final-md", required=True); cd.add_argument("--session"); cd.add_argument("--manifest"); cd.add_argument("--report"); cd.add_argument("--grade", default="bounded")
    for parser in (a, r, cd):
        parser.add_argument("--transcript-schema", type=journal.schema_name, choices=journal.SCHEMAS, default="auto")
        parser.add_argument("--tool-map", type=_parse_tool_map, metavar="JSON_OR_PATH",
                            help="Override alias groups with JSON arrays: " + ", ".join(TOOL_MAP))
    ns = ap.parse_args(argv)
    if ns.cmd == "independence":
        audit = json.loads(Path(ns.audit).read_text(encoding="utf-8-sig"))
        res = validate_independence(audit, Path(ns.session) if ns.session else None,
                                    ns.transcript_schema, tool_map=ns.tool_map)
    elif ns.cmd == "reread-timing":
        res = check_reread_timing(Path(ns.session), Path(ns.receipt) if ns.receipt else None,
                                  ns.transcript_schema, tool_map=ns.tool_map)
    elif ns.cmd == "grounding":
        res = check_final_grounding(Path(ns.final_md), Path(ns.grounding), Path(ns.result) if ns.result else None)
    elif ns.cmd == "state":
        res = check_research_state_v3(Path(ns.state))
    elif ns.cmd == "manifest-build":
        try:
            m = build_closure_manifest_v3(Path(ns.task_dir), Path(ns.final_md), Path(ns.grounding), Path(ns.out), Path(ns.proofreading) if ns.proofreading else None)
            res = {"ok": True, "errors": [], "file_count": m["file_count"], "path": ns.out}
        except Exception as exc:
            res = {"ok": False, "errors": [str(exc)]}
    elif ns.cmd == "manifest-check":
        res = check_closure_manifest_v3(Path(ns.manifest), Path(ns.task_dir))
    elif ns.cmd == "report-check":
        res = check_final_report_text(Path(ns.report_file).read_text(encoding="utf-8"), json.loads(Path(ns.final_status).read_text(encoding="utf-8")))
    elif ns.cmd == "closure-delivery":
        res = check_closure_delivery_v3(Path(ns.task_dir), Path(ns.audit), Path(ns.attestation), Path(ns.grounding), Path(ns.result), Path(ns.final_md),
                                        session_path=Path(ns.session) if ns.session else None, manifest_path=Path(ns.manifest) if ns.manifest else None,
                                        report_path=Path(ns.report) if ns.report else None, grade=ns.grade,
                                        transcript_schema=ns.transcript_schema, tool_map=ns.tool_map)
    else:
        res = check_evidence_manifest_v3(Path(ns.manifest), Path(ns.root) if ns.root else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
