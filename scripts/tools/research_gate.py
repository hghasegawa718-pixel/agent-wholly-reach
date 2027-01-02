"""Research reliability gates for deep-research-loop (RFC-0001).

This module deliberately keeps every gate *inspectable and offline*: it never
calls the network, never rewrites an existing audit, and never marks a finding
closed on its own.  All mutating subcommands are explicit and write JSON
receipts.  New canonical gates are namespaced by schema versions so legacy
v1 case files remain readable as legacy artifacts.

Commands (also available through ``drl.py gate ...`` / ``drl.py redteam ...``):

    reread --skill ... --round R1 --out receipts/reread-r1.json
    redteam prompt --round R1 --question ... --article ... --receipts ... --output ...
    redteam check audit.json [--task-dir TASK --manuscript ... --ledger ... --evidence-pack ...]
    findings init --task-dir TASK --audit audit.json
    findings apply-audit --task-dir TASK --audit audit.json
    findings close --task-dir TASK --id RT1-01 --round R2 --receipt FILE --changed FILE --auditor-confirmed
    findings check --task-dir TASK
    agent start --ledger FILE --task-id ID --round R1
    agent finish --ledger FILE --task-id ID --status completed|failed|quota_blocked|aborted
    agent status --ledger FILE
    ledger-check --task-dir TASK
    grounding-delivery --grounding FILE --grade full|bounded|partial
    exemptions-check --task-dir TASK
    negative-check --state research-state.json
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

SCHEMA_READ = "drl-reread-receipt-v1"
SCHEMA_AUDIT = "redteam-audit-v1"
SCHEMA_AUDIT_V2 = "redteam-audit-v2"
SCHEMA_CLOSURE = "drl-closure-attestation-v1"
SCHEMA_STATUS = "drl-closure-status-v1"
SCHEMA_FINDINGS = "drl-findings-ledger-v1"
SCHEMA_AGENT = "drl-agent-state-v1"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILL = ROOT / "SKILL.md"
DEFAULT_ROLES = ROOT / "docs" / "adapter-audit" / "ROLES.md"

VERDICTS = ("pass", "revise_required", "major_rework", "not_ready_for_redteam")
SEVERITIES = ("BLOCKER", "MODERATE", "MINOR_EVIDENCE", "EDITORIAL", "VERIFIED")
BLOCKING = frozenset({"BLOCKER", "MODERATE", "MINOR_EVIDENCE"})
_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    # Atomic write without ever touching a symlink target.
    if path.is_symlink():
        raise ValueError(f"Refusing to write through symlink: {path}")
    fd, tmp = tempfile.mkstemp(prefix=".gate-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _parse_date(value: Any) -> _dt.date | None:
    if value is None or value == "":
        return None
    text = str(value).strip()
    try:
        return _dt.datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return _dt.date.fromisoformat(text[:10])
        except ValueError:
            return None


_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+|$)")


def _fence_update(line: str, fence: tuple[str, int] | None) -> tuple[str, int] | None:
    """Track CommonMark-style fenced code blocks so '#' lines inside them are data."""
    match = _FENCE_RE.match(line)
    if fence is None:
        if not match:
            return None
        marker = match.group(1)
        if marker[0] == "`" and "`" in match.group(2):
            return None
        return marker[0], len(marker)
    if not match:
        return fence
    marker = match.group(1)
    if marker[0] == fence[0] and len(marker) >= fence[1] and not match.group(2).strip():
        return None
    return fence


def _section(text: str, start: str, *, level: int = 2) -> str:
    """Return one required ATX section.

    The heading must match exactly (trailing whitespace aside), appear once outside
    fenced code, and end at the next heading of the same or a higher level. A rename
    such as ``## 硬性流程v2`` is a schema change, not a match for ``## 硬性流程``.
    """
    lines = text.splitlines()
    matches: list[int] = []
    fence: tuple[str, int] | None = None
    for i, line in enumerate(lines):
        if fence is not None:
            fence = _fence_update(line, fence)
            continue
        opened = _fence_update(line, None)
        if opened is not None:
            fence = opened
            continue
        if line.rstrip() == start:
            matches.append(i)
    if not matches:
        raise ValueError(f"SKILL section missing: {start}")
    if len(matches) > 1:
        raise ValueError(f"SKILL section duplicated: {start}")
    start_idx = matches[0]
    end_idx = len(lines)
    fence = None
    for i in range(start_idx + 1, len(lines)):
        line = lines[i]
        if fence is not None:
            fence = _fence_update(line, fence)
            continue
        opened = _fence_update(line, None)
        if opened is not None:
            fence = opened
            continue
        heading = _ATX_RE.match(line)
        if heading and len(heading.group(1)) <= level:
            end_idx = i
            break
    return "\n".join(lines[start_idx:end_idx]).strip() + "\n"


# Required sections are bound to the current SKILL.md structure. A heading
# rename is a schema change: update this table and the receipt tests together.
REREAD_SECTIONS = {
    "workflow": ("## 硬性流程", 2),
    "anti_crawl": ("## 反爬与多源调度", 2),
}

# ---------------------------------------------------------------------------
# P0.1 Reread receipt
# ---------------------------------------------------------------------------

def _section_has_body(section_text: str) -> bool:
    """True only when a required section carries rule text beyond its heading line."""
    lines = section_text.splitlines()
    return len(lines) > 1 and "\n".join(lines[1:]).strip() != ""


def make_reread_receipt(skill_path: Path = DEFAULT_SKILL,
                        roles_path: Path | None = DEFAULT_ROLES,
                        round_id: str = "R0") -> dict:
    """Read the complete SKILL/ROLES files and emit a section-bound receipt.

    Reading the whole file here is intentional: the previous failure mode was a
    shell pipe that displayed only lines 24-29 while the agent claimed a full
    reread.  The receipt records both whole-file and required-section hashes.
    """
    skill_bytes = skill_path.read_bytes()
    skill_text = skill_bytes.decode("utf-8-sig")
    sections = {}
    for key, (start, level) in REREAD_SECTIONS.items():
        body = _section(skill_text, start, level=level)
        if not _section_has_body(body):
            raise ValueError(f"REREAD_SECTION_EMPTY:{key}")
        raw = body.encode("utf-8")
        sections[key] = {"heading": start.lstrip("# ").strip(), "bytes": len(raw),
                         "sha256": sha256_bytes(raw)}
    receipt = {
        "schema": SCHEMA_READ,
        "round": str(round_id),
        "completed_at": _now(),
        "skill_path": str(skill_path.resolve()),
        "skill_sha256": sha256_bytes(skill_bytes),
        "skill_bytes": len(skill_bytes),
        "full_read": True,
        "sections": sections,
        "roles": None,
    }
    if roles_path is not None and roles_path.is_file():
        roles_bytes = roles_path.read_bytes()
        receipt["roles"] = {"path": str(roles_path.resolve()), "sha256": sha256_bytes(roles_bytes),
                            "bytes": len(roles_bytes)}
    receipt["nonce"] = uuid.uuid4().hex
    return receipt


def check_reread_receipt(receipt_path: Path, skill_path: Path | None = None,
                         roles_path: Path | None = None) -> dict:
    """Validate a receipt against current bytes, binding recorded skill/roles paths.

    With no explicit ``skill_path`` the path recorded inside the receipt is used, so
    ``reread --skill custom`` can be checked by ``reread-check --receipt`` alone.
    An explicit path is an override assertion and must match the recorded source.
    """
    errors: list[str] = []
    if not receipt_path.is_file():
        return {"ok": False, "errors": ["REREAD_RECEIPT_MISSING"], "receipt": str(receipt_path)}
    try:
        r = _load_json(receipt_path)
    except (OSError, ValueError):
        return {"ok": False, "errors": ["REREAD_RECEIPT_INVALID"], "receipt": str(receipt_path)}
    if not isinstance(r, dict):
        return {"ok": False, "errors": ["REREAD_RECEIPT_INVALID"], "receipt": str(receipt_path)}
    if r.get("schema") != SCHEMA_READ:
        errors.append("REREAD_SCHEMA_INVALID")
    if r.get("full_read") is not True:
        errors.append("REREAD_NOT_FULL")
    if not r.get("nonce"):
        errors.append("REREAD_NONCE_MISSING")
    recorded_skill = r.get("skill_path")
    if skill_path is not None:
        effective_skill: Path | None = Path(skill_path)
        if not isinstance(recorded_skill, str) or not recorded_skill.strip():
            errors.append("REREAD_SKILL_PATH_MISMATCH")
        else:
            try:
                if Path(recorded_skill).resolve() != effective_skill.resolve():
                    errors.append("REREAD_SKILL_PATH_MISMATCH")
            except OSError:
                errors.append("REREAD_SKILL_PATH_INVALID")
    elif isinstance(recorded_skill, str) and recorded_skill.strip():
        effective_skill = Path(recorded_skill)
    else:
        effective_skill = None
        errors.append("REREAD_SKILL_PATH_MISSING")
    recorded_roles = r.get("roles")
    if recorded_roles is not None:
        if not isinstance(recorded_roles, dict):
            errors.append("REREAD_ROLES_INVALID")
        else:
            recorded_roles_path = recorded_roles.get("path")
            if not isinstance(recorded_roles_path, str) or not recorded_roles_path.strip():
                errors.append("REREAD_ROLES_PATH_MISSING")
            else:
                effective_roles = Path(recorded_roles_path)
                if roles_path is not None:
                    try:
                        if Path(roles_path).resolve() != effective_roles.resolve():
                            errors.append("REREAD_ROLES_PATH_MISMATCH")
                    except OSError:
                        errors.append("REREAD_ROLES_PATH_INVALID")
                try:
                    roles_bytes = effective_roles.read_bytes()
                except OSError:
                    errors.append("REREAD_ROLES_MISSING")
                else:
                    if sha256_bytes(roles_bytes) != str(recorded_roles.get("sha256") or "").lower():
                        errors.append("REREAD_ROLES_HASH_MISMATCH")
                    if recorded_roles.get("bytes") is not None and recorded_roles.get("bytes") != len(roles_bytes):
                        errors.append("REREAD_ROLES_BYTES_MISMATCH")
    sections = r.get("sections")
    sections_valid = isinstance(sections, dict)
    if not sections_valid:
        sections = {}
        errors.append("REREAD_SECTIONS_INVALID")
    raw: bytes | None = None
    if effective_skill is not None:
        try:
            raw = effective_skill.read_bytes()
        except OSError:
            errors.append("REREAD_SKILL_MISSING")
    current = sha256_bytes(raw) if raw is not None else None
    if raw is not None and r.get("skill_sha256") != current:
        errors.append("REREAD_STALE_SKILL_HASH")
    text: str | None = None
    if raw is not None:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            errors.append("REREAD_SKILL_ENCODING_INVALID")
    if text is not None:
        for key, (start, level) in REREAD_SECTIONS.items():
            try:
                sec = _section(text, start, level=level)
                if not _section_has_body(sec):
                    errors.append(f"REREAD_SECTION_EMPTY:{key}")
                    continue
                expected = sha256_bytes(sec.encode("utf-8"))
            except ValueError as exc:
                errors.append(str(exc))
                continue
            entry = sections.get(key)
            actual = entry.get("sha256") if isinstance(entry, dict) else None
            if sections_valid and actual != expected:
                errors.append(f"REREAD_SECTION_HASH_MISMATCH:{key}")
    return {"ok": not errors, "errors": errors, "receipt": str(receipt_path),
            "skill_sha256": r.get("skill_sha256"), "section_hashes": sections}


def _reread_round_number(value: Any) -> int | None:
    match = re.fullmatch(r"[Rr]?([0-9]{1,9})", str(value or "").strip())
    return int(match.group(1)) if match else None


def check_reread_for_round(receipt_path: Path, round_id: Any) -> dict:
    """Validate receipt content and its recorded round; shared by lifecycle consumers."""
    result = check_reread_receipt(Path(receipt_path))
    errors = list(result.get("errors") or [])
    if not result.get("ok") and "REREAD_RECEIPT_INVALID" not in errors:
        errors.insert(0, "REREAD_RECEIPT_INVALID")
    expected = _reread_round_number(round_id)
    if expected is None:
        errors.append("REREAD_ROUND_INVALID")
    actual = None
    try:
        data = _load_json(Path(receipt_path))
        if isinstance(data, dict):
            actual = _reread_round_number(data.get("round"))
    except (OSError, ValueError):
        pass
    if expected is not None and actual != expected:
        errors.append("REREAD_ROUND_MISMATCH")
    return {"ok": not errors, "errors": errors, "receipt": str(receipt_path),
            "round": round_id, "receipt_round": actual}


# ---------------------------------------------------------------------------
# P0.2 / P0.3 canonical red-team audit
# ---------------------------------------------------------------------------

def build_redteam_prompt(question: str, article: Path, receipts: Path, schema: Path,
                         output: Path, round_id: str) -> str:
    """Minimal blind-review prompt.  No prior findings or suspicion checklist."""
    return (
        "你是独立红队审稿人，只读审稿，不改稿。\n"
        f"问题：{question}\n"
        f"新版完整长文：{article}\n"
        f"原始证据入口：{receipts}\n"
        f"输出路径：{output}\n"
        f"输出 schema：{schema}\n"
        f"round：{round_id}\n"
        f"skill_sha256：{sha256_file(DEFAULT_SKILL)}\n"
        "请自行从头通读全文，并自行决定回源核验路线。\n"
        "不要修改主稿、receipts、research-state、findings-ledger 或 build 文件。\n"
        "只输出符合 schema 的 UTF-8 JSON；不得省略 audited_manuscript、"
        "argument_map、open_logical_gaps、accepted_evidence_gaps、"
        "missing_crucial_tests、review_context。\n"
        "输出路径必须是 red-team-audit-rN.json；你必须把 canonical JSON 写入该路径，"
        "不得只返回聊天意见；允许只读主稿/证据，但必须写自己的 audit JSON。\n"
        "review_context 必须写真实 subagent_session_id(独立审稿会话的稳定 ID)、roles_sha256(ROLES.md)、"
        "prompt_sha256、fresh_refetch(performed/scope)，以及 independent/blind/prior_audit_access/"
        "reviewer_continuation_of。\n"
        "不得引用本轮主代理未提供的历史审计来缩小审查范围；"
        "如何审、核什么由你决定。\n"
    )


def _resolve_artifact(value: str | Path, audit_path: Path | None, task_dir: Path | None) -> Path | None:
    p = Path(value).expanduser()
    if p.is_absolute():
        return p if p.is_file() else None
    candidates = [Path.cwd() / p]
    if audit_path is not None:
        candidates += [audit_path.parent / p, audit_path.parent.parent / p]
    if task_dir is not None:
        candidates += [task_dir / p, task_dir.parent / p]
    for c in candidates:
        if c.is_file():
            return c.resolve()
    return None


def _verify_evidence_pack_members(pack_path: Path, task_dir: Path | None, errors: list[str]) -> None:
    """RFC-0002: a manifest hash alone is not enough; verify every member on disk."""
    try:
        pack = _load_json(pack_path)
    except Exception:
        errors.append("EVIDENCE_PACK_UNREADABLE")
        return
    files = pack.get("files")
    if not isinstance(files, list) or not files:
        errors.append("EVIDENCE_PACK_MEMBERS_MISSING")
        return
    base = pack_path.parent
    for i, item in enumerate(files):
        if not isinstance(item, dict):
            errors.append(f"EVIDENCE_PACK_MEMBER_INVALID:{i}")
            continue
        raw = str(item.get("path") or "")
        if not raw:
            errors.append(f"EVIDENCE_PACK_MEMBER_PATH_MISSING:{i}")
            continue
        cand = Path(raw)
        candidates = [cand] if cand.is_absolute() else [task_dir / cand if task_dir else cand, base / cand]
        found = next((x for x in candidates if x.is_file()), None)
        if found is None:
            errors.append(f"EVIDENCE_MEMBER_MISSING:{raw}")
            continue
        if sha256_file(found) != str(item.get("sha256") or "").lower():
            errors.append(f"EVIDENCE_MEMBER_HASH_MISMATCH:{raw}")
        if item.get("bytes") is not None and found.stat().st_size != item.get("bytes"):
            errors.append(f"EVIDENCE_MEMBER_SIZE_MISMATCH:{raw}")


def _validate_v2_audit(audit: dict, ctx: dict, errors: list[str], warnings: list[str]) -> None:
    """RFC-0002 strict checks. v1 files remain readable as legacy only."""
    audited = audit.get("audited_manuscript")
    if not isinstance(audited, dict):
        errors.append("AUDITED_MANUSCRIPT_NOT_OBJECT")
    else:
        flh = str(audited.get("findings_ledger_sha256") or "")
        if not _HEX64.fullmatch(flh):
            errors.append("AUDIT_HASH_INVALID:findings_ledger_sha256")
    gaps = audit.get("accepted_evidence_gaps")
    if isinstance(gaps, list):
        for i, gap in enumerate(gaps):
            if not isinstance(gap, dict):
                errors.append(f"ACCEPTED_GAP_NOT_OBJECT:{i}")
                continue
            kind = str(gap.get("kind") or "")
            if kind not in ("evidence_limitation", "scope_limitation", "sampling_limitation"):
                errors.append(f"ACCEPTED_GAP_FORBIDDEN_KIND:{i}:{kind or 'missing'}")
    # skill/roles must match current files, not just be 64 hex
    for field, path, code in (("skill_sha256", DEFAULT_SKILL, "SKILL_SHA256_MISMATCH"),
                              ("roles_sha256", DEFAULT_ROLES, "ROLES_SHA256_MISMATCH")):
        val = str(ctx.get(field) or "").lower()
        if not _HEX64.fullmatch(val) or not path.is_file():
            errors.append(code if val and path.is_file() else f"REVIEW_CONTEXT_{field.upper()}_MISSING")
        elif sha256_file(path) != val:
            errors.append(code)
    fr = ctx.get("fresh_refetch")
    if not isinstance(fr, dict):
        errors.append("FRESH_REFETCH_STRUCTURED_REQUIRED")
    else:
        if type(fr.get("performed")) is not bool or fr.get("scope") not in ("full", "partial", "limited", None):
            errors.append("FRESH_REFETCH_INVALID")
        if fr.get("performed"):
            srcs = fr.get("sources_refetched")
            if not isinstance(srcs, list) or not srcs:
                errors.append("REFTCH_EVIDENCE_MISSING")
            else:
                for i, src in enumerate(srcs):
                    if not isinstance(src, dict) or not src.get("url") or not _HEX64.fullmatch(str(src.get("sha256") or "")):
                        errors.append(f"REFTCH_SOURCE_INVALID:{i}")


def validate_audit(audit: dict, *, audit_path: Path | None = None, task_dir: Path | None = None,
                   manuscript_path: Path | None = None, ledger_path: Path | None = None,
                   evidence_pack_path: Path | None = None, ignore_settled_findings_ledger: bool = False) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(audit, dict):
        return {"ok": False, "errors": ["AUDIT_NOT_OBJECT"], "warnings": []}
    audit_schema = audit.get("schema")
    if audit_schema not in (SCHEMA_AUDIT, SCHEMA_AUDIT_V2):
        errors.append("AUDIT_SCHEMA_NOT_CANONICAL")
    is_v2 = audit_schema == SCHEMA_AUDIT_V2
    if not is_v2:
        warnings.append("LEGACY_AUDIT_V1_NOT_FOR_NEW_PASS_CLOSURE")
    for key in ("round", "auditor", "audited_manuscript", "verdict", "overall_assessment",
                "argument_map", "findings", "open_logical_gaps", "accepted_evidence_gaps",
                "missing_crucial_tests", "review_context"):
        if key not in audit:
            errors.append(f"MISSING_FIELD:{key}")
    if audit.get("verdict") not in VERDICTS:
        errors.append(f"INVALID_VERDICT:{audit.get('verdict')}")
    if not isinstance(audit.get("argument_map"), (dict, list, str)) or not audit.get("argument_map"):
        errors.append("ARGUMENT_MAP_EMPTY")
    for key in ("open_logical_gaps", "accepted_evidence_gaps", "missing_crucial_tests"):
        if key in audit and not isinstance(audit.get(key), list):
            errors.append(f"NOT_LIST:{key}")
    if not isinstance(audit.get("findings"), list):
        errors.append("FINDINGS_NOT_LIST")
    blocking: list[str] = []
    editorial: list[str] = []
    seen: set[str] = set()
    for i, f in enumerate(audit.get("findings") or []):
        if not isinstance(f, dict):
            errors.append(f"FINDING_NOT_OBJECT:{i}")
            continue
        fid = str(f.get("id") or "")
        if not fid:
            errors.append(f"FINDING_ID_MISSING:{i}")
        elif fid in seen:
            errors.append(f"FINDING_ID_DUP:{fid}")
        seen.add(fid)
        sev = f.get("severity")
        if sev not in SEVERITIES:
            errors.append(f"INVALID_SEVERITY:{fid}:{sev}")
        for key in ("where", "problem", "evidence", "fix_needed"):
            if key not in f:
                errors.append(f"FINDING_FIELD_MISSING:{fid}:{key}")
        if sev in BLOCKING:
            blocking.append(fid)
            if not str(f.get("where") or "").strip() or not str(f.get("problem") or "").strip():
                errors.append(f"BLOCKING_FINDING_INCOMPLETE:{fid}")
        if sev == "EDITORIAL":
            editorial.append(fid)
    if audit.get("verdict") == "pass":
        if blocking:
            errors.append("PASS_HAS_BLOCKING_FINDINGS:" + ",".join(blocking))
        if audit.get("open_logical_gaps"):
            errors.append("PASS_HAS_OPEN_LOGICAL_GAPS")
        if audit.get("missing_crucial_tests"):
            errors.append("PASS_HAS_MISSING_CRUCIAL_TESTS")
    ctx = audit.get("review_context")
    if isinstance(ctx, dict):
        fresh = ctx.get("fresh_native_refetch_performed")
        limited = ctx.get("live_recheck_limited")
        if type(fresh) is not bool or type(limited) is not bool:
            errors.append("REVIEW_CONTEXT_BOOLEANS_REQUIRED")
        elif audit.get("verdict") == "pass" and fresh is False and limited is not True:
            errors.append("PASS_WITHOUT_FRESH_REFETCH_MUST_DECLARE_LIMITED")
        skill_hash = str(ctx.get("skill_sha256") or "")
        if not _HEX64.fullmatch(skill_hash):
            errors.append("REVIEW_CONTEXT_SKILL_SHA256_MISSING")
        if is_v2:
            _validate_v2_audit(audit, ctx, errors, warnings)
    else:
        errors.append("REVIEW_CONTEXT_NOT_OBJECT")

    # Binding: compare hashes to actual artifacts when supplied/resolvable.
    audited = audit.get("audited_manuscript")
    m_path = manuscript_path
    l_path = ledger_path
    e_path = evidence_pack_path
    if isinstance(audited, dict):
        if m_path is None and audited.get("path"):
            m_path = _resolve_artifact(audited["path"], audit_path, task_dir)
        if l_path is None and task_dir is not None and (task_dir / "research-state.json").is_file():
            l_path = task_dir / "research-state.json"
        if e_path is None and task_dir is not None and (task_dir / "evidence-pack.json").is_file():
            e_path = task_dir / "evidence-pack.json"
        if is_v2:
            fl_path = task_dir / "findings-ledger.json" if task_dir is not None else None
            if fl_path is not None:
                actual_fl = sha256_file(fl_path) if fl_path.is_file() else None
                claimed_fl = str(audited.get("findings_ledger_sha256") or "").lower()
                if actual_fl is None:
                    if audit.get("verdict") == "pass":
                        errors.append("ARTIFACT_MISSING_FOR_PASS:findings_ledger_sha256")
                elif claimed_fl != actual_fl and not ignore_settled_findings_ledger:
                    errors.append("HASH_MISMATCH:findings_ledger_sha256")
            if e_path is not None and Path(e_path).is_file():
                _verify_evidence_pack_members(Path(e_path), task_dir, errors)
        for key in ("manuscript_sha256", "ledger_sha256", "evidence_pack_sha256"):
            value = str(audited.get(key) or "")
            if not _HEX64.fullmatch(value):
                errors.append(f"AUDIT_HASH_INVALID:{key}")
        actual: dict[str, str] = {}
        for key, p in (("manuscript_sha256", m_path), ("ledger_sha256", l_path),
                       ("evidence_pack_sha256", e_path)):
            if p is not None and Path(p).is_file():
                actual[key] = sha256_file(Path(p))
                claimed = str(audited.get(key) or "").lower()
                if claimed != actual[key]:
                    errors.append(f"HASH_MISMATCH:{key}")
            elif audit.get("verdict") == "pass":
                errors.append(f"ARTIFACT_MISSING_FOR_PASS:{key}")
        if len(actual) == 3:
            if is_v2 and task_dir is not None:
                flp = task_dir / "findings-ledger.json"
                actual["findings_ledger_sha256"] = (claimed_fl if ignore_settled_findings_ledger else (sha256_file(flp) if flp.is_file() else ""))
                composite = sha256_bytes(f"{actual['manuscript_sha256']}|{actual['ledger_sha256']}|{actual['evidence_pack_sha256']}|{actual['findings_ledger_sha256']}".encode())
            else:
                composite = sha256_bytes(f"{actual['manuscript_sha256']}|{actual['ledger_sha256']}|{actual['evidence_pack_sha256']}".encode())
            if audited.get("composite_sha256") and str(audited["composite_sha256"]).lower() != composite:
                errors.append("COMPOSITE_HASH_MISMATCH")
        else:
            composite = None
    else:
        composite = None
    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "verdict": audit.get("verdict"),
        "blocking_findings": blocking,
        "editorial_findings": editorial,
        "open_logical_gaps": audit.get("open_logical_gaps") or [],
        "accepted_evidence_gaps": audit.get("accepted_evidence_gaps") or [],
        "composite_sha256": composite,
    }


# ---------------------------------------------------------------------------
# RFC-0002 two-phase closure attestation
# ---------------------------------------------------------------------------

def _closure_artifact_paths(task_dir: Path, audit: dict) -> dict[str, Path]:
    aud = audit.get("audited_manuscript") or {}
    m = aud.get("path")
    m_path = (task_dir / m) if m and not Path(str(m)).is_absolute() else Path(str(m or task_dir / "manuscript/drafts"))
    return {"manuscript_sha256": m_path, "ledger_sha256": task_dir / "research-state.json",
            "evidence_pack_sha256": task_dir / "evidence-pack.json"}


def attest_closure(task_dir: Path, audit_path: Path, out_path: Path | None = None) -> dict:
    """Generate a post-closure attestation binding the final pass audit to the settled findings ledger.

    The audit binds the pre-closure findings ledger (all findings were open/pending review at audit time).
    Closure itself mutates the ledger; this attestation records both hashes and requires every closed
    finding to point at this same confirmation audit with an explicit resolves entry.
    """
    audit = _load_json(audit_path)
    errs: list[str] = []
    if audit.get("schema") != SCHEMA_AUDIT_V2:
        errs.append("CLOSURE_REQUIRES_AUDIT_V2")
    if audit.get("verdict") != "pass":
        errs.append("CLOSURE_REQUIRES_PASS_VERDICT")
    if audit.get("open_logical_gaps"):
        errs.append("CLOSURE_AUDIT_HAS_OPEN_GAPS")
    if audit.get("missing_crucial_tests"):
        errs.append("CLOSURE_AUDIT_HAS_MISSING_TESTS")
    for f in audit.get("findings") or []:
        if isinstance(f, dict) and f.get("severity") in BLOCKING:
            errs.append(f"CLOSURE_AUDIT_HAS_BLOCKING:{f.get('id')}")
    aud = audit.get("audited_manuscript") or {}
    # Frozen artifacts (manuscript / research-state / evidence-pack) must still match the audit.
    for key, path in _closure_artifact_paths(task_dir, audit).items():
        if not path.is_file():
            errs.append(f"CLOSURE_ARTIFACT_MISSING:{key}")
        elif str(aud.get(key) or "").lower() != sha256_file(path):
            errs.append(f"CLOSURE_ARTIFACT_CHANGED:{key}")
    # Composite is checked against the audit's own pre-closure declared hashes.
    declared = [str(aud.get(k) or "").lower() for k in ("manuscript_sha256","ledger_sha256","evidence_pack_sha256","findings_ledger_sha256")]
    if str(aud.get("composite_sha256") or "").lower() != sha256_bytes("|".join(declared).encode()):
        errs.append("CLOSURE_AUDIT_COMPOSITE_INVALID")
    fc = check_findings(task_dir)
    if not fc.get("ok"):
        errs.extend(["CLOSURE_FINDINGS_NOT_SETTLED"] + list(fc.get("errors") or []))
    ledger = _load_findings(task_dir)
    aid = sha256_file(audit_path)
    resolved = audit.get("resolves") or audit.get("confirmed_findings") or []
    resolved_set = set(resolved.keys()) if isinstance(resolved, dict) else {str(x) for x in (resolved or [])}
    closed_ids = []
    for f in ledger.get("findings") or []:
        if f.get("status") != "closed":
            continue
        closed_ids.append(f.get("id"))
        c = f.get("closure") or {}
        if str(c.get("receipt_sha256") or "") != aid:
            errs.append(f"CLOSURE_RECEIPT_NOT_FINAL_AUDIT:{f.get('id')}")
        if f.get("id") not in resolved_set:
            errs.append(f"CLOSURE_FINDING_NOT_MAPPED:{f.get('id')}")
    errs.extend(_rfc0006_core_errors(task_dir, audit_path))
    if errs:
        raise ValueError("CLOSURE_ATTESTATION_FAILED:" + ";".join(errs))
    fl_hash = sha256_file(task_dir / "findings-ledger.json")
    att = {
        "schema": SCHEMA_CLOSURE, "created_at": _now(), "task_dir": str(task_dir.resolve()),
        "audit": str(audit_path.resolve()), "audit_sha256": aid,
        "audit_round": audit.get("round"), "audit_verdict": "pass",
        "audited_manuscript": aud,
        "findings_ledger_sha256_audited": str(aud.get("findings_ledger_sha256") or "").lower(),
        "findings_ledger_sha256_settled": fl_hash,
        "settled_findings": fc,
        "closed_findings": sorted(closed_ids),
        "open_editorial": list(fc.get("open_editorial") or []),
        "delivery_grade_required": "bounded",
        "composite_sha256": sha256_bytes(f"{aid}|{fl_hash}|{aud.get('manuscript_sha256')}|{aud.get('evidence_pack_sha256')}".encode()),
    }
    if out_path is not None:
        _write_json(out_path, att)
    return att


def _rfc0005_audit_checks(task_dir: Path, audit_path: Path, audit: dict) -> list[str]:
    """RFC-0005: immutable reviewer handoff + independent final pass for cases with handoff records."""
    errors: list[str] = []
    hp = task_dir / "receipts" / "reviewer-handoffs.jsonl"
    if hp.is_file():
        recs = []
        for line in hp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try: recs.append(json.loads(line))
                except Exception: pass
        rd = str(audit.get("round") or "")
        rec = next((r for r in recs if str(r.get("round") or "") == rd), None)
        if rec is None:
            errors.append("REVIEWER_HANDOFF_MISSING")
        elif str(rec.get("delivery_sha256") or "").lower() != sha256_file(audit_path):
            errors.append("AUDIT_MUTATED_AFTER_DELIVERY")
        elif str(rec.get("subagent_session_id") or "") != str((audit.get("review_context") or {}).get("subagent_session_id") or ""):
            errors.append("REVIEWER_SESSION_MISMATCH")
    rc = audit.get("review_context") or {}
    if audit.get("verdict") == "pass" and "independent" in rc:
        if rc.get("independent") is not True or rc.get("blind") is not True or rc.get("reviewer_continuation_of") not in (None, ""):
            errors.append("FINAL_PASS_NOT_INDEPENDENT")
    return errors


def validate_host_prompt(prompt_path: Path, audit_path: Path | None = None) -> dict:
    """Keep RFC-0006 schema/hash checks; apply the active runtime's identity syntax."""
    if __package__:
        from . import research_rfc0006 as r6, research_harness as harness
    else:
        import research_rfc0006 as r6
        import research_harness as harness
    result = r6.validate_prompt(prompt_path, audit_path)
    if audit_path is None or not audit_path.is_file() or any(
            error.startswith('AUDIT_PARSE_FAILED') for error in result['errors']):
        return result
    ctx = _load_json(audit_path).get('review_context') or {}
    sid = ctx.get('subagent_session_id')
    # Do not alter the audit or drop unrelated validation errors.
    if harness.stable_id(sid) and sid != ctx.get('reviewer_id'):
        errors = [err for err in result['errors'] if err != 'AUDIT_SESSION_NOT_UUID']
    else:
        errors = list(result['errors'])
        if 'AUDIT_SESSION_NOT_UUID' not in errors:
            errors.append('AUDIT_SESSION_INVALID')
    return {**result, 'ok': not errors, 'errors': errors}


