"""zhihu_read: every route's success/failure, the 40362 split, cache fallback, and the
"body blocked but comments readable" contract.

All HTTP is served by a loopback fake server — no test touches zhihu.com.
"""
from __future__ import annotations

import http.server
import json
import threading
from typing import Any

import pytest

from agent_wholly_reach import zhihu_read as z

QID = "12345678"
AID = "2114508703986607095"


# ---------------------------------------------------------------------------
# loopback fake server
# ---------------------------------------------------------------------------

class _Routes:
    def __init__(self) -> None:
        self.table: dict[tuple[str, str], dict] = {}
        self.hooks: dict[tuple[str, str], Any] = {}
        self.last_headers: dict[str, str] = {}

    def add(self, method: str, path: str, body: str | bytes = "", status: int = 200,
            headers: dict[str, str] | None = None) -> None:
        self.table[(method.upper(), path)] = {"body": body, "status": status,
                                              "headers": headers or {}}

    def add_hook(self, method: str, path: str, hook) -> None:
        """Serve ``path`` from a callable that sees the full query string."""
        self.hooks[(method.upper(), path)] = hook

    def clear(self) -> None:
        self.table.clear()
        self.hooks.clear()

    def find(self, method: str, path: str) -> dict | None:
        bare = path.split("?", 1)[0]
        hook = self.hooks.get((method.upper(), bare))
        if hook is not None:
            body, status, headers = hook(path)
            return {"body": body, "status": status, "headers": headers}
        key = (method.upper(), path)
        if key in self.table:
            return self.table[key]
        return self.table.get((method.upper(), bare))


ROUTES = _Routes()


class _Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _serve(self) -> None:  # noqa: D401 - tiny test server
        length = int(self.headers.get("content-length") or 0)
        if length:
            self.rfile.read(length)
        ROUTES.last_headers = {k: v for k, v in self.headers.items()}
        route = ROUTES.find(self.command, self.path)
        if route is None:
            payload, status, headers = b"no route", 404, {}
        else:
            payload = route["body"]
            payload = payload.encode("utf-8") if isinstance(payload, str) else payload
            status, headers = route["status"], route["headers"]
        self.send_response(status)
        self.send_header("Content-Type", headers.get("content-type", "text/html; charset=utf-8"))
        self.send_header("Content-Length", str(len(payload)))
        for name, value in headers.items():
            if name.lower() not in ("content-type", "content-length"):
                self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    do_GET = _serve
    do_POST = _serve

    def log_message(self, *_args) -> None:  # silence the server
        return


@pytest.fixture(scope="module")
def server():
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.fixture(autouse=True)
def wired(server, tmp_path, monkeypatch):
    ROUTES.clear()
    monkeypatch.setattr(z, "HOSTS", {
        "www": server, "api": server, "open": server, "daily": server,
        "jina": server, "wayback_api": server, "wayback": server,
        "rsshub": [server],
    })
    monkeypatch.setattr(z, "CACHE_DIR", str(tmp_path / "cache"))
    yield
    ROUTES.clear()


# ---------------------------------------------------------------------------
# payloads (byte-identical shapes captured from the 2026-12-11 probe)
# ---------------------------------------------------------------------------

WALL_40362 = ('{"error":{"message":"您当前请求存在异常，暂时限制本次访问。如有疑问，您可以通过手机'
              '摇一摇或登录后私信知乎小管家反馈。38e18fd328ebb80b422d3ac0963f35d0","code":40362}} ')
HTML_WALL = ('    <!DOCTYPE html><html lang="en"><head><meta id="zh-zse-ck" charset="UTF-8" '
             'content="AAbkMbdgqvxY+DAQqI4AtTc"/><title>安全验证</title></head><body></body></html>')
MSSP_SPAM = '{"code":-1,"msg":"Result Is Spam: https://www.zhihu.com/tardis/sogou/ans/%s"}\n' % AID


