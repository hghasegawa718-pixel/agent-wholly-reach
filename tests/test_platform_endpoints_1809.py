"""Tests for the upgraded platform endpoint table (1809).

Everything here runs against a local fake HTTP server: no live network, no
credential, no write. What is covered:

* the table's structural contract (every rung answers level / name / url /
  method / needs / returns / source / checked_at / confidence);
* the confidence grading is real (not everything is "verified");
* ``endpoint_chain`` ordering and need-awareness;
* ``probe_endpoint`` ok / wall / marker-missing / missing-param / network-fail
  classification, and that it sends a browser UA + the rung's Referer +
  ``Accept-Language: zh-CN``;
* ``bypass_kernel.platform_fallbacks`` really reads the new table first and
  falls back to the static chain when the table has nothing.
"""
from __future__ import annotations

import json
import re
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent_wholly_reach import bypass_kernel as bk
from agent_wholly_reach import platform_endpoints as pe

REQUESTED_PLATFORMS = (
    "weibo", "zhihu", "xiaohongshu", "douyin", "bilibili",
    "x", "reddit", "instagram", "tiktok", "wechat",
)

# signature families that cannot be produced by pure-Python URL juggling
JS_RUNTIME_RUNGS = (
    "douyin_web_aweme_detail",
    "douyin_web_comment_list",
    "xhs_feed_api",
    "xhs_comment_page",
    "zhihu_api_question_answers",
    # zhihu_api_answer_comments_tardis was removed from this list on 2026-12-11:
    # it answered 200 with 11 real comments anonymously (no x-zse-96), see
    # references/endpoint-probe-1813.md. It is no longer a signature rung.
    "zhihu_comment_v5_root",
    "tiktok_post_item_list",
    "tiktok_comment_list",
    "x_tweetdetail_graphql",
)


# --------------------------------------------------------------------------
# local fake server
# --------------------------------------------------------------------------