def _rfc0006_core_errors(task_dir: Path, audit_path: Path) -> list[str]:
    """RFC-0006 checks for handoff-enabled new cases: canonical/managed/post-review/reread/coverage."""
    errors: list[str] = []
    if not (task_dir / "receipts" / "reviewer-handoffs.jsonl").is_file():
        return errors
    try:
        import research_rfc0006 as r6
        fd = r6.managed_manuscript(task_dir)
        errors.extend("MANAGED:" + e for e in fd.get("errors") or [])
        rp = task_dir / "manuscript" / "result.json"
        md = None
        if rp.is_file():
            try: md = Path(str(_load_json(rp).get("artifact_path") or ""))
            except Exception: pass
        if md and md.is_file():
            pr = r6.post_review(task_dir, audit_path, md)
            errors.extend("POSTREVIEW:" + e for e in pr.get("errors") or [])
        rr = r6.reread_chain(task_dir)
        errors.extend("REREAD:" + e for e in rr.get("errors") or [])
        cv = r6.reviewer_coverage(task_dir)
        errors.extend("COVERAGE:" + e for e in cv.get("errors") or [])
        # prompt/audit canonical check if prompt file present
        m = re.search(r"red-team-audit-r(\d+)\.json$", audit_path.name)
        if m:
            pp = task_dir / f"redteam-prompt-r{m.group(1)}.txt"
            if pp.is_file():
                pv = validate_host_prompt(pp, audit_path)
                errors.extend("PROMPT:" + e for e in pv.get("errors") or [])
    except Exception as e:
        errors.append(f"RFC0006_CHECK_FAILED:{type(e).__name__}")
    return errors


