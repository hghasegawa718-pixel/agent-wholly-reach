"""1812: sign_replay — capture / sign / replay logic without ever starting a browser.

The three platforms gate their read APIs behind a signature that only their own
bundle can mint. What is testable offline is the *contract*: which request we make,
what we do with the answer, and — the part that matters most — that a missing
signer is reported as ``not_exposed`` instead of being papered over with a
plausible-looking header.

Every test here drives a fake browser session through the one seam
(``sign_replay._Session``) and, where a page URL is needed, a local HTTP server.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent_wholly_reach import bypass_kernel as bk
from agent_wholly_reach import sign_replay as sr

FEED_BODY = {"code": 0, "success": True,
             "data": {"items": [{"id": "n1"}, {"id": "n2"}, {"id": "n3"}]}}
CONFIG_BODY = {"code": -101, "success": False, "msg": "无登录信息", "data": {}}


# ---------------------------------------------------------------------------
# local fixture site: a page URL that really exists, so URLs are not fabricated
# ---------------------------------------------------------------------------

class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep pytest output clean
        return

    def do_GET(self):  # noqa: N802 - http.server API
        body = b"<html><body>fixture</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def local_site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/page"
    server.shutdown()


# ---------------------------------------------------------------------------
# fake browser
# ---------------------------------------------------------------------------

class _FakeResponse:
    def __init__(self, url: str, status: int = 200, body: str = ""):
        self.url = url
        self.status = status
        self._body = body

    def text(self) -> str:
        return self._body


class _FakeMouse:
    def __init__(self, page):
        self.page = page

    def wheel(self, _dx, _dy):
        self.page.wheels.append(_dy)


class _FakeRequest:
    def __init__(self, url: str, headers: dict | None = None):
        self.url = url
        self.headers = headers or {}


class _FakePage:
    def __init__(self, spec: dict):
        self.spec = spec
        self.handlers: list = []
        self.calls: list = []
        self.navigations: list = []
        self.wheels: list = []
        self.mouse = _FakeMouse(self)
        self.url = "about:blank"

    def on(self, event, handler):
        self.handlers.append((event, handler))

    def goto(self, url, wait_until=None, timeout=None):
        self.url = url
        self.navigations.append(url)
        if self.spec.get("goto_error"):
            raise RuntimeError(self.spec["goto_error"])
        for event, handler in self.handlers:
            if event == "request":
                for request in self.spec.get("requests", []):
                    handler(request)
        for event, handler in self.handlers:
            if event == "response":
                for response in self.spec.get("responses", []):
                    handler(response)

    def evaluate(self, _script, arg=None):
        self.calls.append(arg)
        kind = (arg or {}).get("kind")
        if kind == "sign":
            return self.spec.get("sign", {"ok": False, "error": "not_function", "found": []})
        if kind == "fetch":
            return self.spec.get("fetch", {"ok": True, "status": 200, "text": "{}", "json": {}})
        return self.spec.get("script_result")

    def wait_for_timeout(self, ms):
        # Keep the poll loop cheap: real sleep, capped, so a 0.4 s timeout stays fast.
        time.sleep(min(ms, 20) / 1000.0)

    def set_default_timeout(self, _ms):
        return None

    def route(self, *_args, **_kwargs):
        return None


class _FakeContext:
    def __init__(self, spec: dict):
        self.spec = spec

    def cookies(self):
        return self.spec.get("cookies", [])


@pytest.fixture
def browser(monkeypatch):
    """Replace the single browser seam; the spec dict steers the fake page."""
    state: dict = {"spec": {}, "entered": False, "closed": False, "kwargs": None}

    class FakeSession:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            state["kwargs"] = kwargs
            self.engine = "patchright" if kwargs.get("use_patchright") else "playwright"
            self.page = _FakePage(state["spec"])
            self.context = _FakeContext(state["spec"])
            state["page"] = self.page

        def __enter__(self):
            state["entered"] = True
            return self

        def __exit__(self, *_exc):
            state["closed"] = True
            return False

        def cookie_names(self):
            return sorted({str(c.get("name")) for c in self.context.cookies() if c.get("name")})

    monkeypatch.setattr(sr, "_Session", FakeSession)
    state["spec"].update({"cookies": [{"name": "web_session", "value": "SECRET-COOKIE-VALUE"},
                                      {"name": "a1", "value": "SECRET-A1"}]})
    return state


# ---------------------------------------------------------------------------
# capture_api
# ---------------------------------------------------------------------------

def test_capture_api_returns_the_matching_json(browser, local_site):
    browser["spec"]["responses"] = [
        _FakeResponse("https://edith.xiaohongshu.com/api/sns/web/v1/system/config",
                      body=json.dumps(CONFIG_BODY, ensure_ascii=False)),
        _FakeResponse("https://edith.xiaohongshu.com/api/sns/web/v1/feed",
                      body=json.dumps(FEED_BODY, ensure_ascii=False)),
    ]
    got = sr.capture_api(local_site, r"/api/sns/web/v1/feed", timeout=2, wait_ms=10)

    assert got["ok"] is True
    assert got["status"] == 200
    assert got["url"].endswith("/api/sns/web/v1/feed")
    assert got["count"] == 3
    assert got["json"]["data"]["items"][0]["id"] == "n1"
    assert got["via"] == "capture"
    assert got["pattern"] == "/api/sns/web/v1/feed"
    assert browser["entered"] is True and browser["closed"] is True


def test_capture_api_keeps_cookie_names_only(browser, local_site):
    browser["spec"]["responses"] = [
        _FakeResponse("https://edith.xiaohongshu.com/api/sns/web/v1/feed",
                      body=json.dumps(FEED_BODY)),
    ]
    got = sr.capture_api(local_site, r"/api/sns/web/v1/feed", timeout=2, wait_ms=10)

    assert got["cookie_names"] == ["a1", "web_session"]
    blob = json.dumps(got, ensure_ascii=False)
    # The cookie *values* live in the browser context only, never in the return value.
    assert "SECRET-COOKIE-VALUE" not in blob
    assert "SECRET-A1" not in blob


def test_capture_api_prefers_the_response_that_carries_rows(browser, local_site):
    browser["spec"]["responses"] = [
        _FakeResponse("https://edith.xiaohongshu.com/api/sns/web/v1/feed",
                      body=json.dumps({"code": -101, "data": {}})),
        _FakeResponse("https://edith.xiaohongshu.com/api/sns/web/v1/feed?page=1",
                      body=json.dumps(FEED_BODY)),
    ]
    got = sr.capture_api(local_site, r"/api/sns/web/v1/feed", timeout=2, wait_ms=10)

    assert got["count"] == 3
    assert len(got["matches"]) == 2


def test_capture_api_timeout_reports_what_the_page_did_call(browser, local_site):
    browser["spec"]["responses"] = [
        _FakeResponse("https://www.zhihu.com/api/v4/anticrawl/new_captcha_appeal?session=abc",
                      body="{}"),
    ]
    started = time.time()
    got = sr.capture_api(local_site, r"/api/v4/answers", timeout=0.4, wait_ms=10)

    assert got["ok"] is False
    assert got["error"] == "no_matching_response"
    assert got["status"] == 0 and got["json"] is None and got["count"] == 0
    # "Where did it get stuck" must be answerable from the result alone.
    assert got["seen"] == ["https://www.zhihu.com/api/v4/anticrawl/new_captcha_appeal?session=abc"]
    assert got["needs"]
    assert time.time() - started < 20


def test_capture_api_refuses_to_run_a_write_action(browser, local_site):
    got = sr.capture_api(local_site, r"/api/", timeout=1,
                         action="document.querySelector('.publish-btn').click()")

    assert got["ok"] is False
    assert got["error"] == "action_not_read_only"
    assert browser["entered"] is False          # refused before any browser launch


def test_capture_api_allows_a_read_only_action_and_counts_scrolls(browser, local_site):
    browser["spec"]["responses"] = [
        _FakeResponse("https://www.douyin.com/aweme/v1/web/comment/list/?aweme_id=1",
                      body=json.dumps({"comments": [{"cid": "1"}, {"cid": "2"}]})),
    ]
    got = sr.capture_api(local_site, r"/aweme/v1/web/comment/list", timeout=2,
                         action="document.querySelector('[data-e2e=comment-icon]').click()",
                         scroll=2, wait_ms=10)

    assert got["ok"] is True and got["count"] == 2
    assert browser["page"].wheels == [1400, 1400]
    kinds = [c.get("kind") for c in browser["page"].calls if c]
    assert "sign" not in kinds and "fetch" not in kinds


def test_capture_api_rejects_a_broken_regex(browser, local_site):
    got = sr.capture_api(local_site, "([unclosed", timeout=1)
    assert got["ok"] is False and got["error"] == "bad_pattern"
    assert browser["entered"] is False


# ---------------------------------------------------------------------------
# sign_headers
# ---------------------------------------------------------------------------

def test_sign_headers_xhs_returns_the_tokens_the_page_minted(browser):
    browser["spec"]["sign"] = {
        "ok": True, "name": "_webmsxyw", "call": "string",
        "result": {"X-s": "XYW_abc123", "X-t": 1796946886874},
        "found": [{"name": "_webmsxyw", "type": "function"}],
    }
    got = sr.sign_headers("xiaohongshu", "https://www.xiaohongshu.com/explore", timeout=2)

    assert got["ok"] is True
    assert got["headers"]["X-s"] == "XYW_abc123"
    assert got["headers"]["X-t"] == "1796946886874"
    assert got["signer"] == "_webmsxyw"
    assert got["platform"] == "xiaohongshu"
    assert got["cookie_names"] == ["a1", "web_session"]
    # Minting is not verification: no API round-trip happened yet.
    assert got["verified"] is False
    assert got["signed_for"]["path"] == "/api/sns/web/v1/feed"


def test_sign_headers_xhs_reuses_the_pages_own_xs_common(browser):
    """X-S-Common is device identity the page already sends; it is reused, not minted."""
    browser["spec"]["requests"] = [
        _FakeRequest("https://edith.xiaohongshu.com/api/sns/web/v1/system/config",
                     {"x-s-common": "COMMON-FROM-PAGE"}),
    ]
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    got = sr.sign_headers("xiaohongshu", "https://www.xiaohongshu.com/explore", timeout=2)

    assert got["ok"] is True
    assert got["headers"]["X-S-Common"] == "COMMON-FROM-PAGE"
    assert got["headers"]["X-s"] == "XYW_abc"
    assert got["borrowed_headers"] == ["X-S-Common"]


def test_replay_api_sends_the_borrowed_xs_common(browser):
    browser["spec"]["requests"] = [
        _FakeRequest("https://edith.xiaohongshu.com/api/sns/web/v1/system/config",
                     {"x-s-common": "COMMON-FROM-PAGE"}),
    ]
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    browser["spec"]["fetch"] = {"ok": True, "status": 200, "text": json.dumps(FEED_BODY),
                                "json": FEED_BODY, "url": "https://edith.xiaohongshu.com/api/sns/web/v1/feed"}
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST", payload={},
                        page_url="https://www.xiaohongshu.com/explore", timeout=5)

    assert got["ok"] is True
    assert "X-S-Common" in got["headers_used"]


def test_sign_headers_xhs_accepts_a_json_string_result(browser):
    browser["spec"]["sign"] = {
        "ok": True, "name": "_webmsxyw", "call": "string",
        "result": json.dumps({"X-s": "XYW_json", "X-t": "111"}),
        "found": [],
    }
    got = sr.sign_headers("xhs", "https://www.xiaohongshu.com/explore", timeout=2)

    assert got["ok"] is True
    assert got["headers"] == {"X-s": "XYW_json", "X-t": "111"}
    assert got["platform"] == "xiaohongshu"


def test_sign_headers_xhs_signer_returning_nothing_is_not_a_success(browser):
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"unexpected": "shape"}, "found": []}
    got = sr.sign_headers("xiaohongshu", "https://www.xiaohongshu.com/explore", timeout=2)

    assert got["ok"] is False
    assert got["reason"] == "signer_returned_nothing"
    assert got["headers"] == {}
    assert got["needs"]


def test_sign_headers_xhs_missing_signer_is_not_exposed(browser):
    browser["spec"]["sign"] = {"ok": False, "error": "not_function",
                               "found": [{"name": "_webmsxyw", "type": "undefined"}]}
    got = sr.sign_headers("xiaohongshu", "https://www.xiaohongshu.com/explore", timeout=2)

    assert got["ok"] is False
    assert got["reason"] == "not_exposed"
    assert got["headers"] == {} and got["query"] == {}
    assert got["found"] == [{"name": "_webmsxyw", "type": "undefined"}]


def test_sign_headers_zhihu_is_not_exposed_and_never_launches_a_browser(browser):
    got = sr.sign_headers("zhihu", "https://www.zhihu.com/question/19550225", timeout=2)

    assert got["ok"] is False
    assert got["reason"] == "not_exposed"
    assert got["headers"] == {}
    assert any("capture_api" in need for need in got["needs"])
    assert got["next"]["fn"] == "capture_api"
    assert browser["entered"] is False


def test_sign_headers_douyin_never_invents_a_bogus(browser):
    browser["spec"]["sign"] = {"ok": False, "error": "not_function",
                               "found": [{"name": "byted_acrawler.sign", "type": "undefined"}]}
    got = sr.sign_headers("douyin", "https://www.douyin.com/", timeout=2)

    assert got["ok"] is False
    assert got["reason"] == "not_exposed"
    assert got["headers"] == {} and got["query"] == {}


def test_sign_headers_douyin_returns_the_real_signer_when_it_exists(browser):
    browser["spec"]["sign"] = {"ok": True, "name": "byted_acrawler.sign", "call": "object",
                               "result": "a_bogus=abc123", "found": []}
    got = sr.sign_headers("douyin", "https://www.douyin.com/", timeout=2)

    assert got["ok"] is True
    assert got["query"] == {"a_bogus": "abc123"}   # the pair prefix is stripped
    assert got["headers"] == {}
    assert got["verified"] is False


def test_sign_headers_rejects_an_unknown_platform(browser):
    got = sr.sign_headers("some_new_site", "https://example.test/", timeout=1)
    assert got["ok"] is False and got["reason"] == "unsupported_platform"
    assert browser["entered"] is False


# ---------------------------------------------------------------------------
# replay_api
# ---------------------------------------------------------------------------

def test_replay_api_signs_then_fetches_inside_the_page(browser):
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    browser["spec"]["fetch"] = {"ok": True, "status": 200, "text": json.dumps(FEED_BODY),
                                "json": FEED_BODY, "url": "https://edith.xiaohongshu.com/api/sns/web/v1/feed"}
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST",
                        payload={"source_note_id": "abc", "image_formats": ["jpg"]},
                        page_url="https://www.xiaohongshu.com/explore", timeout=5)

    assert got["ok"] is True
    assert got["status"] == 200
    assert got["count"] == 3
    assert got["json"]["data"]["items"][0]["id"] == "n1"
    assert got["verified"] is True
    assert "X-s" in got["headers_used"] and "Content-Type" in got["headers_used"]


def test_replay_api_signs_the_path_and_body_it_will_send(browser, monkeypatch):
    """The signature is bound to path+body, so both must be visible in the sign call."""
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    captured: list = []

    class SpyPage(_FakePage):
        def evaluate(self, script, arg=None):
            if arg:
                captured.append(dict(arg))
            return super().evaluate(script, arg)

    class SpySession:
        def __init__(self, **_kwargs):
            self.engine = "playwright"
            self.page = SpyPage(browser["spec"])
            self.context = _FakeContext(browser["spec"])

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def cookie_names(self):
            return []

    monkeypatch.setattr(sr, "_Session", SpySession)
    sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST",
                  payload={"source_note_id": "abc"},
                  page_url="https://www.xiaohongshu.com/explore", timeout=5)

    sign_call = next(c for c in captured if c.get("kind") == "sign")
    fetch_call = next(c for c in captured if c.get("kind") == "fetch")
    assert sign_call["path"] == "/api/sns/web/v1/feed"
    assert json.loads(sign_call["body"]) == {"source_note_id": "abc"}
    # A root-relative API path resolves against the platform API origin (edith),
    # not against the page path.
    assert fetch_call["url"] == "https://edith.xiaohongshu.com/api/sns/web/v1/feed"
    assert fetch_call["method"] == "POST"
    assert json.loads(fetch_call["body"]) == {"source_note_id": "abc"}
    assert fetch_call["headers"]["X-s"] == "XYW_abc"


def test_replay_api_does_not_call_a_200_html_page_a_success(browser):
    """Measured on xiaohongshu: a wrong path returns a 404 page with HTTP 200."""
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    browser["spec"]["fetch"] = {"ok": True, "status": 200, "json": None,
                                "text": "<!doctype html><html>404</html>",
                                "url": "https://www.xiaohongshu.com/404"}
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST", payload={},
                        page_url="https://www.xiaohongshu.com/explore", timeout=5)

    assert got["ok"] is False
    assert got["reason"] == "non_json_response"
    assert got["verified"] is False
    assert got["text"].startswith("<!doctype")


def test_replay_api_without_a_signer_reports_signature_not_exposed(browser):
    browser["spec"]["sign"] = {"ok": False, "error": "not_function", "found": []}
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST",
                        payload={"source_note_id": "abc"},
                        page_url="https://www.xiaohongshu.com/explore", timeout=5)

    assert got["ok"] is False
    assert got["reason"] == "signature_not_exposed"
    assert got["needs"]
    assert got["next"]["fn"] == "capture_api"
    assert got["sign"]["ok"] is False


def test_replay_api_zhihu_points_at_capture_api(browser):
    got = sr.replay_api("zhihu", "/api/v4/questions/19550225/answers", method="GET",
                        page_url="https://www.zhihu.com/question/19550225", timeout=2)

    assert got["ok"] is False
    assert got["reason"] == "signature_not_exposed"
    assert got["next"]["args"]["url_pattern"] == "/api/"
    assert browser["entered"] is False


def test_replay_api_refuses_a_mutating_method(browser):
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="DELETE", timeout=1)
    assert got["ok"] is False and got["reason"] == "method_not_read_only"
    assert browser["entered"] is False


def test_replay_api_reports_a_failed_fetch(browser):
    browser["spec"]["sign"] = {"ok": True, "name": "_webmsxyw", "call": "string",
                               "result": {"X-s": "XYW_abc", "X-t": "222"}, "found": []}
    browser["spec"]["fetch"] = {"ok": False, "error": "fetch_failed: net::ERR_FAILED"}
    got = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", method="POST", payload={},
                        page_url="https://www.xiaohongshu.com/explore", timeout=5)
    assert got["ok"] is False and got["reason"] == "fetch_failed"


# ---------------------------------------------------------------------------
# kill switch / degradation
# ---------------------------------------------------------------------------

def test_kill_switch_disables_every_entry_point(browser, monkeypatch, local_site):
    monkeypatch.setenv(sr.KILL_SWITCH_ENV, "1")

    captured = sr.capture_api(local_site, r"/api/", timeout=1)
    signed = sr.sign_headers("xiaohongshu", "https://www.xiaohongshu.com/explore", timeout=1)
    replayed = sr.replay_api("xiaohongshu", "/api/sns/web/v1/feed", timeout=1)
    report = sr.available()

    for got in (captured, signed, replayed):
        assert got["ok"] is False
        assert got["reason"] == f"disabled_by_env({sr.KILL_SWITCH_ENV}=1)"
    assert report["ok"] is False and report["kill_switch"] is True
    assert browser["entered"] is False


def test_missing_playwright_degrades_to_a_reason(monkeypatch, local_site):
    monkeypatch.delenv(sr.KILL_SWITCH_ENV, raising=False)
    monkeypatch.setattr(sr, "_import_stack",
                        lambda name: (None, f"ModuleNotFoundError: No module named '{name}'"))

    got = sr.capture_api(local_site, r"/api/", timeout=1)
    report = sr.available()

    assert got["ok"] is False
    assert got["error"] == "browser_stack_missing"
    assert "ModuleNotFoundError" in got["reason"]
    assert report["ok"] is False
    assert report["reason"] == "browser_stack_missing"
    assert "playwright" in report["errors"]


def test_available_reports_the_stack_shape(monkeypatch):
    monkeypatch.delenv(sr.KILL_SWITCH_ENV, raising=False)
    monkeypatch.setattr(sr, "_import_stack", lambda name: (object(), ""))
    monkeypatch.setattr(sr, "_expected_chromium_rev", lambda module: "1255")
    monkeypatch.setattr(sr, "_chromium_executable", lambda cache, rev="": "/x/chromium-1255/chrome.exe")

    report = sr.available()
    for key in ("ok", "kill_switch", "playwright", "patchright", "chromium", "engine",
                "expected_revision", "executable", "executable_revision", "reason"):
        assert key in report
    assert report["ok"] is True
    assert report["executable_revision"] == "1255"
    assert report["revision_match"] is True


def test_resolve_request_uses_the_platform_api_origin():
    url, path, body = sr._resolve_request(
        "xiaohongshu", "/api/sns/web/v1/feed",
        "https://www.xiaohongshu.com/explore", "POST", {"source_note_id": "abc"})
    assert url == "https://edith.xiaohongshu.com/api/sns/web/v1/feed"
    assert path == "/api/sns/web/v1/feed"
    assert json.loads(body) == {"source_note_id": "abc"}

    url2, path2, body2 = sr._resolve_request(
        "zhihu", "/api/v4/questions/1/answers",
        "https://www.zhihu.com/question/1", "GET", {"limit": 20, "offset": 0})
    assert url2 == "https://www.zhihu.com/api/v4/questions/1/answers?limit=20&offset=0"
    assert path2 == "/api/v4/questions/1/answers?limit=20&offset=0"
    assert body2 is None


def test_action_gate_and_count_helpers():
    assert sr._action_allowed(None) == (True, "")
    assert sr._action_allowed("window.scrollTo(0, 3000)") == (True, "")
    assert sr._action_allowed("document.querySelector('.publish').click()")[0] is False
    assert sr._action_allowed("document.querySelector('.like-btn').click()")[0] is False
    assert sr._action_allowed("fetch('/api', {method:'POST'})")[0] is False
    assert sr._count_items({"data": {"items": [1, 2]}}) == 2
    assert sr._count_items({"code": -101, "data": {}}) == 0


# ---------------------------------------------------------------------------
# kernel wiring
# ---------------------------------------------------------------------------

def test_platform_fallbacks_gains_a_sign_replay_rung():
    for platform in ("xiaohongshu", "zhihu", "douyin"):
        rows = bk.platform_fallbacks(platform, "comments")
        rungs = [row for row in rows if row.get("kind") == "sign_replay"]
        assert rungs, f"{platform} 应有一条 sign_replay rung"
        rung = rungs[0]
        assert rung["needs"]
        assert rung["fn"] == "capture_api"
        assert rung["module"] == "agent_wholly_reach.sign_replay"
        assert rung["route"].endswith("sign_replay")


def test_platform_fallbacks_does_not_claim_sign_replay_everywhere():
    rows = bk.platform_fallbacks("some_new_site", "text")
    assert not [row for row in rows if row.get("kind") == "sign_replay"]


def test_sign_replay_rung_is_cited_before_generic_mirrors():
    rows = bk.platform_fallbacks("xiaohongshu", "text")
    kinds = [row.get("kind") for row in rows]
    assert "sign_replay" in kinds
    assert kinds.index("sign_replay") < next(
        (i for i, k in enumerate(kinds) if k == "mirror"), len(kinds))
