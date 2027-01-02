"""Regression contracts for the SKILL.md reread gate and its mandatory workflow text."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

import research_gate as rg
from scripts.tools import research_lifecycle as lc
from scripts.tools import research_rfc0006 as v6

ROOT = Path(__file__).resolve().parent.parent


def _valid_skill(tmp_path: Path) -> Path:
    skill = tmp_path / "SKILL.md"
    skill.write_text(
        "# skill\n\n## 硬性流程\n\nrule one\n\n## 反爬与多源调度\n\nkeep trying\n\n## next\n\nother\n",
        encoding="utf-8",
    )
    return skill


def test_section_requires_exact_heading_not_prefix(tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text(
        "# skill\n\n## 硬性流程v2\n\nrules\n\n## 反爬与多源调度\n\nanti\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SKILL section missing"):
        rg.make_reread_receipt(skill, None)


def test_section_ignores_headings_inside_fenced_code():
    text = (
        "# skill\n\n## 硬性流程\nrule one\n```markdown\n## fake heading inside fence\n```\n"
        "rule two\n\n## 反爬与多源调度\nanti\n\n## next\nother\n"
    )
    assert rg._section(text, "## 硬性流程", level=2) == (
        "## 硬性流程\nrule one\n```markdown\n## fake heading inside fence\n```\nrule two\n"
    )
    before = (
        "## 前言\n```\n## 硬性流程\nfake rule inside fence\n```\n"
        "## 硬性流程\nreal rule\n## 反爬与多源调度\nanti\n"
    )
    assert rg._section(before, "## 硬性流程", level=2) == "## 硬性流程\nreal rule\n"


def test_duplicate_required_heading_is_rejected(tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text(
        "# skill\n\n## 硬性流程\nfirst\n\n## 硬性流程\nsecond\n\n## 反爬与多源调度\nanti\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicated"):
        rg.make_reread_receipt(skill, None)


def test_malformed_receipt_fails_closed_without_crashing(tmp_path):
    skill = _valid_skill(tmp_path)
    receipt = tmp_path / "receipt.json"
    receipt.write_text("{not-json", encoding="utf-8")
    res = rg.check_reread_receipt(receipt, skill)
    assert res["ok"] is False and "REREAD_RECEIPT_INVALID" in res["errors"]

    receipt.write_text("[]", encoding="utf-8")
    res = rg.check_reread_receipt(receipt, skill)
    assert res["ok"] is False and "REREAD_RECEIPT_INVALID" in res["errors"]

    base = {
        "schema": rg.SCHEMA_READ,
        "full_read": True,
        "nonce": "n",
        "skill_sha256": rg.sha256_file(skill),
    }
    for bad_sections in (["x"], {"workflow": "not-a-dict", "anti_crawl": {}}):
        receipt.write_text(json.dumps({**base, "sections": bad_sections}), encoding="utf-8")
        res = rg.check_reread_receipt(receipt, skill)
        assert res["ok"] is False and res["errors"]


def test_missing_skill_fails_closed_with_named_error(tmp_path):
    skill = _valid_skill(tmp_path)
    receipt = tmp_path / "receipt.json"
    rg._write_json(receipt, rg.make_reread_receipt(skill, None))
    res = rg.check_reread_receipt(receipt, tmp_path / "absent.md")
    assert res["ok"] is False and "REREAD_SKILL_MISSING" in res["errors"]


def test_mandatory_workflow_does_not_contradict_anti_crawl_policy():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    workflow = rg._section(skill, "## 硬性流程", level=2)
    anti_crawl = rg._section(skill, "## 反爬与多源调度", level=2)
    stale = [phrase for phrase in ("停该对象联网", "不改别名重试", "不换身份或出口", "不换身份/出口", "不得绕过")
             if phrase in workflow]
    if re.search(r"(?:登录|验证|限流|付费)[^。\n]{0,40}停该对象", workflow):
        stale.append("wall-condition → 停该对象")
    assert stale == [], f"mandatory workflow still tells the agent to stop on walls: {stale}"
    assert "不得直接放弃" in anti_crawl


def _valid_reread(path: Path, round_id: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    rg._write_json(path, rg.make_reread_receipt(rg.DEFAULT_SKILL, None, round_id))
    return path


def test_empty_required_sections_are_rejected(tmp_path):
    cases = {
        "workflow": "# skill\n\n## 硬性流程\n\n## 反爬与多源调度\nkeep trying\n",
        "anti_crawl": "# skill\n\n## 硬性流程\nrule one\n\n## 反爬与多源调度\n\n## end\n",
    }
    for key, text in cases.items():
        skill = tmp_path / f"empty-{key}.md"
        skill.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match=f"REREAD_SECTION_EMPTY:{key}"):
            rg.make_reread_receipt(skill, None)
        # A hand-forged self-consistent receipt over an empty heading must also fail.
        sections = {}
        for name, (start, level) in rg.REREAD_SECTIONS.items():
            sec = rg._section(text, start, level=level)
            raw = sec.encode("utf-8")
            sections[name] = {"heading": start.lstrip("# ").strip(), "bytes": len(raw),
                              "sha256": rg.sha256_bytes(raw)}
        receipt = {"schema": rg.SCHEMA_READ, "round": "R0", "completed_at": "2027-01-02T00:00:00+00:00",
                   "skill_path": str(skill.resolve()), "skill_sha256": rg.sha256_file(skill),
                   "skill_bytes": skill.stat().st_size, "full_read": True, "sections": sections,
                   "roles": None, "nonce": "n"}
        path = tmp_path / f"forged-{key}.json"
        rg._write_json(path, receipt)
        res = rg.check_reread_receipt(path)
        assert res["ok"] is False and f"REREAD_SECTION_EMPTY:{key}" in res["errors"]


def test_check_reread_uses_recorded_custom_skill_path(tmp_path):
    custom = tmp_path / "custom-skill.md"
    custom.write_text(
        "# custom\n\n## 硬性流程\ncustom rule\n\n## 反爬与多源调度\ncustom anti\n",
        encoding="utf-8",
    )
    receipt = tmp_path / "r.json"
    rg._write_json(receipt, rg.make_reread_receipt(custom, None, "R7"))
    res = rg.check_reread_receipt(receipt)
    assert res["ok"] is True and res["errors"] == []
    mismatch = rg.check_reread_receipt(receipt, rg.DEFAULT_SKILL)
    assert mismatch["ok"] is False and "REREAD_SKILL_PATH_MISMATCH" in mismatch["errors"]


def test_check_reread_rejects_missing_recorded_path_and_stale_roles(tmp_path):
    receipt = tmp_path / "r.json"
    rg._write_json(receipt, rg.make_reread_receipt(rg.DEFAULT_SKILL, None, "R0"))
    raw = json.loads(receipt.read_text(encoding="utf-8"))
    raw["skill_path"] = str(tmp_path / "recorded-but-missing.md")
    receipt.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    res = rg.check_reread_receipt(receipt)
    assert res["ok"] is False and "REREAD_SKILL_MISSING" in res["errors"]

    roles = tmp_path / "ROLES.md"
    roles.write_text("roles v1\n", encoding="utf-8")
    rr = tmp_path / "roles-receipt.json"
    rg._write_json(rr, rg.make_reread_receipt(rg.DEFAULT_SKILL, roles, "R0"))
    assert rg.check_reread_receipt(rr)["ok"] is True
    roles.write_text("roles v2 changed\n", encoding="utf-8")
    res = rg.check_reread_receipt(rr)
    assert res["ok"] is False and "REREAD_ROLES_HASH_MISMATCH" in res["errors"]


def test_reread_chain_rejects_junk_and_empty_receipts(tmp_path):
    task = tmp_path / "t"
    receipts = task / "receipts"
    receipts.mkdir(parents=True)
    (receipts / "reread-r0.json").write_text("not-json", encoding="utf-8")
    (receipts / "reread-r1.json").write_text("{}", encoding="utf-8")
    res = v6.reread_chain(task, ["0"])
    assert res["ok"] is False
    assert res["have"] == []
    assert any("REREAD_AFTER_REDTEAM_MISSING:R1" in e for e in res["errors"])
    assert sum("REREAD_RECEIPT_INVALID" in e for e in res["errors"]) >= 2
    _valid_reread(receipts / "reread-r0.json", "R0")
    _valid_reread(receipts / "reread-r1.json", "R1")
    res = v6.reread_chain(task, ["0"])
    assert res["ok"] is True and res["have"] == [0, 1]


def test_lifecycle_record_reread_rejects_invalid_and_round_mismatch(tmp_path):
    task = tmp_path / "t"
    task.mkdir()
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    res = lc.record_reread(task, "R1", bad)
    assert res["ok"] is False and any("REREAD_RECEIPT_INVALID" in e for e in res["errors"])
    assert not (task / "receipts/lifecycle-events.jsonl").exists()
    good = _valid_reread(tmp_path / "good.json", "R2")
    res = lc.record_reread(task, "R1", good)
    assert res["ok"] is False and any("REREAD_ROUND_MISMATCH" in e for e in res["errors"])
    assert not (task / "receipts/lifecycle-events.jsonl").exists()
    assert lc.record_reread(task, "R2", good)["ok"] is True


def test_lifecycle_verify_revalidates_reread_content(tmp_path):
    task = tmp_path / "t"
    receipts = task / "receipts"
    receipts.mkdir(parents=True)
    rr = receipts / "reread-r1.json"
    rr.write_text("{}", encoding="utf-8")
    event = {"event": "reread", "round": "R1", "receipt": str(rr.resolve()),
             "receipt_sha256": hashlib.sha256(rr.read_bytes()).hexdigest(), "time": "2027-01-02T00:00:00+0800"}
    (receipts / "lifecycle-events.jsonl").write_text(json.dumps(event) + "\n", encoding="utf-8")
    res = lc.verify(task)
    assert any(e.startswith("REREAD_RECEIPT_INVALID:R1") for e in res["errors"]), res["errors"]
