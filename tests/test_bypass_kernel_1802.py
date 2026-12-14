"""1802: bypass kernel — wall detection, ladder ordering, junk triage, aliases.

Everything runs against a local HTTP server, so the assertions are about this
package's *logic*, not about today's internet. The real-network findings live in
``CHANGELOG``/the delivery note, not here.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent_wholly_reach import bypass_kernel as bk

ARTICLE_HTML = (
    "<html><head><title>AI 副业亏钱复盘</title></head><body>"
    "<h1>AI 副业亏钱复盘</h1>"
    + "<p>我做了三个月 AI 副业，投入了两万块，最后亏了一万二。"
      "真正烧钱的不是模型调用，而是买课、买号和投放。这里把每一笔都列清楚。</p>"
    * 4
    + "</body></html>"
)


class _Handler(BaseHTTPRequestHandler):
    """Tiny fixture site: one path per failure mode under test."""

    def log_message(self, *args):  # keep pytest output clean
        return

    def _send(self, status: int, body: str, ctype: str = "text/html; charset=utf-8"):
        raw = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802 - http.server API
        path = self.path.split("?")[0]
        if path == "/sec":
            self._send(200, "<html><body><h1>安全检测</h1><p>正在检测您的访问环境，请稍候</p>"
                            "</body></html>")
        elif path == "/duck":
            self._send(200, "<html><body><form><input name='antip' value='1'>"
                            "captcha</form></body></html>")
        elif path == "/nextdata":
            payload = {"props": {"pageProps": {"skus": [
                {"name": "会员月卡", "price": 79},
                {"name": "会员年卡", "price": 699},
            ]}}}
            self._send(200,
                       '<html><body><div id="root"></div>'
                       '<script id="__NEXT_DATA__" type="application/json">'
                       + json.dumps(payload, ensure_ascii=False) +
                       "</script></body></html>")
        elif path == "/js-shell":
            self._send(200, '<html><body><div id="root"></div>'
                            '<script src="/app.js"></script></body></html>')
        elif path == "/article":
            self._send(200, ARTICLE_HTML)
        elif path == "/mirror-ok":
            self._send(200, ARTICLE_HTML)
        elif path == "/mirror-fail":
            self._send(500, "upstream error")
        elif path == "/wayback-miss":
            self._send(200, json.dumps({"archived_snapshots": {}}),
                       "application/json")
        elif path == "/wayback-hit":
            self._send(200, json.dumps({"archived_snapshots": {"closest": {
                "available": True, "url": f"http://127.0.0.1:{self.server.port}/mirror-ok"}},
            }), "application/json")
        elif path == "/keyless":
            self._send(200, "keyless_legacy_url: this proxy now requires an API key. "
                            "Please provide a url with a key. Nothing else to see here.", "text/plain")
        elif path == "/search":
            self._send(200, "\n".join([
                "Title: ddg",
                "",
                "Markdown Content:",
                "[微信公众平台](https://duckduckgo.com/l/?uddg=https%3A%2F%2Fmp.weixin.qq.com%2Fs%3F__biz%3DMzIx)",
                "![Image 1](https://external-content.duckduckgo.com/ip3/mp.weixin.qq.com.ico)",
                "[第二篇公众号文章](https://duckduckgo.com/l/?uddg=https%3A%2F%2Fmp.weixin.qq.com%2Fs%3F__biz%3DMzI4)",
                "[无关站点](https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fpage)",
            ]), "text/plain; charset=utf-8")
        else:
            self._send(404, "not found")


@pytest.fixture(scope="module")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.port}"
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


def _endpoints(base: str, *, mirror: str = "/mirror-ok") -> dict:
    """Point every ladder level at the fixture site (no internet in tests)."""
    return {
        "jina": base + "/mirror-fail?u={url}",
        "wayback_available": base + "/wayback-miss?u={url}",
        "wayback_snapshot": base + f"{mirror}?u={{url}}",
        "cors": [base + "/mirror-fail?u={url}", base + "/mirror-fail?u={url}",
                 base + "/mirror-fail?u={url}"],
        "bing": base + "/mirror-fail?u={url}",
    }


# --------------------------------------------------------------------------- walls

def test_security_check_is_a_wall_even_with_http_200(site):
    """36kr answers 200 with a 56-character 安全检测 page: status code is not content."""
    result = bk.fetch_with_bypass(site + "/sec", max_levels=1, allow_private=True,
                                  endpoints=_endpoints(site))
    assert result["ok"] is False
    assert result["wall"] == "security_check"
    assert result["stop_reason"] == "WALL_SECURITY_CHECK"
    first = result["attempts"][0]
    assert first["status"] == 200          # the transport succeeded ...
    assert first["wall"] == "security_check"  # ... the body did not


def test_captcha_page_is_named(site):
    result = bk.fetch_with_bypass(site + "/duck", max_levels=1, allow_private=True,
                                  endpoints=_endpoints(site))
    assert result["wall"] == "captcha"
    assert result["stop_reason"] == "WALL_CAPTCHA"


def test_js_shell_detected_and_named(site):
    result = bk.fetch_with_bypass(site + "/js-shell", max_levels=1, allow_private=True,
                                  endpoints=_endpoints(site))
    assert result["wall"] == "js_shell"
    assert result["stop_reason"] == "WALL_JS_SHELL"


def test_plain_article_is_not_a_wall(site):
    result = bk.fetch_with_bypass(site + "/article", max_levels=1, allow_private=True,
                                  endpoints=_endpoints(site))
    assert result["ok"] is True
    assert result["via"] == "direct[origin]"
    assert "AI 副业亏钱复盘" in result["text"]
    assert result["wall"] is None


# --------------------------------------------------------------- json_state (level 2)

def test_next_data_price_extraction_beats_a_mirror(site):
    """即梦/可灵 shape: JS shell + embedded prices. Level 2 must win, before jina."""
    result = bk.fetch_with_bypass(site + "/nextdata", allow_private=True,
                                  endpoints=_endpoints(site))
    assert result["ok"] is True
    assert result["via"].startswith("json_state:__NEXT_DATA__")
    assert "79" in result["text"]
    assert "会员月卡" in result["text"]
    # Level 2 ran with no extra network: the mirror levels were never needed.
    assert [row["level"] for row in result["attempts"]] == [1, 2]


def test_extract_json_state_reports_price_lines(site):
    html = (b'<div id="root"></div><script id="__NEXT_DATA__" type="application/json">'
            b'{"props":{"pageProps":{"plan":{"title":"\xe5\xb9\xb4\xe5\x8d\xa1","price":699}}}}'
            b"</script>")
    state = bk.extract_json_state(html.decode("utf-8"))
    assert state["has_price"] is True
    assert state["sources"] == ["__NEXT_DATA__"]
    assert any("699" in line for line in state["price_lines"])


# ------------------------------------------------------------ ladder ordering

def test_ladder_order_stops_at_first_working_mirror(site):
    endpoints = {
        "jina": site + "/mirror-fail?u={url}",
        "wayback_available": site + "/wayback-miss?u={url}",
        "wayback_snapshot": site + "/mirror-fail?u={url}",
        "cors": [site + "/mirror-fail?u={url}", site + "/mirror-ok?u={url}",
                 site + "/mirror-fail?u={url}"],
        "bing": site + "/mirror-ok?u={url}",
    }
    result = bk.fetch_with_bypass(site + "/js-shell", allow_private=True,
                                  endpoints=endpoints)
    assert result["ok"] is True
    assert result["via"] == "cors_proxies:allorigins"
    vias = [row["via"] for row in result["attempts"]]
    levels = [row["level"] for row in result["attempts"]]
    assert levels == sorted(levels), "levels must run in strict ladder order"
    assert vias[0] == "direct[origin]"
    assert "jina_reader" in vias
    assert vias.count("wayback:availability") == 1
    # Everything after the winner must not have run.
    assert result["attempts"][-1]["via"] == "cors_proxies:allorigins"
    assert "bing_cache" not in vias


def test_wayback_availability_hit_is_used_before_cors(site):
    endpoints = {
        "jina": site + "/mirror-fail?u={url}",
        "wayback_available": site + "/wayback-hit?u={url}",
        "wayback_snapshot": site + "/mirror-fail?u={url}",
        "cors": [site + "/mirror-fail?u={url}"] * 3,
        "bing": site + "/mirror-fail?u={url}",
    }
    result = bk.fetch_with_bypass(site + "/js-shell", allow_private=True,
                                  endpoints=endpoints)
    assert result["ok"] is True
    assert result["via"] == "wayback"
    assert any(row["via"] == "wayback:availability" and row["ok"] for row in result["attempts"])


def test_mirror_refusal_text_is_not_counted_as_content(site):
    """codetabs now answers 'keyless_legacy_url'; that is a failed attempt, not a body."""
    endpoints = {
        "jina": site + "/keyless?u={url}",
        "wayback_available": site + "/wayback-miss?u={url}",
        "wayback_snapshot": site + "/mirror-fail?u={url}",
        "cors": [site + "/mirror-ok?u={url}"] * 3,
        "bing": site + "/mirror-fail?u={url}",
    }
    result = bk.fetch_with_bypass(site + "/js-shell", allow_private=True,
                                  endpoints=endpoints)
    assert result["ok"] is True
    jina = next(row for row in result["attempts"] if row["via"] == "jina_reader")
    assert jina["ok"] is False
    assert "keyless" in jina["error"]


def test_all_levels_fail_returns_full_trace(site):
    dead = {key: (site + "/mirror-fail?u={url}" if not isinstance(value, list)
                  else [site + "/mirror-fail?u={url}"] * 3)
            for key, value in bk.DEFAULT_ENDPOINTS.items()}
    result = bk.fetch_with_bypass(site + "/js-shell", allow_private=True, endpoints=dead)
    assert result["ok"] is False
    assert result["text"] == ""
    assert [row["level"] for row in result["attempts"]] == [1, 2, 3, 4, 4, 5, 5, 5, 6]
    assert result["wall"] == "js_shell"
    assert result["stop_reason"] == "WALL_JS_SHELL"


# ------------------------------------------------------------- network layer

def test_network_error_classification():
    assert bk.network_error_kind("URLError: [Errno 11001] getaddrinfo failed") == "dns_fail"
    assert bk.network_error_kind("SSL: CERTIFICATE_VERIFY_FAILED") == "tls_error"
    assert bk.network_error_kind("TimeoutError: The read operation timed out") == "timeout"
    assert bk.network_error_kind("ConnectionRefusedError: [WinError 10061]") == "connect_refused"
    assert bk.network_error_kind("") == ""


def test_unreachable_port_reports_connect_not_platform_blocked(site):
    result = bk.fetch_with_bypass("http://127.0.0.1:1/dead", max_levels=1,
                                  allow_private=True, timeout=3,
                                  endpoints=_endpoints(site))
    assert result["ok"] is False
    assert result["stop_reason"] in ("UNREACHABLE_CONNECT", "UNREACHABLE_TIMEOUT")
    assert result["reachability"]["error_kind"] in ("connect_refused", "timeout")


def test_ssrf_guard_blocks_private_targets(site):
    result = bk.fetch_with_bypass(site + "/article", max_levels=1)
    assert result["ok"] is False
    assert result["wall"] == "ssrf_blocked"
    assert result["stop_reason"] == "SSRF_BLOCKED"


def test_host_variants_offer_mobile_and_share_pages():
    rows = bk.url_variants("https://www.douyin.com/video/7412345678901234567")
    kinds = [row["kind"] for row in rows]
    assert kinds[0] == "origin"
    assert "mobile" in kinds
    assert "share_page" in kinds
    share = next(row for row in rows if row["kind"] == "share_page")
    assert share["url"].startswith("https://www.iesdouyin.com/share/video/")


def test_egress_candidates_are_ordered_and_deduplicated():
    rows = bk.egress_candidates("http://127.0.0.1:7890")
    assert rows[0]["name"] == "explicit"
    assert len({row["url"] for row in rows}) == len(rows)


# ----------------------------------------------------------------- junk triage

def test_platform_matrix_covers_at_least_thirty_platforms():
    names = bk.available_platforms()
    assert len(names) >= 30
    for required in ("bilibili", "wikipedia", "weibo", "wechat", "baidu_map", "hn",
                     "github", "zhihu", "xiaohongshu", "douyin", "kuaishou", "tieba",
                     "douban", "smzdm", "ctrip", "mafengwo", "youtube", "reddit", "x",
                     "instagram", "facebook", "tiktok", "tumblr", "bluesky", "xianyu",
                     "dianping", "jd", "taobao", "qq_channel", "xiaoyuzhou", "linkedin",
                     "boss"):
        assert required in names, required


def test_resolve_platform_aliases_and_suggestion():
    assert bk.resolve_platform("知乎") == ("zhihu", "")
    assert bk.resolve_platform("bili") == ("bilibili", "")
    assert bk.resolve_platform("twitter") == ("x", "")
    assert bk.resolve_platform("XiaoHongShu") == ("xiaohongshu", "")
    assert bk.resolve_platform("podcast") == ("xiaoyuzhou", "")
    canon, suggestion = bk.resolve_platform("zhiho")
    assert canon is None
    assert suggestion == "zhihu"
    canon, _suggestion = bk.resolve_platform("totally_unknown_thing")
    assert canon is None


# ----------------------------------------------------------- fallback chains

def test_wechat_chain_orders_http_then_adapters_then_client_bridge():
    rows = bk.platform_fallbacks("wechat", "comments")
    names = [row["route"] for row in rows]
    assert names[0] == "wechat_mp_comments", "comments need must sort first"
    bridge = next(row for row in rows if row["route"] == "wechat_mp_comments")
    assert bridge["kind"] == "client_bridge"
    assert bridge["requires"] == "client_bridge_required"
    kinds = {row["route"]: row["kind"] for row in rows}
    assert kinds["wechat_mp_direct"] == "http"
    assert kinds["wechat_mp_article"] == "adapter"
    assert kinds["wechat_jina"] == "mirror"


def test_adapter_routes_name_missing_scripts_instead_of_failing_silently():
    rows = bk.platform_fallbacks("weibo", "text")
    adapter_rows = [row for row in rows if row["kind"] == "adapter"]
    assert adapter_rows
    for row in adapter_rows:
        if row.get("missing"):
            assert "缺失" in row["note"]
        if row.get("available") is not False:
            assert bk.script_available(row["target"]), row["target"]


def test_bilibili_chain_has_subtitle_route():
    rows = bk.platform_fallbacks("bilibili", "text")
    targets = " ".join(row["target"] for row in rows)
    assert "player/v2" in targets
    assert any(row["route"] == "bilibili_subtitle" for row in rows)


def test_unknown_platform_falls_back_to_the_generic_ladder():
    rows = bk.platform_fallbacks("some_new_site", "text")
    assert [row["route"] for row in rows] == ["generic_http_ladder", "generic_mobile",
                                              "generic_jina", "generic_wayback"]


# ------------------------------------------------------------------ text quality

def test_text_quality_prefers_prose_over_inline_css():
    css = ".btn{border:1px solid #fff;} .x{transform: rotate(90deg);} " * 20
    prose = "AI 副业三个月亏了一万二，真正贵的是买课和投放。" * 5
    assert bk.text_quality(prose) > bk.text_quality(css)
    assert bk.is_hollow_text(css) is True or bk.text_quality(css) <= 0
    assert bk.is_hollow_text(prose) is False


# ---------------------------------------------------------------------- CLI wiring

def test_find_accepts_a_platform_outside_the_old_whitelist(monkeypatch, capsys):
    from agent_wholly_reach import cli

    def fake_one(plat, query, limit, city, order, timeout, proxy_url, base_out):
        return ([], {"platform": plat, "status": "error", "count": 0,
                     "stop_reason": "ADAPTER_MISSING", "elapsed_seconds": 0.0})

    monkeypatch.setattr(cli, "_find_one_platform", fake_one)
    rc = cli.main(["find", "AI副业", "--platforms", "zhihu", "--format", "json"])
    out = json.loads(capsys.readouterr().out)
    assert out["platforms"] == ["zhihu"], "zhihu must not be rejected at the door"
    assert "quality" in out
    assert rc in (0, 1)


def test_find_unknown_platform_hint_lists_available_and_suggestion(capsys):
    from agent_wholly_reach import cli

    rc = cli.main(["find", "x", "--platforms", "zhiho", "--format", "json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["error"]["code"] == "BAD_INPUT"
    assert "available" in out["error"]
    assert out["error"]["suggestion"] == {"zhiho": "zhihu"}
    assert "zhihu" in out["error"]["hint"]


def test_evidence_explains_the_new_stop_reasons():
    from agent_wholly_reach import evidence

    for reason in ("WALL_SECURITY_CHECK", "WALL_CAPTCHA", "WALL_JS_SHELL", "SSRF_BLOCKED",
                   "UNREACHABLE_DNS", "EGRESS_BLOCKED"):
        assert reason in evidence.NEW_STOP_REASONS
        row = evidence.guidance(reason)
        assert row.get("zh") and row.get("next")
    assert evidence.verdict_class("UNREACHABLE_DNS") == "local_unreachable"
    assert evidence.verdict_class("WALL_CAPTCHA") == "platform_wall"
    # legacy vocabulary still maps the way it always did
    assert evidence.stop_signal({"stop_reason": "login_required"}) == "LOGIN_REQUIRED"
    assert evidence.stop_signal({"stop_reason": "captcha_required"}) == "PLATFORM_BLOCKED"
    assert evidence.stop_signal({"wall": "security_check"}) == "WALL_SECURITY_CHECK"
    assert evidence.stop_signal({"error_kind": "dns_fail"}) == "UNREACHABLE_DNS"


def test_search_via_reader_parses_and_filters_results(site):
    """The reader-rendered search is the last resort when a platform search walls."""
    template = site + "/search?q={q}"
    result = bk.search_via_reader("AI副业", site="mp.weixin.qq.com", limit=5,
                                  timeout=10, template=template)
    assert result["ok"] is True
    assert result["via"] == "jina_reader:duckduckgo"
    urls = [row["url"] for row in result["items"]]
    assert urls, "the fixture page lists wrapped DDG links"
    assert all("mp.weixin.qq.com" in url for url in urls), urls
    assert all("uddg=" not in url for url in urls), "redirect wrapper must be unwrapped"
    assert "site%3Amp.weixin.qq.com" in result["query"].replace(":", "%3A") or \
           "site:mp.weixin.qq.com" in result["query"]


def test_get_envelope_carries_fallback_chain_when_no_adapter_route_exists(monkeypatch):
    """A dead chain must hand back the next routes instead of a bare NO_ROUTE."""
    from agent_wholly_reach import cli, routes

    monkeypatch.setattr(routes, "chain_for", lambda platform: [])
    env = cli._do_get("https://weibo.com/u/1234567890", 5, "", "", 10, 10, False)
    assert env["stop_reason"] == "NO_ROUTE"
    assert env["fallback_chain"], "fallback_chain must be populated on a dead end"
    assert any(row["route"] == "weibo_mobile_api" for row in env["fallback_chain"])


def test_matrix_roundtrip_uses_cache_file(tmp_path, monkeypatch):
    target = tmp_path / "matrix.json"
    monkeypatch.setenv("AWR_MATRIX_FILE", str(target))
    bk._SCRIPT_CACHE.clear()
    assert bk.matrix_load()["platforms"] == {}
    bk.matrix_save({"probed_at": "now", "platforms": {"zhihu": {
        "platform": "zhihu", "state": "readable", "epoch": __import__("time").time()}}})
    loaded = bk.matrix_load()
    assert loaded["platforms"]["zhihu"]["state"] == "readable"
    summary = bk.matrix_summary()
    assert summary["readable"] == ["zhihu"]
    assert summary["measured"] is True