def check_closure_attestation(task_dir: Path, att_path: Path) -> dict:
    errors: list[str] = []
    if not att_path.is_file():
        return {"ok": False, "errors": ["CLOSURE_ATTESTATION_MISSING"]}
    att = _load_json(att_path)
    if att.get("schema") != SCHEMA_CLOSURE:
        errors.append("CLOSURE_ATTESTATION_SCHEMA_INVALID")
    ap = Path(str(att.get("audit") or ""))
    flp = task_dir / "findings-ledger.json"
    if not ap.is_file():
        errors.append("CLOSURE_AUDIT_FILE_MISSING")
    elif sha256_file(ap) != att.get("audit_sha256"):
        errors.append("CLOSURE_AUDIT_CHANGED")
    if ap.is_file():
        errors.extend(_rfc0005_audit_checks(task_dir, ap, _load_json(ap)))
        errors.extend(_rfc0006_core_errors(task_dir, ap))
    if not flp.is_file():
        errors.append("FINDINGS_LEDGER_MISSING")
    elif sha256_file(flp) != att.get("findings_ledger_sha256_settled"):
        errors.append("CLOSURE_SETTLED_FINDINGS_LEDGER_CHANGED")
    fc = check_findings(task_dir)
    if not fc.get("ok"):
        errors.extend(["CLOSURE_FINDINGS_NOT_OK"] + list(fc.get("errors") or []))
    expected = sha256_bytes(f"{att.get('audit_sha256')}|{att.get('findings_ledger_sha256_settled')}|{att.get('audited_manuscript',{}).get('manuscript_sha256')}|{att.get('audited_manuscript',{}).get('evidence_pack_sha256')}".encode())
    if str(att.get("composite_sha256") or "") != expected:
        errors.append("CLOSURE_ATTESTATION_COMPOSITE_INVALID")
    return {"ok": not errors, "errors": errors, "audit": str(ap), "closed_findings": att.get("closed_findings") or [], "composite_sha256": expected if not errors else None}