def ssr_page(qid: str, *, answers: list[dict], title: str = "测试问题") -> str:
    payload = {"initialState": {"entities": {
        "answers": {a["id"]: {
            "id": a["id"], "content": a.get("content", "<p>正文</p>"),
            "voteupCount": a.get("voteup", 1), "commentCount": a.get("comments", 0),
            "author": {"name": a.get("author", "某人")},
            "question": {"id": a.get("qid", qid), "title": a.get("title", title)},
        } for a in answers},
        "questions": {qid: {"id": qid, "title": title}},
    }}}
    return ('<html><body><script id="js-initialData" type="text/json">'
            + json.dumps(payload) + "</script></body></html>")


def comments_payload(rows: list[dict], *, next_url: str = "", total: int = 0) -> str:
    return json.dumps({
        "common_counts": total or len(rows),
        "data": [{"id": r["id"], "content": r.get("content", "评论"),
                  "vote_count": r.get("vote", 0),
                  "author": {"name": r.get("author", "甲")},
                  "created_time": 1790000000, "child_comment_count": 0} for r in rows],
        "paging": {"next": next_url},
    })


def rss_feed(title: str, items: list[tuple[str, str]]) -> str:
    body = "".join(
        f"<item><title><![CDATA[{t}]]></title><link>https://www.zhihu.com/question/{QID}/answer/1</link>"
        f"<description><![CDATA[<p>{d}</p>]]></description><author>作者</author></item>"
        for t, d in items)
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{title}</title>{body}</channel></rss>'


def assert_attempts_are_loud(doc: dict) -> None:
    assert doc["attempts"], "a route ladder must never be silent"
    for row in doc["attempts"]:
        assert set(("route", "status", "bytes", "error")) <= set(row), row
        assert isinstance(row["bytes"], int) and row["bytes"] >= 0
        assert row["error"] is None or isinstance(row["error"], str)


# ---------------------------------------------------------------------------
# route: question html
# ---------------------------------------------------------------------------

def test_question_html_success(server):
    ROUTES.add("GET", f"/question/{QID}",
               ssr_page(QID, answers=[{"id": AID, "content": "<p>这是回答正文</p>",
                                       "voteup": 42, "comments": 7, "author": "作者甲"}]))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True
    assert doc["via"] in ("question_html", "question_html_mobile")
    assert doc["title"] == "测试问题"
    assert doc["answers"][0]["id"] == AID
    assert "这是回答正文" in doc["answers"][0]["text"]
    assert doc["answers"][0]["voteup"] == 42
    assert doc["reason"] is None
    assert_attempts_are_loud(doc)


def test_question_html_wall_then_40362_api():
    ROUTES.add("GET", f"/question/{QID}", HTML_WALL, status=403)
    ROUTES.add("GET", f"/api/v4/questions/{QID}/answers", WALL_40362, status=403)
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is False
    assert doc["reason"] == "ip_blocked_40362"
    assert doc["blockers"]["ip_blocked_40362"] >= 1
    assert doc["blockers"]["unhuman_html"] >= 1
    rows = {r["route"]: r for r in doc["attempts"]}
    assert rows["question_html"]["status"] == 403
    assert rows["question_html"]["bytes"] == len(HTML_WALL.encode("utf-8"))
    assert rows["question_html"]["block"] == "unhuman_html"
    assert rows["api_v4_answers"]["block"] == "ip_blocked_40362"
    assert "您当前请求存在异常" in rows["api_v4_answers"]["error"] or \
           rows["api_v4_answers"]["error"] == "ip_blocked_40362"


def test_10003_signature_is_not_folded_into_40362():
    code = z.classify(403, '{"error":{"message":"请求参数异常，请升级客户端后重试。","code":10003}}')
    assert code == "signature_required_10003"
    assert z.classify(403, WALL_40362) == "ip_blocked_40362"
    assert z.classify(403, HTML_WALL) == "unhuman_html"
    assert z.classify(200, comments_payload([{"id": "1"}])) is None


# ---------------------------------------------------------------------------
# route: answers api
# ---------------------------------------------------------------------------

