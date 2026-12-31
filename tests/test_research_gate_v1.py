"""Offline tests for RFC-0001 research reliability gates."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

import research_gate as rg

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _audit(task: Path, *, verdict="pass", findings=None, open_gaps=None, fresh=False, limited=True):
    for name, body in {
        "article.md": "# article\n\nbody\n",
        "research-state.json": json.dumps({"task": {"as_of": "2026-12-28"}, "sources": []}),
        "evidence-pack.json": json.dumps({"schema": "evidence-pack-v1", "items": []}),
    }.items():
        (task / name).write_text(body, encoding="utf-8")
    hs = {name: _sha(task / name) for name in ("article.md", "research-state.json", "evidence-pack.json")}
    composite = hashlib.sha256(
        f"{hs['article.md']}|{hs['research-state.json']}|{hs['evidence-pack.json']}".encode()).hexdigest()
    a = {
        "schema": "redteam-audit-v1",
        "round": "r1",
        "auditor": "rt-test",
        "audited_manuscript": {
            "path": "article.md", "revision": 1,
            "manuscript_sha256": hs["article.md"].upper(),
            "ledger_sha256": hs["research-state.json"],
            "evidence_pack_sha256": hs["evidence-pack.json"],
            "composite_sha256": composite,
        },
        "verdict": verdict,
        "overall_assessment": "bounded conclusion is supported",
        "argument_map": {"claim": ["source"]},
        "findings": findings or [],
        "open_logical_gaps": open_gaps or [],
        "accepted_evidence_gaps": ["platform preview is bounded"],
        "missing_crucial_tests": [],
        "review_context": {"fresh_native_refetch_performed": fresh, "live_recheck_limited": limited,
                           "skill_sha256": "a" * 64},
    }
    path = task / "red-team-audit-r1.json"
    path.write_text(json.dumps(a, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, a


def test_reread_receipt_reads_full_skill_and_detects_stale(tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text(
        "# skill\n\n## 每轮执行流程与分支处置\n\n### 第 0 步\nrule one\n\n"
        "### 重点情况：豆瓣 IP 风控\n\ncheck exit ip\n\n## next\n\nother\n",
        encoding="utf-8",
    )
    receipt = rg.make_reread_receipt(skill, None, "R7")
    p = tmp_path / "receipt.json"
    rg._write_json(p, receipt)
    assert rg.check_reread_receipt(p, skill)["ok"] is True
    assert receipt["full_read"] is True
    assert set(receipt["sections"]) == {"workflow", "douban_ip"}
    skill.write_text(skill.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8")
    assert rg.check_reread_receipt(p, skill)["ok"] is False


def test_redteam_check_accepts_canonical_uppercase_hash_and_composite(tmp_path):
    audit_path, a = _audit(tmp_path)
    result = rg.validate_audit(a, audit_path=audit_path, task_dir=tmp_path)
    assert result["ok"] is True, result
    assert result["composite_sha256"]
    a["verdict"] = "revise_required"
    a["audited_manuscript"]["manuscript_sha256"] = "0" * 64
    result = rg.validate_audit(a, audit_path=audit_path, task_dir=tmp_path)
    assert "HASH_MISMATCH:manuscript_sha256" in result["errors"]


def test_redteam_check_rejects_legacy_and_unresolved_pass(tmp_path):
    assert not rg.validate_audit({"verdict": "pass", "findings": []})["ok"]
    f = {"id": "R1-01", "severity": "MODERATE", "where": "L1", "problem": "unsupported",
         "evidence": "quote", "fix_needed": "add source"}
    audit_path, a = _audit(tmp_path, findings=[f], open_gaps=[])
    assert "PASS_HAS_BLOCKING_FINDINGS:R1-01" in rg.validate_audit(a, audit_path=audit_path, task_dir=tmp_path)["errors"]
    a2 = _audit(tmp_path, open_gaps=["still open"])[1]
    assert "PASS_HAS_OPEN_LOGICAL_GAPS" in rg.validate_audit(a2, audit_path=audit_path, task_dir=tmp_path)["errors"]


def test_findings_lifecycle_requires_new_receipt_file_and_auditor_confirmation(tmp_path):
    f = {"id": "R1-01", "severity": "MODERATE", "where": "L1", "problem": "unsupported",
         "evidence": "quote", "fix_needed": "add source"}
    audit_path, a = _audit(tmp_path, verdict="revise_required", findings=[f])
    ledger = rg._apply_audit_to_findings(tmp_path, a, "r1", create=True)
    rg._write_json(rg._findings_path(tmp_path), ledger)
    assert rg.check_findings(tmp_path)["ok"] is False
    receipt = tmp_path / "verification.json"
    receipt.write_text('{"checked":true}\n', encoding="utf-8")
    changed = tmp_path / "article.md"
    # RFC-0002: a legacy bool confirmation is forbidden; confirmation must be an explicit audit mapping.
    with pytest.raises(ValueError, match="AUDITOR_CONFIRMATION_AUDIT_REQUIRED_NOT_BOOL"):
        rg.close_finding(tmp_path, "R1-01", "r2", receipt, [changed], False)
    confirm = tmp_path / "red-team-audit-r2.json"
    confirm.write_text(json.dumps({"round": "r2", "verdict": "pass", "findings": [], "resolves": ["R1-01"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="VERIFICATION_RECEIPT_MISSING"):
        rg.close_finding(tmp_path, "R1-01", "r2", None, [changed], False, confirmation_audit=confirm)
    rg._write_json(rg._findings_path(tmp_path), rg.close_finding(tmp_path, "R1-01", "r2", receipt, [changed], False, confirmation_audit=confirm))
    assert rg.check_findings(tmp_path)["ok"] is True
    # changing the linked artifact invalidates the closure
    changed.write_text("changed without new audit\n", encoding="utf-8")
    assert "CLOSURE_ARTIFACT_CHANGED:R1-01" in rg.check_findings(tmp_path)["errors"]


def test_agent_state_blocks_concurrent_retry_and_marks_quota_infra(tmp_path):
    p = tmp_path / "agent-state.json"
    rg.agent_start(p, "redteam-q01-r5", "r5")
    with pytest.raises(ValueError, match="ANOTHER_TASK_RUNNING"):
        rg.agent_start(p, "redteam-q01-r5b", "r5")
    with pytest.raises(ValueError, match="AGENT_ALREADY_RUNNING"):
        rg.agent_start(p, "redteam-q01-r5", "r5")
    ledger = rg.agent_finish(p, "redteam-q01-r5", "quota_blocked")
    assert ledger["tasks"]["redteam-q01-r5"]["infra_blocked"] is True
    # after terminal quota state, a new distinct task may be registered
    assert rg.agent_start(p, "redteam-q01-r5b", "r5b")["tasks"]["redteam-q01-r5b"]["status"] == "running"


def test_redteam_prompt_is_blind_and_has_no_previous_findings():
    text = rg.build_redteam_prompt("q?", Path("article.md"), Path("receipts"), Path("schema.json"),
                                   Path("audit.json"), "r1")
    for bad in ("上一轮", "重点复核", "R1-", "F01", "是否"):
        assert bad not in text
    assert "audited_manuscript" in text and "open_logical_gaps" in text


def test_time_and_tier_ledger_check(tmp_path):
    (tmp_path / "research-state.json").write_text(json.dumps({
        "task": {"as_of": "2026-12-27"},
        "sources": [{"id": "S1", "title": "old", "retrieved_at": "2026-12-28", "tier": "native_platform", "via": "yahoo_public_index"}],
        "claims": [{"id": "C1", "text": "old：generic", "evidence": [{"source_id": "S1"}]}],
    }, ensure_ascii=False), encoding="utf-8")
    res = rg.check_ledger(tmp_path)
    assert "TIMESTAMP_AFTER_AS_OF:S1:2026-12-28>2026-12-27" in res["errors"]
    assert "INDEX_TIER_MISLABEL:S1:yahoo_public_index" in res["errors"]
    assert any(x.startswith("GENERIC_SOURCE_CLAIM:C1") for x in res["warnings"])


def test_grounding_delivery_blocks_full_when_strict_false(tmp_path):
    p = tmp_path / "g.json"
    p.write_text(json.dumps({"summary": {"hard_pass": True, "strict_pass": False,
                                         "snippet_level_citation_count": 44, "unreviewed_citation_count": 44}}), encoding="utf-8")
    assert "FULL_DELIVERY_REQUIRES_STRICT_PASS" in rg.check_grounding_delivery(p, "full")["errors"]
    assert rg.check_grounding_delivery(p, "bounded")["ok"] is True


def test_exemptions_require_manifest_and_negative_claim_matrix(tmp_path):
    (tmp_path / "build.json").write_text(json.dumps({"apply_exemptions": True}), encoding="utf-8")
    assert "EXEMPTIONS_MANIFEST_MISSING" in rg.check_exemptions(tmp_path)["errors"]
    (tmp_path / "receipts").mkdir()
    (tmp_path / "receipts" / "exemptions-manifest.json").write_text(json.dumps({"exemptions": [
        {"quote": "推断：内部归档", "reason": "internal", "reviewer": "rt-r8", "round": "r8"}
    ]}), encoding="utf-8")
    assert rg.check_exemptions(tmp_path)["ok"] is True
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"negative_claims": [{"id": "N1"}]}), encoding="utf-8")
    assert "NEGATIVE_QUERY_MATRIX_MISSING:N1" in rg.check_negative_claims(state)["errors"]
    state.write_text(json.dumps({"negative_claims": [{"id": "N1", "query_matrix": [
        {"query": "q", "platform": "weibo", "date": "2026-12-28", "returned": 0, "via": "native"}
    ]}]}), encoding="utf-8")
    assert rg.check_negative_claims(state)["ok"] is True


def test_drl_start_fresh_refuses_legacy_artifacts(tmp_path):
    target = tmp_path / "fresh-case"
    cmd = [sys.executable, str(SCRIPTS / "drl.py"), "start", "--dir", str(target),
           "--question", "fresh", "--no-workbench", "--fresh"]
    one = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    assert one.returncode == 0, one.stdout
    state = json.loads((target / "research-state.json").read_text(encoding="utf-8"))
    assert state["task"]["as_of"]
    (target / "receipts" / "old.json").write_text("{}", encoding="utf-8")
    two = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    assert two.returncode == 2
    assert json.loads(two.stdout)["error"] == "CASE_NOT_FRESH"


def test_drl_gate_redteam_alias_and_findings_cli(tmp_path):
    audit_path, a = _audit(tmp_path)
    p = subprocess.run([sys.executable, str(SCRIPTS / "drl.py"), "redteam", "check", str(audit_path),
                        "--task-dir", str(tmp_path)], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stdout
    assert json.loads(p.stdout)["ok"] is True
    assert json.loads(p.stdout)["composite_sha256"]
    f = {"id": "R1-01", "severity": "MINOR_EVIDENCE", "where": "L1", "problem": "x", "evidence": "y", "fix_needed": "z"}
    ap, a = _audit(tmp_path, verdict="revise_required", findings=[f])
    p2 = subprocess.run([sys.executable, str(SCRIPTS / "drl.py"), "gate", "findings", "init",
                         "--task-dir", str(tmp_path), "--audit", str(ap)], capture_output=True, text=True, encoding="utf-8")
    assert p2.returncode == 0, p2.stdout
    p3 = subprocess.run([sys.executable, str(SCRIPTS / "drl.py"), "gate", "findings", "check",
                         "--task-dir", str(tmp_path)], capture_output=True, text=True, encoding="utf-8")
    assert p3.returncode == 1
    assert "R1-01" in json.loads(p3.stdout)["open_blocking"]


def test_manuscript_revise_preserves_all_versions(tmp_path):
    root = tmp_path / "ms"
    ledger = {"task": {"question": "Question"}, "sources": [], "claims": []}
    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    manuscript = SCRIPTS / "tools" / "research_manuscript.py"
    if not manuscript.is_file():
        pytest.skip("research_manuscript.py is DRL-only (not part of the AWR subset)")
    init = subprocess.run([sys.executable, str(manuscript), "--dir", str(root), "init",
                           "--question", "Question", "--title", "Title", "--ledger", str(ledger_path),
                           "--mode", "deep", "--language", "en", "--target-length", "100", "--min-length", "10"],
                          capture_output=True, text=True, encoding="utf-8")
    assert init.returncode == 0, init.stdout
    initial = json.loads(init.stdout)
    for i, section in enumerate(initial["sections"]):
        f = tmp_path / (section["id"] + ".md")
        f.write_text(f"Section {i} has a unique paragraph. It explains the scope and a second concrete point with uncertainty.\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(manuscript), "--dir", str(root), "commit", section["id"], "--file", str(f)],
                           capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stdout
    first = subprocess.run([sys.executable, str(manuscript), "--dir", str(root), "assemble"],
                           capture_output=True, text=True, encoding="utf-8")
    assert first.returncode == 0, first.stdout
    opening = tmp_path / "opening-v2.md"
    opening.write_text("This revised opening has a new concrete claim and a bounded explanation with two distinct sentences and an explicit uncertainty.\n", encoding="utf-8")
    revised = subprocess.run([sys.executable, str(manuscript), "--dir", str(root), "revise", "opening", "--file", str(opening), "--assemble"],
                             capture_output=True, text=True, encoding="utf-8")
    assert revised.returncode == 0, revised.stdout
    assert (root / "drafts" / "v0001" / "article.md").is_file()
    assert (root / "drafts" / "v0002" / "article.md").is_file()
    assert (root / "chapters" / "opening" / "v0001.md").is_file()
    assert (root / "chapters" / "opening" / "v0002.md").is_file()


def test_grounding_apply_exemptions_requires_manifest(tmp_path):
    manuscript = tmp_path / "m.md"
    manuscript.write_text("# T\n\n（推断：内部归档记录，非外部事实主张）。\n", encoding="utf-8")
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"task": {"question": "Q"}, "sources": [], "claims": []}), encoding="utf-8")
    audit = SCRIPTS / "engine" / "research_grounding_audit.py"
    base = [sys.executable, str(audit), "audit", "--manuscript", str(manuscript), "--state", str(state), "--apply-exemptions"]
    bad = subprocess.run(base, capture_output=True, text=True, encoding="utf-8")
    assert bad.returncode == 2
    assert "exemptions-manifest" in (bad.stdout + bad.stderr)
    manifest = tmp_path / "exemptions.json"
    manifest.write_text(json.dumps({"exemptions": [{"quote": "（推断：内部归档记录，非外部事实主张）。",
                                                     "reason": "internal archive note", "reviewer": "rt", "round": "r8"}]},
                                   ensure_ascii=False), encoding="utf-8")
    good = subprocess.run(base + ["--exemptions-manifest", str(manifest)], capture_output=True, text=True, encoding="utf-8")
    assert good.returncode == 0, good.stdout
    out = json.loads(good.stdout)
    assert out["exemptions_manifest"]["exemptions"] == 1


def test_capability_probe_and_local_encoding_classification(tmp_path):
    text = tmp_path / "article.md"
    text.write_text("匿名能力只能说评论，唯一资料必须登录。\n", encoding="utf-8")
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"capability_probe_receipts": []}), encoding="utf-8")
    out = subprocess.run([sys.executable, str(SCRIPTS / "tools" / "research_gate.py"), "capability-check",
                          "--text", str(text), "--state", str(state)], capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 1
    assert "CAPABILITY_PROBE_RECEIPTS_MISSING" in out.stdout
    assert rg.classify_local_error("UnicodeEncodeError: 'gbk' codec can't encode character") == "LOCAL_ENCODING_ERROR"


def test_quote_binding_and_role_prompt_checks(tmp_path):
    src = tmp_path / "source.txt"
    src.write_text("archived quote supports claim", encoding="utf-8")
    state = tmp_path / "research-state.json"
    state.write_text(json.dumps({"sources": [{"id": "S1", "local_path": "source.txt"}],
                                  "claims": [{"id": "C1", "evidence": [{"source_id": "S1", "quote": "archived quote"}]}]}), encoding="utf-8")
    assert rg.check_quotes(state)["ok"] is True
    state.write_text(json.dumps({"sources": [{"id": "S1", "local_path": "source.txt"}],
                                  "claims": [{"id": "C1", "evidence": [{"source_id": "S1", "quote": "not present"}]}]}), encoding="utf-8")
    assert rg.check_quotes(state)["errors"] == ["QUOTE_NOT_FOUND:C1:S1"]
    assert rg.check_role_prompt("你是研究子 Agent，负责检索和起草。", "research")["ok"] is True
    assert rg.check_role_prompt("完成后派一个全新的独立红队", "research")["ok"] is False
    assert rg.check_role_prompt("重点复核 r1 修复，判断是否通过", "redteam")["ok"] is False