def _find_final_audit(task_dir: Path) -> Path | None:
    audits = []
    for p in task_dir.glob("red-team-audit-r*.json"):
        try:
            a = _load_json(p)
            audits.append((str(a.get("round") or p.stem), p))
        except Exception:
            continue
    def round_number(row):
        return int(row[0][1:]) if re.fullmatch(r'R[0-9]{1,9}', row[0]) else -1
    return max(audits, key=round_number)[1] if audits else None


def build_closure_status(task_dir: Path, *, grounding_path: Path | None = None,
                         attestation_path: Path | None = None) -> dict:
    """RFC-0002: recompute final status from authoritative artifacts, never from stale hand counters."""
    ledger = _load_findings(task_dir)
    fc = check_findings(task_dir)
    final_audit = _find_final_audit(task_dir)
    audit = _load_json(final_audit) if final_audit else {}
    findings = ledger.get("findings") or []
    open_findings = [f for f in findings if f.get("status") != "closed"]
    open_blocking = [f.get("id") for f in open_findings if f.get("severity") in BLOCKING]
    open_editorial = [f.get("id") for f in open_findings if f.get("severity") == "EDITORIAL"]
    status = {
        "schema": SCHEMA_STATUS, "generated_at": _now(), "task_dir": str(task_dir.resolve()),
        "final_audit": str(final_audit.resolve()) if final_audit else None,
        "final_audit_sha256": sha256_file(final_audit) if final_audit else None,
        "final_audit_round": audit.get("round"), "redteam_verdict": audit.get("verdict"),
        "redteam_findings": len(audit.get("findings") or []),
        "findings_total": len(findings), "findings_open": len(open_findings),
        "blocking_open": open_blocking, "open_editorial": open_editorial,
        "findings_ledger_sha256": sha256_file(task_dir / "findings-ledger.json") if (task_dir / "findings-ledger.json").is_file() else None,
        "findings_check_ok": bool(fc.get("ok")), "findings_check_errors": fc.get("errors") or [],
        "ledger_rounds": ledger.get("rounds") or [],
    }
    if grounding_path is not None and grounding_path.is_file():
        gj = _load_json(grounding_path); s = gj.get("summary") if isinstance(gj.get("summary"), dict) else gj
        status["grounding"] = {"path": str(grounding_path.resolve()), "sha256": sha256_file(grounding_path),
                               "hard_pass": s.get("hard_pass"), "strict_pass": s.get("strict_pass"),
                               "snippet_level_citation_count": s.get("snippet_level_citation_count"),
                               "unreviewed_citation_count": s.get("unreviewed_citation_count")}
    if attestation_path is not None and attestation_path.is_file():
        status["attestation"] = {"path": str(attestation_path.resolve()), "sha256": sha256_file(attestation_path)}
    hp = task_dir / "receipts" / "reviewer-handoffs.jsonl"
    if hp.is_file():
        recs = []
        for line in hp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try: recs.append(json.loads(line))
                except Exception: pass
        audits = sorted(task_dir.glob("red-team-audit-r*.json"))
        status["reviewer_instances"] = len({str(r.get("subagent_session_id") or "") for r in recs if r.get("subagent_session_id")})
        status["audit_rounds"] = len(audits)
        cont = []
        for apath in audits:
            try:
                aa = _load_json(apath)
                if str((aa.get("review_context") or {}).get("reviewer_continuation_of") or ""):
                    cont.append(str(aa.get("round") or apath.stem))
            except Exception: pass
        status["continuation_rounds"] = cont
        by_round = {str(r.get("round") or ""): r for r in recs}
        mutated = []
        for apath in audits:
            try: aa = _load_json(apath)
            except Exception: continue
            rr = str(aa.get("round") or "")
            rec = by_round.get(rr)
            if rec and str(rec.get("delivery_sha256") or "").lower() != sha256_file(apath):
                mutated.append(rr)
        status["lead_modified_audits"] = mutated
        try:
            import research_rfc0006 as r6
            import research_rfc0005 as r5
            rp = task_dir / "manuscript" / "result.json"
            md = None
            if rp.is_file():
                try: md = Path(str(_load_json(rp).get("artifact_path") or ""))
                except Exception: pass
            if final_audit and md and md.is_file():
                pr = r6.post_review(task_dir, final_audit, md)
                status["post_review_edits"] = not bool(pr.get("ok"))
            else:
                status["post_review_edits"] = True
            status["managed_manuscript_ready"] = bool(r6.managed_manuscript(task_dir).get("ok"))
            gb = False
            if md and md.is_file():
                msha = sha256_file(md)
                for gp in task_dir.glob("receipts/grounding*.json"):
                    try:
                        gj = _load_json(gp)
                        if str(gj.get("manuscript_sha256") or "").lower() == msha:
                            gb = True
                    except Exception: pass
            status["grounding_bound"] = gb
            try:
                status["closure_ok"] = bool(attestation_path is not None and attestation_path.is_file() and check_closure_attestation(task_dir, attestation_path).get("ok"))
            except Exception:
                status["closure_ok"] = False
            if md and md.is_file() and (task_dir / "research-state.json").is_file():
                refs = r5.references_audit(md, task_dir / "research-state.json")
                status["references_actual"] = refs.get("entries")
                status["orphan_sources"] = refs.get("orphan_sources")
            else:
                status["references_actual"] = None
                status["orphan_sources"] = []
        except Exception as e:
            status["rfc0006_status_error"] = type(e).__name__
    return status


