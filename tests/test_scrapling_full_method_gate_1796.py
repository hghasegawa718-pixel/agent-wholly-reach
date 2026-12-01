"""Regression tests for the 78-method Scrapling full gate (1.6.364)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("full_gate_1796", ROOT / "scripts" / "research_scrapling_full_gate.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_full_gate_covers_documented_families():
    assert MOD.SCHEMA == "research-scrapling-full-gate-v2"
    assert len(MOD.ALL_METHODS) == 78
    assert len(set(MOD.ALL_METHODS)) == len(MOD.ALL_METHODS)
    required = {
        "mcp.make_request", "mcp.browser_fetch", "mcp.browser_network_request",
        "runtime.fetcher_post", "runtime.fetcher_put", "runtime.fetcher_delete",
        "runtime.async_fetcher", "runtime.stealthy_fetcher_fetch",
        "runtime.fetcher_session_get", "runtime.async_fetcher_session_delete",
        "runtime.stealthy_session_fetch", "runtime.async_stealthy_session_fetch",
        "runtime.remote_session_fetch", "runtime.async_remote_session_fetch",
        "runtime.proxy_rotator_cyclic",
        "runtime.selector_css", "runtime.selector_xpath", "runtime.selector_find_by_text",
        "runtime.selector_find_by_regex", "runtime.selector_find_similar",
        "runtime.selector_save_retrieve_relocate", "runtime.selector_markdown",
        "runtime.spider_stream", "runtime.spider_pause_resume", "runtime.spider_autothrottle",
        "runtime.spider_robots_txt", "runtime.spider_development_mode", "runtime.spider_templates",
        "runtime.export_json", "runtime.export_jsonl", "runtime.export_csv", "runtime.export_xml",
        "cli.extract_get_html", "cli.extract_get_text", "cli.extract_fetch",
        "cli.extract_post", "cli.extract_put", "cli.extract_delete", "cli.shell_help",
    }
    assert required <= set(MOD.ALL_METHODS)


def test_full_gate_has_no_auth_or_captcha_methods():
    lowered = [name.lower() for name in MOD.ALL_METHODS]
    assert not any("captcha" in name or "login" in name for name in lowered)
    assert "mcp.browser_save_state" in lowered
    assert "mcp.browser_load_state" in lowered
    assert MOD.base.POLICY_SKIPPED.keys() == {"browser_save_state", "browser_load_state"}


def test_full_gate_redacts_caller_proxy_endpoint():
    source=(ROOT/'scripts'/'research_scrapling_full_gate.py').read_text(encoding='utf-8')
    assert 'PROXY_ENDPOINT_REDACTED' in source
    assert 'redacted_record' in source