def test_api_answers_success_with_anonymous_cookie(server):
    ROUTES.add("GET", "/", '<html><body>home</body></html>', headers={
        "set-cookie": "d_c0=abc123|1796957198; Path=/; Domain=.zhihu.com"})
    payload = {"data": [{"id": AID, "content": "<p>API 正文</p>", "voteup_count": 9,
                         "comment_count": 2, "author": {"name": "乙"},
                         "question": {"title": "测试问题"}}]}
    ROUTES.add("GET", f"/api/v4/questions/{QID}/answers", json.dumps(payload))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "api_v4_answers"
    assert doc["answers"][0]["text"].strip() == "API 正文"
    api_row = next(r for r in doc["attempts"] if r["route"] == "api_v4_answers")
    assert api_row["signed"] is True


def test_x_zse_96_formula_is_stable():
    value = z.x_zse_96("/api/v4/questions/1/answers?a=1", "D_C0_VALUE")
    import hashlib
    expected = "2.0_" + hashlib.md5(
        "101_3_3.0+/api/v4/questions/1/answers?a=1+D_C0_VALUE".encode()).hexdigest()
    assert value == expected and value.startswith("2.0_")


# ---------------------------------------------------------------------------
# route: zse-ck JS challenge
# ---------------------------------------------------------------------------

def test_zse_ck_cookie_matches_page_bundle():
    """The cookie is '<fixed 001_ prefix>-<meta content>'; no hashing involved."""
    value = z.zse_ck_cookie("ABC+/=")
    assert value.startswith("001_") and value.endswith("-ABC+/=")


def test_zse_ck_replay_success():
    def serve(path: str):
        if "Cookie" in (ROUTES.last_headers or {}) and "__zse_ck" in ROUTES.last_headers.get("Cookie", ""):
            return (ssr_page(QID, answers=[{"id": AID, "content": "<p>挑战后正文</p>"}]),
                    200, {})
        return (HTML_WALL, 403, {})

    ROUTES.add_hook("GET", f"/question/{QID}", serve)
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "zse_ck_replay"
    assert "挑战后正文" in doc["answers"][0]["text"]


def test_zse_ck_replay_reports_rotated_challenge():
    """The live behaviour: a fresh challenge every replay, wall stays."""
    ROUTES.add("GET", f"/question/{QID}", HTML_WALL, status=403)
    doc = z.read_question(QID, timeout=5, cache=False)
    row = next(r for r in doc["attempts"] if r["route"] == "zse_ck_replay")
    assert row["block"] == "unhuman_html"
    assert row["challenge_rotated"] is True
    assert row["cookie_sent"] is True


# ---------------------------------------------------------------------------
# route: mssp third-party landing
# ---------------------------------------------------------------------------

def test_mssp_landing_spam_gate():
    ROUTES.add("POST", "/mssp/zhihu/api/v1/landing", MSSP_SPAM)
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is False
    row = next(r for r in doc["attempts"] if r["route"] == "mssp_landing")
    assert row["block"] == "result_is_spam"
    assert row["status"] == 200 and row["bytes"] == len(MSSP_SPAM)


def test_mssp_landing_success():
    ROUTES.add("POST", "/mssp/zhihu/api/v1/landing", json.dumps({
        "code": 0, "content": {"title": "落地页问题", "author": "丙",
                               "content": "<p>落地页正文</p>"}}))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "mssp_landing"
    assert doc["title"] == "落地页问题"
    assert "落地页正文" in doc["answers"][0]["text"]


# ---------------------------------------------------------------------------
# route: rsshub / wayback / jina
# ---------------------------------------------------------------------------

def test_rsshub_success():
    ROUTES.add("GET", f"/zhihu/question/{QID}",
               rss_feed("RSS 标题", [("条目一", "RSS 正文一")]))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "rsshub"
    assert "RSS 正文一" in doc["answers"][0]["text"]


def test_rsshub_unavailable_is_named():
    ROUTES.add("GET", f"/zhihu/question/{QID}",
               "<!DOCTYPE html><title>Just a moment...</title>", status=403)
    doc = z.read_question(QID, timeout=5, cache=False)
    row = next(r for r in doc["attempts"] if r["route"] == "rsshub")
    assert row["block"] == "cloudflare_challenge"
    assert row["status"] == 403