def write_closure_status(task_dir: Path, out_path: Path, *, grounding_path: Path | None = None,
                         attestation_path: Path | None = None) -> dict:
    status = build_closure_status(task_dir, grounding_path=grounding_path, attestation_path=attestation_path)
    _write_json(out_path, status)
    return status


def check_closure_status(task_dir: Path, status_path: Path) -> dict:
    errors: list[str] = []
    if not status_path.is_file():
        return {"ok": False, "errors": ["STATUS_MISSING"]}
    status = _load_json(status_path)
    if status.get("schema") != SCHEMA_STATUS:
        errors.append("STATUS_SCHEMA_INVALID")
    gp = Path(str(status.get("grounding", {}).get("path") or "")) if isinstance(status.get("grounding"), dict) else None
    ap = Path(str(status.get("attestation", {}).get("path") or "")) if isinstance(status.get("attestation"), dict) else None
    actual = build_closure_status(task_dir, grounding_path=gp if gp and gp.is_file() else None,
                                  attestation_path=ap if ap and ap.is_file() else None)
    for k in ("final_audit_sha256", "final_audit_round", "redteam_verdict", "redteam_findings",
              "findings_total", "findings_open", "blocking_open", "open_editorial",
              "findings_ledger_sha256", "findings_check_ok", "ledger_rounds"):
        if status.get(k) != actual.get(k):
            errors.append(f"STATUS_MISMATCH:{k}:{status.get(k)}!={actual.get(k)}")
    if actual.get("grounding") and status.get("grounding"):
        for k in ("sha256", "hard_pass", "strict_pass", "snippet_level_citation_count", "unreviewed_citation_count"):
            if status["grounding"].get(k) != actual["grounding"].get(k):
                errors.append(f"STATUS_MISMATCH:grounding.{k}")
    if actual.get("attestation") and status.get("attestation"):
        if status["attestation"].get("sha256") != actual["attestation"].get("sha256"):
            errors.append("STATUS_MISMATCH:attestation.sha256")
    for k in ("reviewer_instances", "audit_rounds", "continuation_rounds", "lead_modified_audits", "post_review_edits", "managed_manuscript_ready", "grounding_bound", "closure_ok", "references_actual", "orphan_sources"):
        if actual.get(k) is not None and status.get(k) != actual.get(k):
            errors.append(f"STATUS_MISMATCH:{k}")
    return {"ok": not errors, "errors": errors, "status": actual}


def check_closure_delivery(task_dir: Path, audit_path: Path, attestation_path: Path,
                           grounding_path: Path, result_path: Path, grade: str = "bounded") -> dict:
    if grade not in {"bounded", "full"}:
        raise ValueError("INVALID_GRADE")
    errors: list[str] = []
    audit = _load_json(audit_path) if audit_path.is_file() else {}
    red = validate_audit(audit, audit_path=audit_path, task_dir=task_dir, ignore_settled_findings_ledger=True)
    att = check_closure_attestation(task_dir, attestation_path)
    gr = check_grounding_delivery(grounding_path, grade)
    mr = check_manuscript_delivery(result_path, grade)
    rfc_errors = _rfc0005_audit_checks(task_dir, audit_path, audit) if audit_path.is_file() else []
    errors.extend(f"RFC0005:{e}" for e in rfc_errors)
    for tag, r in (("redteam", red), ("closure", att), ("grounding", gr), ("manuscript", mr)):
        if not r.get("ok"):
            errors.extend(f"{tag.upper()}:{e}" for e in (r.get("errors") or ["FAILED"]))
    if red.get("verdict") != "pass":
        errors.append("REDTEAM_VERDICT_NOT_PASS")
    if grade == "full":
        if gr.get("strict_pass") is not True:
            errors.append("FULL_DELIVERY_REQUIRES_STRICT_PASS")
    if grade == "bounded":
        if gr.get("hard_pass") is not True:
            errors.append("BOUNDED_DELIVERY_REQUIRES_HARD_PASS")
    return {"ok": not errors, "errors": errors, "grade": grade,
            "red_team_verdict": red.get("verdict"),
            "grounding_hard_pass": gr.get("hard_pass"), "grounding_strict_pass": gr.get("strict_pass"),
            "snippet_level_citation_count": gr.get("snippet_level_citation_count"),
            "unreviewed_citation_count": gr.get("unreviewed_citation_count"),
            "findings_check_ok": att.get("ok"), "closed_findings": att.get("closed_findings") or [],
            "redteam_errors": red.get("errors") or [], "closure_errors": att.get("errors") or [],
            "grounding_errors": gr.get("errors") or [], "manuscript_errors": mr.get("errors") or [],
            "rfc0005_errors": rfc_errors}


# ---------------------------------------------------------------------------
# P0.7 findings ledger
# ---------------------------------------------------------------------------

def _findings_path(task_dir: Path) -> Path:
    return task_dir / "findings-ledger.json"


def _load_findings(task_dir: Path, create: bool = False) -> dict:
    p = _findings_path(task_dir)
    if p.is_file():
        return _load_json(p)
    if create:
        return {"schema": SCHEMA_FINDINGS, "revision": 0, "created_at": _now(), "rounds": [],
                "findings": [], "updates": []}
    raise FileNotFoundError(str(p))


def _apply_audit_to_findings(task_dir: Path, audit: dict, round_id: str | None = None, create: bool = False) -> dict:
    ledger = _load_findings(task_dir, create=create)
    round_id = str(round_id or audit.get("round") or "R?")
    if round_id not in ledger.setdefault("rounds", []):
        ledger["rounds"].append(round_id)
    existing = {f["id"]: f for f in ledger.get("findings", [])}
    added = 0
    for f in audit.get("findings") or []:
        if f.get("severity") == "VERIFIED":
            continue
        fid = str(f["id"])
        if fid in existing:
            existing[fid]["last_seen_round"] = round_id
            existing[fid]["last_seen_snapshot"] = {k: f.get(k) for k in ("severity", "where", "problem")}
            continue
        rec = {"id": fid, "severity": f.get("severity"), "where": f.get("where"),
               "problem": f.get("problem"), "evidence": f.get("evidence"), "fix_needed": f.get("fix_needed"),
               "status": "open", "first_seen_round": round_id, "last_seen_round": round_id,
               "changed_files": [], "verification_receipt": None, "auditor_confirmation": None}
        ledger.setdefault("findings", []).append(rec)
        existing[fid] = rec
        added += 1
    ledger["revision"] = int(ledger.get("revision") or 0) + 1
    ledger["updated_at"] = _now()
    ledger.setdefault("updates", []).append({"round": round_id, "added": added})
    return ledger


