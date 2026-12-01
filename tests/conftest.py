"""Gate live-network tests and unbundled historical receipt tests cleanly.

* Live network tests are skipped unless ``AWR_NETWORK=1``.
* Tests referencing ``assets/live-receipts-X.Y.Z`` are skipped when that specific
  historical directory is absent (e.g., in ``-slim.zip`` or slim plugin installs),
  unless ``AWR_REQUIRE_LIVE_RECEIPTS=1`` is set.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]

LIVE_TEST_NAMES = frozenset({
    "test_deleted_xhs_note_reports_not_found",
    "test_xhs_bare_link_is_not_rejected_before_the_chain",
    "test_wechat_mp_article_body_is_public",
    "test_xhs_note_interaction_counts_reach_output",
    "test_scholar_search_returns_real_papers",
    "test_whois_finds_accounts_for_a_known_handle",
    "test_bluesky_route_resolves_and_reads_a_thread",
    "test_bluesky_handle_mode_returns_profile_and_posts",
    "test_email_command_reports_registrations",
    "test_domain_command_returns_real_subdomains",
    "test_scholar_covers_six_anonymous_sources",
    "test_generic_article_reads_a_real_page",
    "test_feed_reads_an_rsshub_route",
    "test_feed_of_a_dead_route_reports_honestly",
    "test_feed_reads_weibo_from_local_when_available",
    "test_generic_article_falls_back_to_the_browser",
    "test_generic_article_keeps_trafilatura_for_static_pages",
    "test_gravatar_reads_a_real_profile",
    "test_history_command_lists_snapshots_for_a_real_page",
    "test_history_returns_empty_for_social_timelines",
    "test_open_web_search_is_blocked_but_topic_apis_are_not",
    "test_search_no_snippet_flag",
})
LIVE_FILES = frozenset({"test_adapter_smoke.py"})
RUNTIME_PACK_TESTS = frozenset({"test_windows_gate_interpreter_has_pywintypes"})
_RECEIPT_DIR_RE = re.compile(r"live-receipts-[0-9]+(?:\.[0-9]+)*")
_GATE_MOD_RE = re.compile(
    r"(research_(?:scrapling_doc_audit_1777|amap_gate_1778|jd_gate_1780|"
    r"wechat_gate_1781|dianping_gate_1782|taobao_gate_1783|wechat_channels_gate_1784|"
    r"bilibili_dynamic_gate_1785|x_timeline_gate_1786|weibo_deep_param_gate_1787|"
    r"douyin_parent_gate_1788|kuaishou_comment_gate_1789|public_egress_recovery_1790|"
    r"instagram_proxy_recovery_1791|gate_runtime_1792|zhihu_proxy_window_1793|"
    r"instagram_child_docid_1794|wechat_token_boundary_1795))"
)
_MISSING_CACHE: dict[Path, str | None] = {}


def _missing_receipt_dir(path: Path) -> str | None:
    if path in _MISSING_CACHE:
        return _MISSING_CACHE[path]
    try:
        txt = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        _MISSING_CACHE[path] = None
        return None
    dirs = set(_RECEIPT_DIR_RE.findall(txt))
    for mod in _GATE_MOD_RE.findall(txt):
        sp = PKG_ROOT / "scripts" / f"{mod}.py"
        if sp.is_file():
            try:
                dirs.update(_RECEIPT_DIR_RE.findall(sp.read_text(encoding="utf-8-sig", errors="replace")))
            except OSError:
                pass
    assets = PKG_ROOT / "assets"
    missing = next((d for d in sorted(dirs) if not (assets / d).is_dir()), None)
    _MISSING_CACHE[path] = missing
    return missing


@pytest.fixture(autouse=True)
def _legacy_boundary_semantics(monkeypatch):
    """The UNRESTRICTED build disables terminal boundaries by default.  Unit tests
    assert the stock semantics (a terminal boundary halts the remaining routes)
    unless a test explicitly opts into the bypass build via AWR_TEST_BYPASS=1.
    """
    if os.environ.get("AWR_TEST_BYPASS", "").lower() not in ("1", "true", "yes"):
        monkeypatch.setenv("AWR_BYPASS", "0")


def pytest_collection_modifyitems(config, items):
    allow_net = os.environ.get("AWR_NETWORK") == "1"
    require_receipts = os.environ.get("AWR_REQUIRE_LIVE_RECEIPTS") == "1"
    has_runtime_pack = (PKG_ROOT / "vendor" / "scrapling-runtime").is_dir()
    require_runtime_pack = os.environ.get("AWR_REQUIRE_RUNTIME_PACK") == "1"
    skip_net = pytest.mark.skip(reason="live network test; set AWR_NETWORK=1 to run")
    skip_rt = pytest.mark.skip(reason="Release runtime pack not unpacked; run 'python setup_runtime.py' to enable")
    for item in items:
        path = Path(str(item.fspath))
        base_name = item.name.split("[", 1)[0]
        if not allow_net and (path.name in LIVE_FILES or base_name in LIVE_TEST_NAMES):
            item.add_marker(skip_net)
            continue
        if not has_runtime_pack and not require_runtime_pack and base_name in RUNTIME_PACK_TESTS:
            item.add_marker(skip_rt)
            continue
        if not require_receipts:
            missing = _missing_receipt_dir(path)
            if missing:
                item.add_marker(pytest.mark.skip(reason=f"historical assets/{missing} not bundled in this checkout"))