def test_wayback_no_snapshot():
    ROUTES.add("GET", "/wayback/available",
               json.dumps({"url": f"zhihu.com/question/{QID}",
                           "archived_snapshots": {}}))
    doc = z.read_question(QID, timeout=5, cache=False)
    row = next(r for r in doc["attempts"] if r["route"] == "wayback_api")
    assert row["block"] == "no_snapshot"


def test_wayback_snapshot_success(server):
    snapshot = f"{server}/web/2024id_/https://www.zhihu.com/question/{QID}"
    ROUTES.add("GET", "/wayback/available", json.dumps({
        "archived_snapshots": {"closest": {"available": True, "url": snapshot}}}))
    ROUTES.add("GET", "/web/2024id_/https://www.zhihu.com/question/" + QID,
               ssr_page(QID, answers=[{"id": AID, "content": "<p>存档正文</p>"}]))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "wayback"
    assert "存档正文" in doc["answers"][0]["text"]


def test_jina_wall_detected(server):
    ROUTES.add("GET", f"/{server}/question/{QID}",
               "Title: 安全验证\nFinal URL: https://www.zhihu.com/account/unhuman?type=U4E3Z1\n")
    doc = z.read_question(QID, timeout=5, cache=False)
    row = next(r for r in doc["attempts"] if r["route"] == "jina_reader")
    assert row["block"] == "unhuman_html"


# ---------------------------------------------------------------------------
# route: guest feed (the one anonymous page that still carries bodies)
# ---------------------------------------------------------------------------

def test_guest_feed_partial_hit():
    ROUTES.add("GET", "/", ssr_page(QID, answers=[
        {"id": AID, "content": "<p>访客流正文</p>", "qid": QID}]))
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is True and doc["via"] == "guest_feed_ssr"
    assert doc["partial"] is True
    assert "访客流正文" in doc["answers"][0]["text"]


def test_guest_feed_never_lends_a_stranger_answer():
    """A feed answer belonging to another question must not be reported for this qid."""
    other = ssr_page("99999999", answers=[
        {"id": AID, "content": "<p>别人的正文</p>", "qid": "99999999"}])
    ROUTES.add("GET", "/", other)
    ROUTES.add("GET", f"/api/v4/questions/{QID}/answers", WALL_40362, status=403)
    doc = z.read_question(QID, timeout=5, cache=False)
    assert doc["ok"] is False
    assert doc["answers"] == []


# ---------------------------------------------------------------------------
# comments: verified route, pagination, blockers
# ---------------------------------------------------------------------------

def test_comments_success_and_pagination():
    """The module walks ``paging.next`` by re-requesting with a larger offset."""

    def serve(path: str):
        if "offset=0" in path:
            return (comments_payload([{"id": "c1"}, {"id": "c2"}], next_url="next-page"),
                    200, {"content-type": "application/json"})
        return (comments_payload([{"id": "c3", "content": "第二页评论"}]), 200,
                {"content-type": "application/json"})

    ROUTES.add_hook("GET", f"/api/v4/answers/{AID}/comments", serve)
    doc = z.read_answer_comments(AID, timeout=5, limit=2, max_pages=2, cache=False)
    assert doc["ok"] is True and doc["via"] == "tardis_comments"
    assert [c["id"] for c in doc["comments"]] == ["c1", "c2", "c3"]
    assert len([r for r in doc["attempts"] if r["route"] == "tardis_comments"]) == 2
    assert_attempts_are_loud(doc)


def test_body_blocked_comments_ok():
    ROUTES.add("GET", f"/question/{QID}", HTML_WALL, status=403)
    ROUTES.add("GET", f"/api/v4/questions/{QID}/answers", WALL_40362, status=403)
    ROUTES.add("GET", f"/api/v4/answers/{AID}/comments",
               comments_payload([{"id": "c1", "content": "评论一"},
                                 {"id": "c2", "content": "评论二"}]))
    doc = z.read_question(QID, timeout=5, answer_hint=AID, cache=False)
    assert doc["ok"] is True
    assert doc["via"] == "tardis_comments"
    assert doc["reason"] == "body_blocked_comments_ok"
    assert doc["body_blocked"] is True
    assert [c["text"] for c in doc["comments"]] == ["评论一", "评论二"]