def close_finding(task_dir: Path, finding_id: str, round_id: str, receipt: Path | None,
                  changed: list[Path], auditor_confirmed: bool = False, refutation: str | None = None,
                  confirmation_audit: Path | None = None) -> dict:
    ledger = _load_findings(task_dir)
    rec = next((f for f in ledger.get("findings", []) if f.get("id") == finding_id), None)
    if rec is None:
        raise ValueError("FINDING_NOT_FOUND")
    if rec.get("status") == "closed":
        raise ValueError("FINDING_ALREADY_CLOSED")
    if confirmation_audit is None:
        raise ValueError("AUDITOR_CONFIRMATION_AUDIT_REQUIRED_NOT_BOOL")
    if not confirmation_audit.is_file():
        raise ValueError("CONFIRMATION_AUDIT_MISSING")
    ca = _load_json(confirmation_audit)
    if ca.get("verdict") != "pass":
        raise ValueError("CONFIRMATION_AUDIT_NOT_PASS")
    # The final audit must explicitly resolve THIS finding id; a pass verdict alone is not enough.
    resolved = []
    for f in ca.get("findings") or []:
        if isinstance(f, dict) and str(f.get("id")) == str(finding_id):
            resolved.append(f)
    explicit = ca.get("resolves") or ca.get("confirmed_findings") or {}
    if isinstance(explicit, dict):
        ok_explicit = str(finding_id) in explicit or str(explicit.get(finding_id) or "") in ("confirmed", "resolved", "verified")
    elif isinstance(explicit, list):
        ok_explicit = str(finding_id) in [str(x) for x in explicit]
    else:
        ok_explicit = False
    if not ok_explicit and not any(str(f.get("status") or "").lower() in ("confirmed", "resolved", "verified") for f in resolved):
        raise ValueError("FINDING_NOT_CONFIRMED_BY_AUDIT")
    changed = [Path(x) for x in changed]
    if receipt is None or not receipt.is_file():
        raise ValueError("VERIFICATION_RECEIPT_MISSING")
    if len(changed) < 1 and not (refutation and refutation.strip()):
        raise ValueError("CLOSURE_NEEDS_CHANGED_FILE_OR_REFUTATION")
    if auditor_confirmed:
        raise ValueError("AUDITOR_CONFIRMATION_BOOL_FORBIDDEN")
    for p in changed:
        if not p.is_file():
            raise ValueError(f"CHANGED_FILE_MISSING:{p}")
    closure = {"closed_round": str(round_id), "closed_at": _now(),
               "receipt": str(receipt.resolve()), "receipt_sha256": sha256_file(receipt),
               "changed_files": [{"path": str(p.resolve()), "sha256": sha256_file(p)} for p in changed],
               "auditor_confirmed": True, "confirmation_audit": str(confirmation_audit.resolve()), "confirmation_audit_sha256": sha256_file(confirmation_audit), "refutation": (refutation or "").strip() or None}
    rec["status"] = "closed"
    rec["verification_receipt"] = closure["receipt"]
    rec["auditor_confirmation"] = {"confirmed": True, "round": str(round_id), "audit": str(confirmation_audit.resolve()), "audit_sha256": sha256_file(confirmation_audit)}
    rec["closure"] = closure
    if str(round_id) not in ledger.setdefault("rounds", []):
        ledger["rounds"].append(str(round_id))
    ledger["revision"] = int(ledger.get("revision") or 0) + 1
    ledger["updated_at"] = _now()
    ledger.setdefault("updates", []).append({"round": str(round_id), "closed": finding_id})
    return ledger


def check_findings(task_dir: Path) -> dict:
    ledger = _load_findings(task_dir)
    errors: list[str] = []
    # RFC-0002: every audit round/finding must be ingested, not just what the ledger remembers.
    ingested = {str(f.get("id")) for f in ledger.get("findings", [])}
    rounds = {str(r) for r in ledger.get("rounds", [])}
    for ap in sorted(task_dir.glob("red-team-audit-r*.json")):
        try:
            aud = _load_json(ap)
        except Exception:
            errors.append(f"AUDIT_UNREADABLE:{ap.name}")
            continue
        rid = str(aud.get("round") or "")
        if rid not in rounds:
            errors.append(f"AUDIT_NOT_INGESTED:{ap.name}:{rid or '?'}")
        for f in aud.get("findings") or []:
            if not isinstance(f, dict) or f.get("severity") == "VERIFIED":
                continue
            fid = str(f.get("id") or "")
            if fid and fid not in ingested:
                errors.append(f"FINDING_MISSING_FROM_LEDGER:{ap.name}:{fid}")
    open_blocking, open_editorial, closed = [], [], []
    for f in ledger.get("findings", []):
        if f.get("status") == "closed":
            closed.append(f.get("id"))
            c = f.get("closure") or {}
            if c.get("auditor_confirmed") is not True:
                errors.append(f"CLOSED_WITHOUT_AUDITOR_CONFIRMATION:{f.get('id')}")
            rp = Path(c.get("receipt") or "")
            if not rp.is_file():
                errors.append(f"CLOSURE_RECEIPT_MISSING:{f.get('id')}")
            elif sha256_file(rp) != c.get("receipt_sha256"):
                errors.append(f"CLOSURE_RECEIPT_CHANGED:{f.get('id')}")
            if not c.get("changed_files") and not c.get("refutation"):
                errors.append(f"CLOSURE_WITHOUT_ARTIFACT:{f.get('id')}")
            for item in c.get("changed_files") or []:
                p = Path(item.get("path") or "")
                if not p.is_file() or sha256_file(p) != item.get("sha256"):
                    errors.append(f"CLOSURE_ARTIFACT_CHANGED:{f.get('id')}")
        elif f.get("severity") == "EDITORIAL":
            open_editorial.append(f.get("id"))
        else:
            open_blocking.append(f.get("id"))
    return {"ok": not errors and not open_blocking, "errors": errors, "open_blocking": open_blocking,
            "open_editorial": open_editorial, "closed": closed, "revision": ledger.get("revision")}


# ---------------------------------------------------------------------------
# P0.6 subagent lifecycle / quota state
# ---------------------------------------------------------------------------

def _load_agent(path: Path) -> dict:
    if path.is_file():
        return _load_json(path)
    return {"schema": SCHEMA_AGENT, "revision": 0, "tasks": {}, "updated_at": _now()}


def agent_start(path: Path, task_id: str, round_id: str) -> dict:
    ledger = _load_agent(path)
    tasks = ledger.setdefault("tasks", {})
    if task_id in tasks and tasks[task_id].get("status") == "running":
        raise ValueError("AGENT_ALREADY_RUNNING")
    running = [k for k, v in tasks.items() if v.get("status") == "running"]
    if running:
        raise ValueError("ANOTHER_TASK_RUNNING:" + ",".join(running))
    tasks[task_id] = {"task_id": task_id, "round": str(round_id), "status": "running",
                      "started_at": _now(), "finished_at": None, "infra_blocked": False}
    ledger["revision"] = int(ledger.get("revision") or 0) + 1
    ledger["updated_at"] = _now()
    _write_json(path, ledger)
    return ledger


def agent_finish(path: Path, task_id: str, status: str, note: str = "") -> dict:
    if status not in {"completed", "failed", "quota_blocked", "aborted"}:
        raise ValueError("INVALID_AGENT_STATUS")
    ledger = _load_agent(path)
    rec = ledger.setdefault("tasks", {}).get(task_id)
    if rec is None:
        raise ValueError("AGENT_TASK_NOT_FOUND")
    if rec.get("status") != "running":
        raise ValueError("AGENT_TASK_NOT_RUNNING")
    rec["status"] = status
    rec["finished_at"] = _now()
    rec["note"] = note
    rec["infra_blocked"] = status == "quota_blocked"
    ledger["revision"] = int(ledger.get("revision") or 0) + 1
    ledger["updated_at"] = _now()
    _write_json(path, ledger)
    return ledger


# ---------------------------------------------------------------------------
# P1.2 time/tier/claims integrity
# ---------------------------------------------------------------------------

def check_ledger(task_dir: Path) -> dict:
    state_path = task_dir / "research-state.json"
    errors: list[str] = []
    warnings: list[str] = []
    if not state_path.is_file():
        return {"ok": False, "errors": ["STATE_MISSING"], "warnings": []}
    state = _load_json(state_path)
    task = state.get("task") or {}
    as_of = _parse_date(task.get("as_of"))
    if not as_of:
        errors.append("AS_OF_MISSING")
    sources = state.get("sources") or []
    for s in sources:
        sid = s.get("id")
        rt_raw = s.get("retrieved_at")
        rt = _parse_date(rt_raw)
        if rt_raw and not rt:
            errors.append(f"RETRIEVED_AT_UNPARSEABLE:{sid}:{rt_raw}")
        if as_of and rt and rt > as_of:
            errors.append(f"TIMESTAMP_AFTER_AS_OF:{sid}:{rt_raw}>{task.get('as_of')}")
        lp = s.get("local_path") or s.get("path")
        if rt and lp:
            p = Path(lp)
            if not p.is_absolute():
                p = task_dir / p
            if p.is_file():
                mdate = _dt.datetime.fromtimestamp(p.stat().st_mtime).date()
                if mdate > rt:
                    errors.append(f"RECEIPT_MTIME_AFTER_RETRIEVED_AT:{sid}:{mdate}>{rt}")
        via = str(s.get("via") or s.get("source") or "").lower()
        tier = str(s.get("tier") or "")
        if tier == "native_platform" and any(x in via for x in ("yahoo", "360", "bing", "index", "so360")):
            errors.append(f"INDEX_TIER_MISLABEL:{sid}:{via}")
        if s.get("access") == "opened" and any(x in via for x in ("yahoo", "360", "bing", "index", "so360")):
            if tier == "native_platform":
                errors.append(f"INDEX_TIER_MISLABEL:{sid}:opened-index")
    # Claims should not merely mirror a source title + supports string.
    for c in state.get("claims") or []:
        cid = c.get("id")
        text = str(c.get("text") or "")
        ev = c.get("evidence") or []
        for e in ev:
            if not isinstance(e, dict):
                continue
            sid = e.get("source_id")
            src = next((s for s in sources if s.get("id") == sid), None)
            if src and text and src.get("title") and text.startswith(str(src["title"]) + "："):
                warnings.append(f"GENERIC_SOURCE_CLAIM:{cid}:{sid}")
                break
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "as_of": task.get("as_of"), "sources": len(sources), "claims": len(state.get("claims") or [])}


# ---------------------------------------------------------------------------
# P1.3 grounding / exemptions
# ---------------------------------------------------------------------------