class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):  # silence the test log
        return

    def _send(self, status: int, payload: bytes, ctype: str = "application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):  # noqa: N802 - stdlib handler name
        self.server.seen.append({"path": self.path, "headers": dict(self.headers)})
        path = self.path.split("?")[0]
        if path == "/ok":
            body = json.dumps({"data": {"cards": [{"mid": "1"}]}, "needle": "cards"}).encode()
            self._send(200, body)
        elif path == "/wall":
            self._send(406, json.dumps({"code": -1, "success": False}).encode())
        elif path == "/thin":
            self._send(200, b'{"code":0}')
        elif path == "/nominated":
            self._send(200, json.dumps({"data": [1, 2, 3]}).encode())
        elif path == "/echo":
            body = json.dumps({"headers": dict(self.headers), "path": self.path}).encode()
            self._send(200, body)
        elif path == "/slowwall":
            self._send(403, b"<html>blocked</html>", "text/html")
        else:
            self._send(404, b"not found", "text/plain")


@contextmanager
def fake_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.seen = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _fake_rung(base: str, name: str, path: str, **over) -> dict:
    rung = {
        "level": 1, "name": name, "url": f"{base}{path}?q={{q}}", "method": "GET",
        "headers": {"Referer": "https://example.invalid/"},
        "needs": ["q"], "serves": ["text"], "returns": "json",
        "source": "http://example.invalid/doc", "checked_at": pe.CHECKED_AT,
        "confidence": "likely", "probe": {"needles": ['"cards"'], "min_bytes": 10},
    }
    rung.update(over)
    return rung


# --------------------------------------------------------------------------
# table structure
# --------------------------------------------------------------------------

def test_table_covers_every_requested_platform():
    missing = [name for name in REQUESTED_PLATFORMS if name not in pe.ENDPOINTS]
    assert not missing, f"endpoint table is missing: {missing}"


@pytest.mark.parametrize("platform", REQUESTED_PLATFORMS)
def test_every_rung_answers_what_it_needs_and_returns(platform):
    rungs = pe.ENDPOINTS[platform]
    assert len(rungs) >= 2, f"{platform} needs at least two rungs"
    for rung in rungs:
        for key in pe.REQUIRED_KEYS:
            assert key in rung, f"{platform}/{rung.get('name')} lacks {key!r}"
        assert isinstance(rung["level"], int) and rung["level"] >= 1
        assert rung["method"] in ("GET", "POST")
        assert isinstance(rung["needs"], list)
        assert rung["returns"] in pe.RETURNS_KINDS
        assert rung["confidence"] in pe.CONFIDENCES
        assert rung["source"].startswith("http"), rung["name"]
        assert rung["checked_at"] == pe.CHECKED_AT
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", rung["checked_at"])
        assert rung["url"].startswith("http"), rung["name"]


def test_rung_names_are_unique_across_the_table():
    names = pe.endpoint_names()
    duplicates = {name for name in names if names.count(name) > 1}
    assert not duplicates, duplicates


def test_confidence_is_graded_not_everything_verified():
    counts = pe.summary()["confidence"]
    assert counts["verified"] > 0
    assert counts["likely"] > 0, "a table with zero 'likely' rungs is telling a story"
    assert counts["hypothesis"] > 0, "unproven rungs must stay labelled"
    total = sum(counts.values())
    assert counts["verified"] < total, "not every rung may be verified on day one"


def test_signature_rungs_declare_js_runtime_instead_of_fake_python():
    for name in JS_RUNTIME_RUNGS:
        rung = pe.get_endpoint(name)
        assert rung is not None, name
        assert "js_runtime" in rung["needs"], (
            f"{name} needs a JS runtime; it must not pretend a pure-Python signature works")
    # and no rung both needs a signature AND claims it is verified
    for rung in pe.all_endpoints():
        if "js_runtime" in rung["needs"]:
            assert rung["confidence"] != "verified", rung["name"]


def test_every_rung_says_where_its_claim_comes_from():
    for rung in pe.all_endpoints():
        assert rung["source"].startswith("http"), rung["name"]
        assert rung.get("evidence"), f"{rung['name']} has no evidence line"


# --------------------------------------------------------------------------
# endpoint_chain
# --------------------------------------------------------------------------

def test_endpoint_chain_orders_by_level_for_auto_need():
    chain = pe.endpoint_chain("bilibili")
    levels = [rung["level"] for rung in chain]
    assert levels == sorted(levels)
    assert chain[0]["platform"] == "bilibili"


def test_endpoint_chain_puts_the_needed_kind_first():
    comments = pe.endpoint_chain("weibo", "comments")
    assert "comments" in comments[0]["serves"]
    search = pe.endpoint_chain("weibo", "search")
    assert "search" in search[0]["serves"]


def test_endpoint_chain_accepts_aliases():
    assert pe.endpoint_chain("微博")
    assert pe.endpoint_chain("xhs")[0]["platform"] == "xiaohongshu"
    assert pe.endpoint_chain("twitter")[0]["platform"] == "x"
    assert pe.endpoint_chain("公众号")[0]["platform"] == "wechat"


def test_endpoint_chain_unknown_platform_is_empty():
    assert pe.endpoint_chain("some_new_site") == []
    assert pe.endpoint_chain("") == []


def test_endpoint_chain_is_a_copy():
    chain = pe.endpoint_chain("weibo")
    chain[0]["level"] = 99
    assert pe.ENDPOINTS["weibo"][0]["level"] != 99


# --------------------------------------------------------------------------
# probe_endpoint
# --------------------------------------------------------------------------

def test_probe_endpoint_ok_classification(monkeypatch):
    with fake_server() as (server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_ok", "/ok"),
        ])
        got = pe.probe_endpoint("fake_ok", params={"q": "测试"})
    assert got["ok"] is True
    assert got["status"] == 200
    assert got["sample_len"] > 0
    assert got["confidence_after"] == "verified"
    assert got["error"] == ""
    assert got["url"].startswith(base + "/ok")


def test_probe_endpoint_signature_wall_is_not_ok(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_wall", "/wall"),
        ])
        got = pe.probe_endpoint("fake_wall", params={"q": "x"})
    assert got["ok"] is False
    assert got["status"] == 406
    assert "406" in got["error"]
    assert got["confidence_after"] == "hypothesis"


def test_probe_endpoint_marker_missing_is_not_ok(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_nomarker", "/nominated"),
        ])
        got = pe.probe_endpoint("fake_nomarker", params={"q": "x"})
    assert got["ok"] is False
    assert got["status"] == 200
    assert got["error"].startswith("marker_missing")


def test_probe_endpoint_too_small_is_not_ok(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_thin", "/thin"),
        ])
        got = pe.probe_endpoint("fake_thin", params={"q": "x"})
    assert got["ok"] is False
    assert got["error"].startswith("too_small") or got["error"].startswith("marker_missing")


def test_probe_endpoint_missing_param_never_hits_the_network(monkeypatch):
    with fake_server() as (server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_needparam", "/ok"),
        ])
        got = pe.probe_endpoint("fake_needparam")
    assert got["ok"] is False
    assert got["error"] == "missing_param:q"
    assert got["needs"] == ["q"]
    assert server.seen == []


def test_probe_endpoint_network_error_keeps_the_prior_grade(monkeypatch):
    """An unreachable host teaches us nothing: the rung's own grade stands."""
    monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
        _fake_rung("http://127.0.0.1:9", "fake_deadport", "/ok", confidence="likely"),
    ])
    got = pe.probe_endpoint("fake_deadport", params={"q": "x"}, timeout=3)
    assert got["ok"] is False
    assert got["status"] is None
    assert got["error"]
    assert got["confidence_after"] == "likely"


