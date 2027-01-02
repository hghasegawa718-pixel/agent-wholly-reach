"""Round 2 tests: uniform status field + exit-code contract for agents."""
from __future__ import annotations

import os
import pytest
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def _cli_cmd() -> list[str]:
    return [sys.executable, "-m", "agent_wholly_reach.cli"]


def _cli_env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    prev = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(PKG_ROOT) + (os.pathsep + prev if prev else "")
    env.update(extra)
    return env


def test_status_of_boundary_vs_error():
    from agent_wholly_reach.cli import _status_of
    assert _status_of({"ok": False, "error": {"code": "NO_DATA"}}) == "empty"
    assert _status_of({"ok": False, "error": {"code": "LOGIN_REQUIRED"}}) == "empty"
    assert _status_of({"ok": False, "empty": True}) == "empty"
    assert _status_of({"ok": False, "error": {"code": "BAD_INPUT"}}) == "error"
    assert _status_of({"ok": False, "error": f"{'X'}"}) == "error"


def test_status_of_success_not_confused_by_stop_reason():
    """stop_reason on a successful envelope must NOT create a false error."""
    from agent_wholly_reach.cli import _status_of
    assert _status_of({"ok": True, "stop_reason": "ALL_SOURCES_TRIED", "items": [1]}) == "ok"
    assert _status_of({"ok": True, "stop_reason": "BUDGET_EXHAUSTED"}) == "ok"
    assert _status_of({"ok": True, "empty": True}) == "empty"


def test_with_status_injected_on_all_data_commands():
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    # All agent-facing success envelopes route through with_status/emit.
    for marker in ("with_status(envelope)", '"schema": "awr-walls-v1"'):
        assert marker in src, marker
    assert src.count("with_status(") >= 8  # helper + emit + 6 commands + walls


def test_exit_code_constants():
    from agent_wholly_reach.cli import EXIT_OK, EXIT_NO_DATA, EXIT_ERROR
    assert (EXIT_OK, EXIT_NO_DATA, EXIT_ERROR) == (0, 1, 2)


def test_walls_compact_schema():
    """Agent-facing walls view is terse and machine-decidable."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert "awr-walls-compact-v1" in src
    assert '"--compact"' in src
    assert 'getattr(args, "compact"' in src


def test_walls_compact_real_output_is_terse():
    import json
    import subprocess
    env = _cli_env()
    full = subprocess.run([*_cli_cmd(), "walls"], capture_output=True, text=True,
                          encoding="utf-8", timeout=30, env=env).stdout
    compact = subprocess.run([*_cli_cmd(), "walls", "--compact"], capture_output=True,
                             text=True, encoding="utf-8", timeout=30, env=env).stdout
    j = json.loads(compact)
    assert j["status"] == "ok"
    assert j["schema"] == "awr-walls-compact-v1"
    assert len(j["walls"]) == 8
    assert "counts" in j
    assert len(compact) < len(full) * 0.3


def test_cache_hit_field_always_present_in_get_schema():
    """Envelope schema must not change between cache miss and hit."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert 'result["cache_hit"] = False' in src
    assert 'cached["cache_hit"] = True' in src


def test_error_envelopes_carry_status():
    """Even failure envelopes must carry the uniform status field."""
    from agent_wholly_reach.cli import with_status
    assert with_status({"ok": False, "error": "adapter_missing"})["status"] == "error"
    assert with_status({"ok": False, "error": {"code": "BAD_INPUT"}})["status"] == "error"
    assert with_status({"ok": False, "error": {"code": "NO_DATA"}})["status"] == "empty"


def test_all_data_envelopes_self_describe_schema_and_item_kind():
    """Every data command declares its schema and item_kind for agent parsing."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    for schema in ("awr-get-v1", "awr-search-v1", "awr-whois-v1", "awr-email-v1",
                   "awr-domain-v1", "awr-feed-v1", "awr-history-v1",
                   "awr-comments-v1", "awr-walls-v1"):
        assert f'"{schema}"' in src, schema
    assert src.count('"item_kind":') >= 7


def test_error_is_always_a_dict():
    """Agents never have to guess whether error is a string or an object."""
    from agent_wholly_reach.cli import with_status
    out = with_status({"ok": False, "error": "adapter_missing"})
    assert isinstance(out["error"], dict) and out["error"]["code"] == "ADAPTER_MISSING"
    out2 = with_status({"ok": False, "error": {"code": "X"}})
    assert out2["error"] == {"code": "X"}


def test_get_routes_have_uniform_status():
    """Every route row carries `status` so agents read one field across routes."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert '"channel": route.channel, "ok": route_ok, "status": route_status' in src