def check_grounding_delivery(grounding_path: Path, grade: str) -> dict:
    errors: list[str] = []
    if grade not in {"full", "bounded", "partial"}:
        raise ValueError("INVALID_GRADE")
    if not grounding_path.is_file():
        return {"ok": False, "errors": ["GROUNDING_MISSING"], "grade": grade}
    j = _load_json(grounding_path)
    s = j.get("summary") if isinstance(j.get("summary"), dict) else j
    hard = s.get("hard_pass")
    strict = s.get("strict_pass")
    snippets = int(s.get("snippet_level_citation_count") or 0)
    unreviewed = int(s.get("unreviewed_citation_count") or 0)
    if hard is not True:
        errors.append("GROUNDING_HARD_PASS_FALSE")
    if grade == "full":
        if strict is not True:
            errors.append("FULL_DELIVERY_REQUIRES_STRICT_PASS")
        if snippets or unreviewed:
            errors.append("FULL_DELIVERY_HAS_SNIPPET_OR_UNREVIEWED")
    return {"ok": not errors, "errors": errors, "grade": grade, "hard_pass": hard,
            "strict_pass": strict, "snippet_level_citation_count": snippets,
            "unreviewed_citation_count": unreviewed}


def check_exemptions(task_dir: Path) -> dict:
    errors: list[str] = []
    build = task_dir / "build.json"
    applied = False
    if build.is_file():
        b = _load_json(build)
        applied = bool(b.get("apply_exemptions"))
    if not applied:
        return {"ok": True, "errors": [], "apply_exemptions": False, "manifest": None}
    manifest = task_dir / "receipts" / "exemptions-manifest.json"
    if not manifest.is_file():
        return {"ok": False, "errors": ["EXEMPTIONS_MANIFEST_MISSING"], "apply_exemptions": True, "manifest": str(manifest)}
    try:
        data = _load_json(manifest)
        items = data.get("exemptions") if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            errors.append("EXEMPTIONS_MANIFEST_EMPTY")
        else:
            for i, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append(f"EXEMPTION_NOT_OBJECT:{i}")
                    continue
                for key in ("quote", "reason", "reviewer", "round"):
                    if not str(item.get(key) or "").strip():
                        errors.append(f"EXEMPTION_FIELD_MISSING:{i}:{key}")
    except Exception as exc:
        errors.append(f"EXEMPTIONS_MANIFEST_INVALID:{exc}")
    return {"ok": not errors, "errors": errors, "apply_exemptions": True, "manifest": str(manifest)}


def check_manuscript_delivery(result_path: Path, grade: str) -> dict:
    """Full delivery requires target_met; bounded/partial may be below target."""
    errors: list[str] = []
    if grade not in {"full", "bounded", "partial"}:
        raise ValueError("INVALID_GRADE")
    if not result_path.is_file():
        return {"ok": False, "errors": ["RESULT_MISSING"], "grade": grade}
    j = _load_json(result_path)
    target_met = bool((j.get("length") or {}).get("target_met"))
    status = j.get("status")
    if grade == "full":
        if not target_met:
            errors.append("FULL_DELIVERY_REQUIRES_TARGET_MET")
        if status != "assembled_full":
            errors.append("FULL_DELIVERY_REQUIRES_ASSEMBLED_FULL")
        if j.get("partial_reason"):
            errors.append("FULL_DELIVERY_HAS_PARTIAL_REASON")
    return {"ok": not errors, "errors": errors, "grade": grade, "target_met": target_met,
            "status": status, "actual": (j.get("length") or {}).get("actual"),
            "target": (j.get("length") or {}).get("target")}


def check_quotes(state_path: Path) -> dict:
    """Check that explicit evidence quotes exist in their local archived sources.

    This is intentionally conservative: sources without a local_path are
    reported as skipped (not silently passed as verified); HTML is searched
    after simple whitespace/tag collapse.  It complements, not replaces, the
    red-team semantic entailment review.
    """
    import re as _re
    errors: list[str] = []
    warnings: list[str] = []
    if not state_path.is_file():
        return {"ok": False, "errors": ["STATE_MISSING"], "warnings": []}
    state = _load_json(state_path)
    sources = {s.get("id"): s for s in state.get("sources") or [] if isinstance(s, dict)}
    checked = 0
    for c in state.get("claims") or []:
        cid = c.get("id")
        for e in c.get("evidence") or []:
            if not isinstance(e, dict):
                continue
            quote = e.get("quote") or e.get("excerpt")
            if not quote:
                continue
            sid = e.get("source_id")
            src = sources.get(sid)
            if not src:
                errors.append(f"QUOTE_SOURCE_MISSING:{cid}:{sid}")
                continue
            lp = src.get("local_path") or src.get("path")
            if not lp:
                warnings.append(f"QUOTE_SOURCE_NOT_LOCAL:{cid}:{sid}")
                continue
            p = Path(lp)
            if not p.is_absolute():
                p = state_path.parent / p
            if not p.is_file():
                warnings.append(f"QUOTE_SOURCE_FILE_MISSING:{cid}:{sid}")
                continue
            try:
                raw = p.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                errors.append(f"QUOTE_SOURCE_UNREADABLE:{cid}:{sid}")
                continue
            def _norm(x: str) -> str:
                x = _re.sub(r"<[^>]+>", " ", x).replace("\u00a0", " ")
                return " ".join(x.split())
            checked += 1
            if _norm(str(quote)) not in _norm(raw):
                errors.append(f"QUOTE_NOT_FOUND:{cid}:{sid}")
    claims_present = any(isinstance(c, dict) and str(c.get("kind") or "") in ("fact", "claim", "numeric") for c in state.get("claims") or [])
    if claims_present and checked == 0:
        errors.append("NO_QUOTES_CHECKED")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "quotes_checked": checked,
            "quote_coverage": "full" if checked > 0 and not errors else ("partial" if checked > 0 else "none")}


def check_role_prompt(text: str, role: str) -> dict:
    errors: list[str] = []
    if role == "research":
        forbidden = ("派红队", "派一个全新的独立红队", "派一个独立的红队", "直到 pass", "直到pass")
        for term in forbidden:
            if term in text:
                errors.append("RESEARCH_WORKER_MAY_NOT:" + term)
    elif role == "redteam":
        forbidden = ("上一轮 finding", "上一轮修复", "重点复核", "请只核", "不吹毛求疵", "高效收束")
        for term in forbidden:
            if term in text:
                errors.append("REDTEAM_PROMPT_NOT_BLIND:" + term)
        if "是否" in text:
            errors.append("REDTEAM_PROMPT_CONTAINS_LEADING_WHETHER")
    else:
        errors.append("ROLE_MUST_BE_research_or_redteam")
    return {"ok": not errors, "errors": errors, "role": role}


def classify_local_error(message: str) -> str:
    low = str(message or "").lower()
    if "unicodeencodeerror" in low or "unicodedecodeerror" in low or "gbk" in low and "codec" in low:
        return "LOCAL_ENCODING_ERROR"
    if "unicodeerror" in low:
        return "LOCAL_ENCODING_ERROR"
    return "OTHER"


# ---------------------------------------------------------------------------
# P2.1 negative claims
# ---------------------------------------------------------------------------

