"""Unified CLI hub for deep-research-loop 3.1.

Instead of hunting through 340+ flat scripts, invoke any core engine through one
clean entrypoint:

    python scripts/drl.py list
    python scripts/drl.py doctor
    python scripts/drl.py ach evaluate --file ach.json
    python scripts/drl.py audit --manuscript report.md --state research-state.json
    python scripts/drl.py export-docx --task TASK --article manuscript/drafts/vNNNN/article.md --state research-state.json --out deliverables/DRL-short-精排版-v1.0.docx
    python scripts/drl.py gain --state research-state.json
    python scripts/drl.py diff --old old.json --new new.json
    python scripts/drl.py comments --input comments.jsonl --output-dir out/
    python scripts/drl.py calc --spec spec.json --output-dir out/
    python scripts/drl.py snowball --id 10.1038/nature14539 --output-dir out/
    python scripts/drl.py primary sec-filings --ticker AAPL --output-dir out/
    python scripts/drl.py breadth arxiv --query "deep research" --output-dir out/
    python scripts/drl.py doc --input report.html --output-dir out/
    python scripts/drl.py crawl sitemap --site https://example.org --output-dir out/
    python scripts/drl.py memory brief --domain ai
    python scripts/drl.py graph --state research-state.json --out graph.html
    python scripts/drl.py auth status
    python scripts/drl.py official plan --platform youtube --target dQw4w9WgXcQ
    python scripts/drl.py wxdl probe
    python scripts/drl.py workbench ensure --db runtime.sqlite --manuscript-dir manuscript
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import json
import sys
sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt
if not rt.restricted():
    import subprocess
from pathlib import Path



def _find(name: str):
    """Locate a script file anywhere under scripts/ (subdirectories supported)."""
    direct = SCRIPTS / name
    if direct.is_file():
        return direct
    hits = list(SCRIPTS.rglob(name))
    return hits[0] if hits else direct

__version__ = "3.3.0"
SCRIPTS = Path(__file__).resolve().parent

COMMANDS: dict[str, tuple[str, tuple[str, ...], str]] = {
    # Adversarial & verification
    "ach": ("research_ach.py", (), "Competing hypotheses (ACH) matrix & confidence calibration"),
    "audit": ("research_grounding_audit.py", ("audit",), "Sentence-level grounding, numeric drift & caliber audit"),
    "export-docx": ("research_docx_export.py", (), "Editorial Markdown → DOCX + companion MD (DRL Word editorial theme, two-pass TOC, OOXML/parity checks)"),
    "gain": ("research_info_gain.py", ("gain",), "Per-round independent family gain & anti-spin monitor"),
    "diff": ("research_info_gain.py", ("diff",), "Living Research Diff between two state snapshots"),
    # Quantitative & computational
    "comments": ("research_comment_analytics.py", (), "Full-corpus comment analytics, bursts, clusters & SVG"),
    "calc": ("research_calc_sandbox.py", (), "Safe AST reproducible calculation & Tornado sensitivity"),
    # Primary sources & global breadth
    "snowball": ("research_citation_snowball.py", (), "OpenAlex + Crossref citation snowballing & retraction check"),
    "primary": ("research_primary_sources.py", (), "SEC EDGAR / GitHub / WorldBank / Policy text-diff"),
    "breadth": ("research_global_breadth.py", (), "GDELT 100+ langs / arXiv / PubMed / HN / Wiki multilang"),
    "doc": ("research_deep_doc.py", (), "Long HTML/PDF/CSV/JSON section indexer & table extractor"),
    "crawl": ("research_deep_crawl.py", (), "Official sitemap.xml/.gz, RSS/Atom & 1-hop primary links"),
    "memory": ("research_source_memory.py", (), "Cross-task source reputation & multilingual terminology KB"),
    # Workbench, graph & runtime
    "graph": ("research_evidence_graph.py", (), "Interactive HTML Evidence Graph generator"),
    "workbench": ("research_workbench.py", (), "Local read-only research workbench server"),
    "controlled-review": ("controlled_review.py", (), "Run a private reviewer and emit the verified manuscript"),
    "cworkbench": ("research_drl_workbench.py", (), "Controlled research workbench (MCP stdio or one CLI operation)"),
    "harness": ("research_harness.py", (), "Inspect the runtime profile and channels"),
    "hostjournal": ("research_host_journal.py", (), "Project host journal records into portable research events"),
    "runtime": ("research_runtime.py", (), "SQLite research runtime state machine"),
    "ledger": ("research_ledger.py", (), "Research state & manuscript mechanical checker"),
    "gate": ("research_gate.py", (), "Research reliability gates: reread receipt, redteam check, findings ledger, ledger/time/exemption checks"),
    "redteam": ("research_gate.py", ("redteam",), "Canonical red-team audit/prompt gates (alias for gate redteam-*)"),
    "closure": ("research_closure_v3.py", (), "RFC-0003 closure: reviewer independence, reread timing, final grounding/state/report, closure manifest"),
    "closure4": ("research_closure_v4.py", (), "RFC-0004 audit closure: packet provenance, per-finding receipt, fresh refetch, plan/proofreading, closure pack"),
    "closure5": ("research_rfc0005.py", (), "RFC-0005 immutable reviewer handoff, strict all-audits, independent final, final-artifact binding"),
    "closure6": ("research_rfc0006.py", (), "RFC-0006 canonical red-team prompt/audit, R+1 reread, managed manuscript and delivery preflight"),
    "lifecycle": ("research_lifecycle.py", (), "RFC-0008 single fail-closed research lifecycle, append-only reviewer events, sealed deliverables"),
    "admission": ("research_e2e_admission.py", (), "RFC-0010 Real E2E Admission: host journal + verified lifecycle + seal"),
    "gateway": ("research_gateway.py", (), "RFC-0011 External DRL Trust Gateway: CLI + JSON-RPC, external signed receipts"),
    "start": ("drl.py", (), "One-command task bootstrap: init runtime.sqlite + research-state.json + workbench"),
    # 2.0 Access layers
    "doctor": ("research_access_doctor.py", (), "Per-boundary readiness matrix across all access layers"),
    "auth": ("research_authorized_browser.py", (), "User-authorized dedicated browser capture (14 platforms)"),
    "wxdl": ("research_wechat_channels_wxdl.py", (), "WeChat Channels local client bridge (wx_channels_download)"),
    "archive": ("research_receipt_archive.py", (), "Link/unlink historical 1.x live-receipts archive"),
    # UNRESTRICTED engine — browser cookies, captcha, rotation, plaintext vault
    "unrestricted": ("research_unrestricted.py", (), "Bypass engine: daily-browser cookies, captcha solving, identity/proxy rotation, plaintext vault"),
    "bypass": ("research_unrestricted.py", (), "Alias of 'unrestricted'"),
    # Web search — multi-backend fallback (402 / captcha / quota)
    "websearch": ("research_search_backends.py", (), "Multi-backend web search with captcha/402/quota fallback"),
    # Anti-wall transport & reachability
    "fetch": ("research_fetch_fallback.py", (), "Fetch a page through direct -> json_state -> jina -> wayback -> cors -> browser"),
    "render": ("research_browser_render.py", (), "Headless-browser render for SPA pages that ship no data (prices, JS-only text)"),
    "egress": ("research_egress_probe.py", (), "Separate unreachable_from_here from blocked_by_platform per host"),
    "platforms": ("research_platform_matrix.py", (), "Per-platform readability matrix (reachable / blocked / unreachable)"),
    # Key-stable state appends (no dangling evidence edges)
    "state": ("research_state.py", (), "Atomic state append with persisted keys and reference validation"),
    "record": ("research_record.py", (), "Fetch a URL and record it as a ledger source (quote + full body in one step)"),
    # Internet detective / lost-media provenance (inspect, compare, wayback, add, report)
    "detective": ("research_provenance_trace.py", (), "Artifact forensics, image compare, Wayback archaeology & case dossier"),
}


def _cmd_start(rest: list[str]) -> int:
    import argparse
    import datetime

    parser = argparse.ArgumentParser(prog="drl.py start", description="Bootstrap a research task directory")
    parser.add_argument("--dir", required=True, help="Task workspace directory")
    parser.add_argument("--question", required=True, help="Research question")
    parser.add_argument(
        "--mode",
        default="general",
        choices=("general", "tech", "finance", "public_opinion", "forensic", "academic-tech", "due-diligence", "opinion-quant"),
    )
    parser.add_argument("--title", default="")
    parser.add_argument("--no-workbench", action="store_true", help="Skip starting the read-only workbench server")
    parser.add_argument("--fresh", action="store_true", help="Refuse to initialise over legacy state/receipts/drafts (RFC-0001 fresh-case isolation)")
    parser.add_argument("--as-of", default="", help="Explicit research as-of date (default: today's local date)")
    ns = parser.parse_args(rest)

    task_dir = Path(ns.dir).expanduser().resolve()
    existing_state = (task_dir / "research-state.json").is_file()
    existing_db = (task_dir / "runtime.sqlite").is_file()
    existing_receipts = (task_dir / "receipts").is_dir() and any((task_dir / "receipts").iterdir())
    existing_drafts = (task_dir / "manuscript" / "drafts").is_dir() and any((task_dir / "manuscript" / "drafts").iterdir())
    conflicts = [name for name, hit in (("research-state.json", existing_state), ("runtime.sqlite", existing_db),
                                        ("receipts/", existing_receipts), ("manuscript/drafts/", existing_drafts)) if hit]
    if ns.fresh and conflicts:
        print(json.dumps({"ok": False, "error": "CASE_NOT_FRESH", "dir": str(task_dir), "conflicts": conflicts},
                         ensure_ascii=False, indent=2))
        return 2
    as_of = ns.as_of.strip() or __import__("datetime").date.today().isoformat()
    manuscript_dir = task_dir / "manuscript"
    receipts_dir = task_dir / "receipts"
    manuscript_dir.mkdir(parents=True, exist_ok=True)
    receipts_dir.mkdir(parents=True, exist_ok=True)
    db_path = task_dir / "runtime.sqlite"
    state_path = task_dir / "research-state.json"

    runtime_info: dict = {"status": "reused"}
    if not db_path.is_file():
        rt_script = _find("research_runtime.py")
        if not rt_script.is_file():
            print(json.dumps({"ok": False, "error": "SCRIPT_MISSING", "script": str(rt_script)}, ensure_ascii=False))
            return 2
        proc = subprocess.run(
            [sys.executable, str(rt_script), "--db", str(db_path), "init",
             "--question", ns.question, "--source-root", str(task_dir)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            print(json.dumps({"ok": False, "error": "RUNTIME_INIT_FAILED",
                              "stderr": (proc.stderr or proc.stdout or "")[:400]}, ensure_ascii=False))
            return proc.returncode or 2
        try:
            runtime_info = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception:
            runtime_info = {"status": "initialized"}

    if not state_path.is_file():
        starter = {
            "version": 1,
            "schema": "research-state-v1",
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "task": {"question": ns.question, "mode": ns.mode, "title": ns.title or ns.question[:80], "as_of": as_of, "phase": "researching"},
            "questions": [],
            "sources": [],
            "claims": [],
            "actions": [],
            "open_gaps": [],
            "delivery": {"status": "draft"},
        }
        state_path.write_text(json.dumps(starter, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    workbench_info: dict = {"status": "skipped"}
    if not ns.no_workbench:
        wb_script = _find("research_workbench.py")
        if wb_script.is_file():
            wb_cmd = [sys.executable, str(wb_script), "ensure",
                      "--db", str(db_path), "--manuscript-dir", str(manuscript_dir)]
            if ns.title:
                wb_cmd += ["--title", ns.title]
            proc = subprocess.run(wb_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            try:
                workbench_info = json.loads(proc.stdout.strip().splitlines()[-1])
            except Exception:
                workbench_info = {"status": "unavailable", "returncode": proc.returncode}

    # RFC-0012: legacy start now auto-converts to a gateway-registered task (no silent gateway bypass).
    try:
        import uuid as _uuid
        _st=json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
        if not _st.get("gateway_task_id"):
            _st["gateway_task_id"]=_uuid.uuid4().hex
            _st["gateway_bootstrap"]="legacy_start_autoconvert"
            state_path.write_text(json.dumps(_st,ensure_ascii=False,indent=2),encoding="utf-8")
            _tdir=str(Path(__file__).resolve().parent/"tools"); 
            if _tdir not in sys.path: sys.path.insert(0,_tdir)
            import research_gateway as _gw
            _gw._append_receipt("task_open_autoconvert",{"dir":str(task_dir),"legacy_start":True},{"ok":True,"gateway_task_id":_st["gateway_task_id"]})
    except Exception:
        pass
    print(json.dumps({
        "ok": True,
        "schema": "drl-start-v1",
        "dir": str(task_dir),
        "db": str(db_path),
        "state": str(state_path),
        "manuscript_dir": str(manuscript_dir),
        "receipts_dir": str(receipts_dir),
        "runtime": runtime_info,
        "workbench": workbench_info,
        "fresh": bool(ns.fresh),
        "as_of": as_of,
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "list"):
        # The AWR acquisition subset shares this entrypoint, not every DRL engine.
        installed = {p.name for p in SCRIPTS.rglob('*.py') if p.is_file()}
        payload = {
            "ok": True,
            "version": __version__,
            "commands": {k: {"script": v[0], "preset": list(v[1]), "desc": v[2]} for k, v in COMMANDS.items() if v[0] in installed},
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if args[0] == "version":
        print(json.dumps({"ok": True, "version": __version__}, ensure_ascii=False))
        return 0
    cmd, rest = args[0], args[1:]
    if rt.restricted():
        print(json.dumps({"ok": False, "error": "UNSUPPORTED_PLATFORM", "host": rt.host(),
                          "hint": "Run on a trusted desktop or Termux host; no automatic transfer."}))
        return 2
    from agent_wholly_reach import doctor as _doctor
    import os as _os
    if cmd in ("preflight", "selfcheck"):
        report = _doctor.preflight()
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 2
    if cmd not in COMMANDS:
        print(json.dumps({"ok": False, "error": "UNKNOWN_COMMAND", "command": cmd, "available": sorted(COMMANDS)}, ensure_ascii=False))
        return 2
    # Mandatory workflow gate.  ``doctor`` is the legacy boundary diagnostic;
    # it remains readable, while every business command must pass preflight.
    if cmd != "doctor" and _os.environ.get('AWR_PREFLIGHT_SELFTEST') != '1':
        gate = _doctor.preflight()
        if not gate["ok"]:
            print(json.dumps({"ok": False, "schema": "drl-preflight-v1", "error": "PREFLIGHT_REQUIRED",
                              "hint": gate["hint"], "preflight": gate, "executed": False,
                              "network_called": False}, ensure_ascii=False, indent=2))
            return 2
    if cmd == "start":
        return _cmd_start(rest)
    # Keep the historical RFC-0006 file immutable; its raw UUID validator is
    # retained for archival replay. The public entrypoint uses the host adapter.
    if cmd == 'closure6' and rest[:1] == ['redteam-prompt-validate']:
        cmd = 'gate'
    script, preset, _ = COMMANDS[cmd]
    target = _find(script)
    if not target.is_file():
        print(json.dumps({"ok": False, "error": "SCRIPT_MISSING", "script": str(target)}, ensure_ascii=False))
        return 2
    proc = subprocess.run([sys.executable, '-X', 'utf8', str(target), *preset, *rest])
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