def test_uniform_result_count_field():
    """All envelopes carry result_count; agents never guess between returned/rows_returned."""
    from agent_wholly_reach.cli import with_status
    assert with_status({"ok": True, "items": [1, 2, 3]})["result_count"] == 3
    assert with_status({"ok": True, "results": [1, 2]})["result_count"] == 2
    assert with_status({"ok": False, "error": {"code": "NO_DATA"}})["result_count"] == 0


def test_agent_contract_doc_exists_and_referenced():
    """The agent-facing envelope contract is documented and linked from SKILL.md."""
    doc = PKG_ROOT / "AGENT_CONTRACT.md"
    assert doc.is_file() and doc.stat().st_size > 800
    txt = doc.read_text(encoding="utf-8")
    for field in ("status", "schema", "item_kind", "result_count", "error", "text_full_file"):
        assert field in txt
    skill = (PKG_ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert "AGENT_CONTRACT.md" in skill


def test_contract_schemas_match_code():
    """AGENT_CONTRACT.md and cli.py declare the same set of schemas (no drift)."""
    import re
    contract = (PKG_ROOT / "AGENT_CONTRACT.md").read_text(encoding="utf-8")
    cli = (PKG_ROOT / "agent_wholly_reach" / "cli.py").read_text(encoding="utf-8")
    doc = set(re.findall(r"`(awr-[a-z-]+-v\d+)`", contract))
    code = set(re.findall(r'"(awr-[a-z-]+-v\d+)"', cli))
    assert doc and code and doc == code


def test_contract_command_is_machine_readable():
    """`contract` gives agents the full envelope contract without reading docs."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert "def _cmd_contract" in src
    assert 'add_parser("contract"' in src
    assert '"awr-contract-v1"' in src


def test_contract_covers_all_data_commands():
    """Every data-facing command (incl. aliases and contract itself) is declared."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    for cmd in ('"read":', '"contract":', '"get-many":', '"get":'):
        assert cmd in src, cmd


def test_walls_platform_filter():
    """Agent can fetch one platform's full boundary without the 5.8KB dump."""
    import json
    import subprocess
    p = subprocess.run([*_cli_cmd(), "walls", "小红书"], capture_output=True,
                       timeout=30, env=_cli_env())
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["status"] == "ok" and len(j["walls"]) == 1
    assert "小红书" in j["walls"][0]["platform"]
    assert j["counts"]["partial"] == 1


def test_channels_compact():
    """channels --compact is terse and schema-tagged for agents."""
    import json
    import subprocess
    env = _cli_env()
    full = subprocess.run([*_cli_cmd(), "channels"], capture_output=True,
                          timeout=30, env=env).stdout
    comp = subprocess.run([*_cli_cmd(), "channels", "--compact"], capture_output=True,
                          timeout=30, env=env).stdout
    j = json.loads(comp.decode("utf-8"))
    assert j["schema"] == "awr-channels-compact-v1" and j["status"] == "ok"
    assert set(j["channels"][0].keys()) == {"name", "level"}
    assert len(comp) < len(full) * 0.3


def test_domain_result_count_reflects_records():
    """domain has no items[] but result_count must still reflect its records."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    # the domain envelope explicitly sets result_count from its records
    assert '"result_count": len(items)' in src
    domain_block = src[src.rindex('"schema": "awr-domain-v1"'):][:300]
    assert '"result_count": len(items)' in domain_block


def test_result_count_fallback_for_count_only_envelopes():
    """Commands without items[] still get a truthful result_count."""
    from agent_wholly_reach.cli import with_status
    assert with_status({"ok": True, "items_returned": 7})["result_count"] == 7
    assert with_status({"ok": True, "rows_returned": 5})["result_count"] == 5
    assert with_status({"ok": True, "unique": 3})["result_count"] == 3
    assert with_status({"ok": True, "items": [1, 2], "returned": 9})["result_count"] == 2


def test_search_items_carry_snippet():
    """Search results expose a bounded abstract so agents can triage without get."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert 'row["snippet"]' in src and "[:400]" in src
    script = _paths.find_script(PKG_ROOT / "scripts", "research_scholar_search.py")
    s = script.read_text(encoding="utf-8")
    assert 'a:summary' in s and 'abstract' in s


def test_search_no_snippet_flag(tmp_path, monkeypatch, capsys):
    """--no-snippet drops the abstract preview without contacting any provider."""
    import json
    from agent_wholly_reach import cli
    receipt = {"items": [{"id": "fixture-1", "source": "local", "title": "Fixture",
                          "authors": ["A"], "abstract": "private abstract", "url": "https://example.invalid/1"}],
               "sources_tried": [{"source": "local", "rows": 1}], "stop_reason": "OK"}
    def fake_spawn(cmd, env, timeout):
        out = Path(cmd[cmd.index("--output-dir") + 1]); out.mkdir(parents=True, exist_ok=True)
        (out / "scholar-search-result.json").write_text(json.dumps(receipt), encoding="utf-8")
        return 0, "", "", False
    monkeypatch.setattr(cli, "_spawn", fake_spawn)
    made = []
    def fake_mkdtemp(*args, **kwargs):
        folder = tmp_path / f"search-out-{len(made)}"
        folder.mkdir()
        made.append(folder)
        return str(folder)
    monkeypatch.setattr(cli.tempfile, "mkdtemp", fake_mkdtemp)
    code = cli.main(["search", "machine learning", "--limit", "2", "--no-snippet", "--no-cache"])
    from io import StringIO
    from contextlib import redirect_stdout
    # cli.emit prints to stdout; parse the synthetic result our fake child produced.
    out = capsys.readouterr().out
    # emit may have been called already; for direct-call path, rerun with captured stdout.
    if not out.strip():
        buf = StringIO()
        with redirect_stdout(buf): code = cli.main(["search", "machine learning", "--limit", "2", "--no-snippet", "--no-cache"])
        out = buf.getvalue()
    doc = json.loads(out)
    assert code == 0 and doc["items"] and all("snippet" not in it for it in doc["items"])
    assert made and all(p.is_relative_to(tmp_path) for p in made)


def test_complete_boundedness_on_all_envelopes():
    """Every envelope marks itself as a bounded (non-exhaustive) sample."""
    from agent_wholly_reach.cli import with_status
    assert with_status({"ok": True, "items": [1]})["complete"] is False
    assert with_status({"ok": True, "complete": True})["complete"] is True
    assert with_status({"ok": False, "error": {"code": "X"}})["complete"] is False


def test_resolve_command_no_fetch():
    """resolve maps URL to platform/channel/routes without network calls."""
    import json
    import subprocess
    p = subprocess.run([*_cli_cmd(), "resolve", "https://www.zhihu.com/question/123"],
                       capture_output=True, timeout=30, env=_cli_env())
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["schema"] == "awr-resolve-v1" and j["ok"] is True
    assert j["platform"] == "zhihu" and j["route_count"] >= 1
    assert j["routes"]


def test_resolve_reports_login_free():
    """resolve flags known login walls so agents decide before fetching."""
    import json
    import subprocess
    env = _cli_env()
    p = subprocess.run([*_cli_cmd(), "resolve", "https://x.com/home"],
                       capture_output=True, timeout=30, env=env)
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["login_free"] is False and j["login_note"] == "LOGIN_REQUIRED"
    p2 = subprocess.run([*_cli_cmd(), "resolve", "https://www.bilibili.com/video/BV1xx"],
                        capture_output=True, timeout=30, env=env)
    j2 = json.loads(p2.stdout.decode("utf-8"))
    assert j2["login_free"] is True


def test_verify_uses_uniform_envelope():
    """verify no longer prints bare JSON — it uses the standard envelope."""
    import json
    import subprocess
    p = subprocess.run([*_cli_cmd(), "verify", "wechat_mp"], capture_output=True,
                       timeout=30, env=_cli_env())
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["schema"] == "awr-verify-v1"
    assert j["status"] in ("ok", "empty", "error")
    assert "result_count" in j and "complete" in j


def test_search_cache_key_includes_no_snippet():
    """--no-snippet and default must not share a cached envelope."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    seg = src[src.index("cache_parts = [args.query"):][:200]
    assert "no_snippet" in seg


def test_drift_report_has_uniform_envelope():
    """drift report uses status/schema like every other command."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert '"schema": "awr-drift-report-v1"' in src
    assert 'file=sys.stderr' in src  # warning must not pollute stdout


def test_check_has_schema():
    """check command carries the uniform schema field."""
    import json
    import subprocess
    p = subprocess.run([*_cli_cmd(), "check", "weibo"], capture_output=True,
                       timeout=60, env=_cli_env())
    j = json.loads(p.stdout.decode("utf-8"))
    assert j["schema"] == "awr-check-v1" and "status" in j


def test_contract_has_no_stale_command_declarations():
    """Every command declared in contract must exist in the CLI (no stale entries)."""
    import json
    import re
    import subprocess
    env = _cli_env()
    h = subprocess.run([*_cli_cmd(), "--help"], capture_output=True,
                       timeout=30, env=env).stdout.decode("utf-8", "replace")
    m = re.search(r"\{([^}]+)\}", h)
    actual = set(x.strip() for x in m.group(1).split(",")) if m else set()
    j = json.loads(subprocess.run([*_cli_cmd(), "contract"], capture_output=True,
                                  timeout=30, env=env).stdout.decode("utf-8"))
    declared = set(j["commands"].keys())
    assert declared - actual == set()  # no stale declarations


def test_all_commands_emit_single_line_json():
    """Every stdout envelope is one JSON line — agents parse line by line."""
    import json
    import subprocess
    env = _cli_env(AWR_NO_CACHE="1")
    cmds = [
        ["version"],
        ["drift"],
        ["walls", "--compact"],
        ["resolve", "https://www.bilibili.com/video/BV1xx"],
    ]
    if os.environ.get("AWR_NETWORK") == "1":
        cmds.append(["search", "ai", "--sources", "wikipedia", "--limit", "1"])
    for args in cmds:
        p = subprocess.run([*_cli_cmd(), *args], capture_output=True, timeout=120, env=env)
        lines = [l for l in p.stdout.decode("utf-8").splitlines() if l.strip()]
        assert len(lines) == 1, f"{args[0]} emitted {len(lines)} lines"
        json.loads(lines[0])  # each single line is valid JSON


def test_result_count_reflects_empty_items_not_unique():
    """When items[] exists (even empty), result_count follows it, not unique."""
    from agent_wholly_reach.cli import with_status
    # --max 0: items truncated to empty but adapter found 3 (unique=3)
    r = with_status({"ok": True, "items": [], "unique": 3, "returned": 3})
    assert r["result_count"] == 0
    # no items key at all -> fall back to count-like field
    assert with_status({"ok": True, "unique": 3})["result_count"] == 3


def test_declared_common_fields_present_on_real_commands():
    """contract's declared common fields actually appear on command outputs."""
    import json
    import subprocess
    env = _cli_env()
    j = json.loads(subprocess.run([*_cli_cmd(), "contract"], capture_output=True,
                                  timeout=30, env=env).stdout.decode("utf-8"))
    declared = set(j["common_fields"].keys())  # fields present on ALL commands
    # commands that always emit (skip run/auth/proxy which are config mutators)
    for args in (["version"], ["channels", "--compact"], ["doctor"], ["walls", "--compact"]):
        out = subprocess.run([*_cli_cmd(), *args], capture_output=True,
                             timeout=60, env=env).stdout.decode("utf-8")
        envp = json.loads(out)
        missing = declared - set(envp)
        assert not missing, f"{args[0]} missing declared fields: {missing}"


def test_conditional_fields_are_truly_conditional():
    """item_kind on data commands, error only on failures — contract claim is honest."""
    import json
    import subprocess
    from agent_wholly_reach.cli import with_status
    env = _cli_env(AWR_NO_CACHE="1")
    # success data envelope: has item_kind, no error
    ok_data = with_status({"ok": True, "schema": "awr-search-v1",
                           "item_kind": "paper", "items": [{"title": "t"}]})
    assert "item_kind" in ok_data and "error" not in ok_data
    if os.environ.get("AWR_NETWORK") == "1":
        j = json.loads(subprocess.run(
            [*_cli_cmd(), "search", "ai", "--sources", "wikipedia", "--limit", "1"],
            capture_output=True, timeout=120, env=env).stdout.decode("utf-8"))
        if j.get("status") == "ok":
            assert "item_kind" in j and "error" not in j
    # diagnostic command: no item_kind, no error when ok
    d = json.loads(subprocess.run([*_cli_cmd(), "doctor"], capture_output=True,
                                  timeout=60, env=env).stdout.decode("utf-8"))
    assert "item_kind" not in d
    # failure command: has error dict
    err = json.loads(subprocess.run([*_cli_cmd(), "quota", "weibo"], capture_output=True,
                                    timeout=30, env=env).stdout.decode("utf-8"))
    assert isinstance(err.get("error"), dict) and err["error"]["code"] == "NEED_POST"


def test_contract_exposes_boundary_codes():
    """Agents can discover all stop_reason boundary codes via contract."""
    import json
    import subprocess
    j = json.loads(subprocess.run([*_cli_cmd(), "contract"], capture_output=True,
                                  timeout=30, env=_cli_env()).stdout.decode("utf-8"))
    codes = set(j.get("boundary_codes", []))
    assert {"NO_DATA", "NOT_FOUND", "LOGIN_REQUIRED", "RATE_LIMITED"} <= codes
    assert len(codes) >= 10


def test_contract_doc_covers_get_envelope_fields():
    """Every get envelope field is documented (no undocumented surprises)."""
    from agent_wholly_reach.cli import with_status
    doc = (PKG_ROOT / "AGENT_CONTRACT.md").read_text(encoding="utf-8")
    # representative envelope with all optional fields
    envp = with_status({"ok": True, "items": [{"id": "x", "text": "y"}],
                        "login_free": True, "stop_reason": None, "stop_hint": "",
                        "content_counts": {}, "documents": [], "output_dir": "/tmp",
                        "cache_hit": False, "budget_seconds": 45, "without_id": 0,
                        "note": "", "body_preview": "", "body_preview_chars": 0,
                        "unique": 1, "returned": 1, "platform": "generic", "url": "u",
                        "empty": False, "routes": [], "schema": "awr-get-v1"})
    for field in envp:
        assert field in doc, f"undocumented field: {field}"


def test_result_count_for_diagnostic_commands():
    """Diagnostic commands with list fields get a truthful result_count."""
    from agent_wholly_reach.cli import with_status
    assert with_status({"ok": True, "checks": [1] * 10})["result_count"] == 10
    assert with_status({"ok": True, "walls": [1] * 8})["result_count"] == 8
    assert with_status({"ok": True, "channels": [1] * 195})["result_count"] == 195


def test_result_count_all_branches():
    """result_count resolution: items > list-fields > int-fields > zero."""
    from agent_wholly_reach.cli import with_status
    # 1) items authoritative even when empty
    assert with_status({"ok": True, "items": [], "unique": 9})["result_count"] == 0
    assert with_status({"ok": True, "items": [1, 2, 3], "unique": 99})["result_count"] == 3
    # 2) no items -> list fields
    assert with_status({"ok": True, "checks": [1, 2]})["result_count"] == 2
    # 3) no items/list -> int fields in priority order
    assert with_status({"ok": True, "items_returned": 4, "unique": 7})["result_count"] == 4
    # 4) explicit override wins
    assert with_status({"ok": True, "items": [1], "result_count": 42})["result_count"] == 42
    # 5) nothing -> zero
    assert with_status({"ok": False, "error": {"code": "X"}})["result_count"] == 0


def test_error_codes_are_upper_snake():
    """All error codes canonicalize to UPPER_SNAKE for one branch vocabulary."""
    from agent_wholly_reach.cli import with_status
    for legacy, canonical in [("need_post", "NEED_POST"),
                              ("no_receipt", "NO_RECEIPT"),
                              ("unknown_platform", "UNKNOWN_PLATFORM"),
                              ("adapter_missing", "ADAPTER_MISSING")]:
        out = with_status({"ok": False, "error": legacy})
        assert out["error"]["code"] == canonical
    # already-upper passes through; unknown mixed-case upper-cases
    assert with_status({"ok": False, "error": {"code": "BAD_INPUT"}})["error"]["code"] == "BAD_INPUT"


def test_contract_exposes_error_codes():
    """Agents can discover all UPPER_SNAKE error codes via contract."""
    import json
    import subprocess
    j = json.loads(subprocess.run([*_cli_cmd(), "contract"], capture_output=True,
                                  timeout=30, env=_cli_env()).stdout.decode("utf-8"))
    codes = j.get("error_codes", [])
    assert {"ADAPTER_MISSING", "NEED_POST", "BAD_INPUT", "UNKNOWN_HOST"} <= set(codes)
    assert all(c == c.upper() for c in codes)  # all UPPER_SNAKE


def test_contract_error_codes_cover_all_literals():
    """Any new error code literal must be registered in contract.error_codes."""
    import json
    import re
    import subprocess
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    codes = set(re.findall(r'"error":\s*\{"code":\s*"([A-Za-z_]+)"', src))
    codes |= set(re.findall(r'"error":\s*"([a-z_]+)"', src))
    canonical = {code.upper() for code in codes}
    j = json.loads(subprocess.run([*_cli_cmd(), "contract"], capture_output=True,
                                  timeout=30, env=_cli_env()).stdout.decode("utf-8"))
    declared = set(j["error_codes"])
    assert not (canonical - declared), f"unregistered codes: {canonical - declared}"