def test_comments_login_wall_recorded():
    ROUTES.add("GET", f"/api/v4/answers/{AID}/comments",
               '{"error":{"code":40353,"need_login":true,'
               '"message":"请您登录后查看更多专业优质内容"}}', status=403)
    doc = z.read_answer_comments(AID, timeout=5, cache=False)
    assert doc["ok"] is False
    assert doc["reason"] == "login_required_40353"
    assert doc["attempts"][0]["status"] == 403


# ---------------------------------------------------------------------------
# cache fallback + transport errors
# ---------------------------------------------------------------------------

def test_question_cache_fallback():
    ROUTES.add("GET", f"/question/{QID}",
               ssr_page(QID, answers=[{"id": AID, "content": "<p>第一次的正文</p>"}]))
    first = z.read_question(QID, timeout=5, cache=True)
    assert first["ok"] is True and first["cached"] is False

    ROUTES.clear()
    ROUTES.add("GET", f"/question/{QID}", HTML_WALL, status=403)
    ROUTES.add("GET", f"/api/v4/questions/{QID}/answers", WALL_40362, status=403)
    again = z.read_question(QID, timeout=5, cache=True)
    assert again["ok"] is True
    assert again["cached"] is True
    assert again["reason"] == "cached_after_block"
    assert "第一次的正文" in again["answers"][0]["text"]
    assert again["attempts"][-1]["route"] == "cache"


def test_comments_cache_fallback():
    ROUTES.add("GET", f"/api/v4/answers/{AID}/comments",
               comments_payload([{"id": "c1", "content": "缓存评论"}]))
    assert z.read_answer_comments(AID, timeout=5, cache=True)["ok"] is True

    ROUTES.clear()
    ROUTES.add("GET", f"/api/v4/answers/{AID}/comments", WALL_40362, status=403)
    cached = z.read_answer_comments(AID, timeout=5, cache=True)
    assert cached["ok"] is True and cached["cached"] is True
    assert cached["comments"][0]["text"] == "缓存评论"


def test_transport_error_is_recorded(monkeypatch):
    monkeypatch.setitem(z.HOSTS, "www", "http://127.0.0.1:9")   # discard port: refuses
    monkeypatch.setitem(z.HOSTS, "open", "http://127.0.0.1:9")
    monkeypatch.setitem(z.HOSTS, "rsshub", ["http://127.0.0.1:9"])
    monkeypatch.setitem(z.HOSTS, "jina", "http://127.0.0.1:9")
    monkeypatch.setitem(z.HOSTS, "wayback_api", "http://127.0.0.1:9")
    doc = z.read_question(QID, timeout=2, cache=False)
    assert doc["ok"] is False
    assert any(r["block"] == "transport_error" for r in doc["attempts"])
    assert all(r["status"] is None or isinstance(r["status"], int) for r in doc["attempts"])


# ---------------------------------------------------------------------------
# daily + capability map
# ---------------------------------------------------------------------------

def test_daily_reader():
    ROUTES.add("GET", "/api/4/news/latest", json.dumps({
        "date": "20261211", "stories": [{"id": 9794586, "title": "为什么 12306 不买 https 证书？",
                                         "url": "https://daily.zhihu.com/story/9794586"}]}))
    ROUTES.add("GET", "/api/4/news/9794586", json.dumps({
        "body": "<div class=\"main-wrap\"><p>日报正文</p></div>"}))
    doc = z.read_daily(timeout=5, limit=1)
    assert doc["ok"] is True and doc["via"] == "daily"
    assert doc["date"] == "20261211"
    assert "日报正文" in doc["stories"][0]["text"]
    assert_attempts_are_loud(doc)


def test_available_map_separates_readable_from_walled():
    caps = z.available()
    assert caps["anonymous"] is True and caps["cookies_read"] is False
    assert caps["capabilities"]["answer_comments"]["ok"] is True
    assert caps["capabilities"]["daily_articles"]["ok"] is True
    assert caps["capabilities"]["question_bodies"]["ok"] is False
    assert caps["capabilities"]["question_bodies"]["block"] == "ip_blocked_40362"
    assert caps["wall"]["scope"] == "per-route, IP/device-keyed"
    assert "cookie-level" in caps["wall"]["not"]