def check_negative_claims(state_path: Path) -> dict:
    errors: list[str] = []
    if not state_path.is_file():
        return {"ok": False, "errors": ["STATE_MISSING"]}
    state = _load_json(state_path)
    ncs = list(state.get("negative_claims") or [])
    for c in state.get("claims") or []:
        if str(c.get("kind") or "").lower() in {"negative", "negative_claim"}:
            ncs.append(c)
    for i, nc in enumerate(ncs):
        cid = nc.get("id") or f"negative-{i}"
        qm = nc.get("query_matrix")
        if not isinstance(qm, list) or not qm:
            errors.append(f"NEGATIVE_QUERY_MATRIX_MISSING:{cid}")
            continue
        for j, row in enumerate(qm):
            if not isinstance(row, dict):
                errors.append(f"NEGATIVE_QUERY_ROW_INVALID:{cid}:{j}")
                continue
            for key in ("query", "platform", "date", "returned", "via"):
                if key not in row:
                    errors.append(f"NEGATIVE_QUERY_FIELD_MISSING:{cid}:{j}:{key}")
    return {"ok": not errors, "errors": errors, "negative_claims": len(ncs)}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args_in = list(sys.argv[1:] if argv is None else argv)
    # drl.py redteam check ... -> redteam-check ...
    if args_in and args_in[0] == "redteam" and len(args_in) >= 2:
        args_in = ["redteam-" + args_in[1], *args_in[2:]]
    if args_in and args_in[0] == "findings" and len(args_in) >= 2:
        args_in = ["findings-" + args_in[1], *args_in[2:]]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("reread")
    r.add_argument("--skill", default=str(DEFAULT_SKILL))
    r.add_argument("--roles", default=str(DEFAULT_ROLES))
    r.add_argument("--round", default="R0")
    r.add_argument("--out", required=True)
    rc = sub.add_parser("reread-check")
    rc.add_argument("--receipt", required=True)
    rc.add_argument("--skill", default=None)

    validate = sub.add_parser('redteam-prompt-validate')
    validate.add_argument('--prompt', required=True, type=Path)
    validate.add_argument('--audit', type=Path)
    rp = sub.add_parser("redteam-prompt")
    rp.add_argument("--round", default="R1")
    rp.add_argument("--question", required=True)
    rp.add_argument("--article", required=True)
    rp.add_argument("--receipts", required=True)
    rp.add_argument("--schema", default=str(ROOT / "docs" / "adapter-audit" / "redteam-audit-v2.schema.json"))
    rp.add_argument("--output", required=True)
    rp.add_argument("--out")

    rcheck = sub.add_parser("redteam-check")
    rcheck.add_argument("audit")
    rcheck.add_argument("--task-dir")
    rcheck.add_argument("--manuscript")
    rcheck.add_argument("--ledger")
    rcheck.add_argument("--evidence-pack")

    fi = sub.add_parser("findings-init")
    fi.add_argument("--task-dir", required=True)
    fi.add_argument("--audit", required=True)
    fi.add_argument("--round")
    fa = sub.add_parser("findings-apply-audit")
    fa.add_argument("--task-dir", required=True)
    fa.add_argument("--audit", required=True)
    fa.add_argument("--round")
    fc = sub.add_parser("findings-close")
    fc.add_argument("--task-dir", required=True)
    fc.add_argument("--id", required=True)
    fc.add_argument("--round", required=True)
    fc.add_argument("--receipt")
    fc.add_argument("--changed", action="append", default=[])
    fc.add_argument("--confirmation-audit")
    fc.add_argument("--auditor-confirmed", action="store_true", help="legacy bool is rejected; use --confirmation-audit")
    fc.add_argument("--refutation")
    fcheck = sub.add_parser("findings-check")
    fcheck.add_argument("--task-dir", required=True)
    ca = sub.add_parser("closure-attest")
    ca.add_argument("--task-dir", required=True)
    ca.add_argument("--audit", required=True)
    ca.add_argument("--out", default="closure-attestation.json")
    cc = sub.add_parser("closure-check")
    cc.add_argument("--task-dir", required=True)
    cc.add_argument("--attestation", default="closure-attestation.json")
    sg = sub.add_parser("status-gen")
    sg.add_argument("--task-dir", required=True)
    sg.add_argument("--out", required=True)
    sg.add_argument("--grounding")
    sg.add_argument("--attestation")
    sc = sub.add_parser("status-check")
    sc.add_argument("--task-dir", required=True)
    sc.add_argument("--file", required=True)
    cd = sub.add_parser("closure-delivery")
    cd.add_argument("--task-dir", required=True)
    cd.add_argument("--audit", required=True)
    cd.add_argument("--attestation", required=True)
    cd.add_argument("--grounding", required=True)
    cd.add_argument("--result", required=True)
    cd.add_argument("--grade", default="bounded")

    ag = sub.add_parser("agent")
    ags = ag.add_subparsers(dest="agent_command", required=True)
    a_start = ags.add_parser("start")
    a_start.add_argument("--ledger", required=True)
    a_start.add_argument("--task-id", required=True)
    a_start.add_argument("--round", required=True)
    a_finish = ags.add_parser("finish")
    a_finish.add_argument("--ledger", required=True)
    a_finish.add_argument("--task-id", required=True)
    a_finish.add_argument("--status", required=True,
                          choices=("completed", "failed", "quota_blocked", "aborted"))
    a_finish.add_argument("--note", default="")
    a_status = ags.add_parser("status")
    a_status.add_argument("--ledger", required=True)

    lc = sub.add_parser("ledger-check")
    lc.add_argument("--task-dir", required=True)
    gd = sub.add_parser("grounding-delivery")
    gd.add_argument("--grounding", required=True)
    gd.add_argument("--grade", choices=("full", "bounded", "partial"), required=True)
    ec = sub.add_parser("exemptions-check")
    ec.add_argument("--task-dir", required=True)
    md = sub.add_parser("manuscript-delivery")
    md.add_argument("--result", required=True)
    md.add_argument("--grade", choices=("full", "bounded", "partial"), required=True)
    nc = sub.add_parser("negative-check")
    nc.add_argument("--state", required=True)
    ccap = sub.add_parser("capability-check")
    ccap.add_argument("--text", required=True)
    ccap.add_argument("--state", required=True)
    err = sub.add_parser("error-classify")
    err.add_argument("--message", required=True)
    qc = sub.add_parser("quote-check")
    qc.add_argument("--state", required=True)
    rc = sub.add_parser("role-check")
    rc.add_argument("--role", choices=("research", "redteam"), required=True)
    rc.add_argument("--text", required=True)

    ns = parser.parse_args(args_in)
    try:
        if ns.command == "reread":
            receipt = make_reread_receipt(Path(ns.skill), Path(ns.roles) if ns.roles else None, ns.round)
            _write_json(Path(ns.out), receipt)
            _print({"ok": True, "receipt": str(Path(ns.out).resolve()), **receipt})
            return 0
        if ns.command == "reread-check":
            res = check_reread_receipt(Path(ns.receipt), Path(ns.skill) if ns.skill else None)
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == 'redteam-prompt-validate':
            result = validate_host_prompt(ns.prompt, ns.audit)
            _print(result)
            return 0 if result['ok'] else 1
        if ns.command == "redteam-prompt":
            text = build_redteam_prompt(ns.question, Path(ns.article), Path(ns.receipts),
                                        Path(ns.schema), Path(ns.output), ns.round)
            if ns.out:
                Path(ns.out).write_text(text, encoding="utf-8")
            else:
                print(text)
            _print({"ok": True, "out": ns.out, "bytes": len(text.encode("utf-8"))})
            return 0
        if ns.command == "redteam-check":
            audit_path = Path(ns.audit)
            res = validate_audit(_load_json(audit_path), audit_path=audit_path,
                                 task_dir=Path(ns.task_dir) if ns.task_dir else None,
                                 manuscript_path=Path(ns.manuscript) if ns.manuscript else None,
                                 ledger_path=Path(ns.ledger) if ns.ledger else None,
                                 evidence_pack_path=Path(ns.evidence_pack) if ns.evidence_pack else None)
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "findings-init":
            task_dir = Path(ns.task_dir)
            audit = _load_json(Path(ns.audit))
            ledger = _apply_audit_to_findings(task_dir, audit, ns.round, create=True)
            _write_json(_findings_path(task_dir), ledger)
            _print({"ok": True, "path": str(_findings_path(task_dir)), "findings": len(ledger["findings"])})
            return 0
        if ns.command == "findings-apply-audit":
            task_dir = Path(ns.task_dir)
            audit = _load_json(Path(ns.audit))
            ledger = _apply_audit_to_findings(task_dir, audit, ns.round, create=False)
            _write_json(_findings_path(task_dir), ledger)
            _print({"ok": True, "path": str(_findings_path(task_dir)), "findings": len(ledger["findings"])})
            return 0
        if ns.command == "findings-close":
            ledger = close_finding(Path(ns.task_dir), ns.id, ns.round,
                                   Path(ns.receipt) if ns.receipt else None,
                                   [Path(x) for x in ns.changed], bool(ns.auditor_confirmed), ns.refutation,
                                   Path(ns.confirmation_audit) if ns.confirmation_audit else None)
            _write_json(_findings_path(Path(ns.task_dir)), ledger)
            _print({"ok": True, "id": ns.id, "status": "closed"})
            return 0
        if ns.command == "findings-check":
            res = check_findings(Path(ns.task_dir))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "closure-attest":
            try:
                res = attest_closure(Path(ns.task_dir), Path(ns.audit), Path(ns.out))
            except ValueError as exc:
                _print({"ok": False, "error": str(exc)})
                return 1
            _print({"ok": True, "attestation": str(Path(ns.out).resolve()), "composite_sha256": res["composite_sha256"]})
            return 0
        if ns.command == "closure-check":
            res = check_closure_attestation(Path(ns.task_dir), Path(ns.attestation))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "status-gen":
            res = write_closure_status(Path(ns.task_dir), Path(ns.out),
                                       grounding_path=Path(ns.grounding) if ns.grounding else None,
                                       attestation_path=Path(ns.attestation) if ns.attestation else None)
            _print({"ok": True, "path": str(Path(ns.out).resolve()), "status": res})
            return 0
        if ns.command == "status-check":
            res = check_closure_status(Path(ns.task_dir), Path(ns.file))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "closure-delivery":
            try:
                res = check_closure_delivery(Path(ns.task_dir), Path(ns.audit), Path(ns.attestation),
                                             Path(ns.grounding), Path(ns.result), ns.grade)
            except Exception as exc:
                res = {"ok": False, "errors": [str(exc)]}
            _print(res)
            return 0 if res.get("ok") else 1
        if ns.command == "agent":
            path = Path(ns.ledger)
            if ns.agent_command == "start":
                ledger = agent_start(path, ns.task_id, ns.round)
                _write_json(path, ledger)
                _print({"ok": True, "task": ledger["tasks"][ns.task_id]})
            elif ns.agent_command == "finish":
                ledger = agent_finish(path, ns.task_id, ns.status, ns.note)
                _write_json(path, ledger)
                _print({"ok": True, "task": ledger["tasks"][ns.task_id]})
            else:
                _print(_load_agent(path))
            return 0
        if ns.command == "ledger-check":
            res = check_ledger(Path(ns.task_dir))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "grounding-delivery":
            res = check_grounding_delivery(Path(ns.grounding), ns.grade)
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "exemptions-check":
            res = check_exemptions(Path(ns.task_dir))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "manuscript-delivery":
            res = check_manuscript_delivery(Path(ns.result), ns.grade)
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "negative-check":
            res = check_negative_claims(Path(ns.state))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "capability-check":
            text = Path(ns.text).read_text(encoding="utf-8-sig")
            st = _load_json(Path(ns.state))
            probes = st.get("capability_probe_receipts") or []
            abs_terms = ("只能", "唯一", "必须登录", "只能登录", "无法匿名", "不能匿名", "不支持匿名")
            matched = [x for x in abs_terms if x in text]
            if matched and not probes:
                res = {"ok": False, "errors": ["CAPABILITY_PROBE_RECEIPTS_MISSING:" + ",".join(matched)], "probes": 0}
            else:
                res = {"ok": True, "errors": [], "probes": len(probes), "matched_terms": matched}
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "error-classify":
            _print({"ok": True, "error_kind": classify_local_error(ns.message)})
            return 0
        if ns.command == "quote-check":
            res = check_quotes(Path(ns.state))
            _print(res)
            return 0 if res["ok"] else 1
        if ns.command == "role-check":
            text = Path(ns.text).read_text(encoding="utf-8-sig") if Path(ns.text).is_file() else ns.text
            res = check_role_prompt(text, ns.role)
            _print(res)
            return 0 if res["ok"] else 1
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        _print({"ok": False, "error": str(exc)})
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