def test_probe_endpoint_unknown_name_is_reported():
    got = pe.probe_endpoint("nope_not_here")
    assert got["ok"] is False
    assert got["error"].startswith("unknown_endpoint:")


def test_probe_sends_browser_headers_and_rung_referer(monkeypatch):
    with fake_server() as (server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_echo", "/echo",
                       headers={"Referer": "https://m.weibo.cn/", "MWeibo-Pwa": "1"}),
        ])
        got = pe.probe_endpoint("fake_echo", params={"q": "x"})
    assert got["ok"] is False  # /echo carries no "cards" marker: judged honestly
    seen = {key.lower(): value for key, value in server.seen[-1]["headers"].items()}
    assert "Mozilla/5.0" in seen.get("user-agent", "")
    assert seen.get("accept-language", "").startswith("zh-CN")
    assert seen.get("referer") == "https://m.weibo.cn/"
    assert seen.get("mweibo-pwa") == "1"


def test_probe_endpoint_encodes_query_values(monkeypatch):
    with fake_server() as (server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_encode", "/ok"),
        ])
        pe.probe_endpoint("fake_encode", params={"q": "人工智能 2026"})
    assert "%E4%BA%BA%E5%B7%A5%E6%99%BA%E8%83%BD" in server.seen[-1]["path"]


def test_probe_platform_walks_until_one_rung_answers(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "walk_wall", "/wall", level=1),
            _fake_rung(base, "walk_ok", "/ok", level=2),
        ])
        got = pe.probe_platform("weibo", "text", params={"q": "x"})
    assert got["winner"] == "walk_ok"
    assert [row["name"] for row in got["attempts"]] == ["walk_wall", "walk_ok"]
    assert got["tried"] == 2


# --------------------------------------------------------------------------
# bypass_kernel.platform_fallbacks now reads the table first
# --------------------------------------------------------------------------

def test_platform_fallbacks_prefers_the_endpoint_table(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_weibo_primary", "/ok", level=1,
                       kernel_route="weibo_mobile_api"),
        ])
        rows = bk.platform_fallbacks("weibo", "text")
    routes = [row["route"] for row in rows]
    assert "weibo_mobile_api" in routes
    enriched = next(row for row in rows if row["route"] == "weibo_mobile_api")
    assert enriched["endpoint"] == "fake_weibo_primary"
    assert enriched["source"] == "http://example.invalid/doc"
    assert enriched["endpoint_url"].startswith(base + "/ok")
    assert enriched["checked_at"] == pe.CHECKED_AT


def test_platform_fallbacks_keeps_rows_cli_can_print(monkeypatch):
    with fake_server() as (_server, base):
        monkeypatch.setitem(pe.ENDPOINTS, "weibo", [
            _fake_rung(base, "fake_weibo_extra", "/ok", level=2),
        ])
        rows = bk.platform_fallbacks("weibo", "text")
    for row in rows:
        for key in ("route", "kind", "target", "note"):
            assert key in row, row
            assert isinstance(row[key], str)
        assert row["kind"] in ("adapter", "http", "mirror", "share", "client_bridge")


def test_platform_fallbacks_falls_back_to_the_static_chain(monkeypatch):
    monkeypatch.setattr(pe, "ENDPOINTS", {})
    rows = bk.platform_fallbacks("weibo", "text")
    routes = [row["route"] for row in rows]
    assert "weibo_mobile_api" in routes
    assert "weibo_jina" in routes
    assert not any("endpoint" in row for row in rows)


def test_platform_fallbacks_unknown_platform_is_still_the_generic_ladder():
    assert [row["route"] for row in bk.platform_fallbacks("some_new_site", "text")] == [
        "generic_http_ladder", "generic_mobile", "generic_jina", "generic_wayback"]


def test_platform_fallbacks_comments_need_still_sorts_to_the_front():
    rows = bk.platform_fallbacks("wechat", "comments")
    assert rows[0]["route"] == "wechat_mp_comments"
    assert rows[0]["kind"] == "client_bridge"


def test_platform_fallbacks_survives_a_broken_table(monkeypatch):
    monkeypatch.setattr(pe, "ENDPOINTS", {"weibo": [{"level": 1}]})  # garbage
    rows = bk.platform_fallbacks("weibo", "text")
    assert rows and all("route" in row for row in rows)


def test_endpoint_module_summary_matches_the_table():
    total = sum(len(rungs) for rungs in pe.ENDPOINTS.values())
    assert pe.summary()["rungs"] == total
    assert pe.summary()["platforms"] == len(pe.ENDPOINTS)
