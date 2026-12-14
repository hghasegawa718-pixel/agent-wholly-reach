"""Tests for agent_wholly_reach.xhs_read — the real xsec_token chain, faked at the wire.

What is being pinned down (all of it measured live on 2026-12-11, see xhs_read docs):

* a token only ever comes from a *listing* the platform chose to give it in
  (``/explore`` SSR ``.feed.feeds[].xsecToken``, ``/user/profile`` ``noteCard``,
  or a share link's 302 target) — never from arithmetic;
* ``user.xsecToken`` is a different token and must not be returned as a note token;
* a note page without a matching token lands on ``/404/sec_*`` and is *not* a read;
* the search stream accepts the signature and refuses the account (``-101`` / ``-104``);
* a ``200`` that is an HTML shell is not a success;
* the comment API's ``406`` / ``461 data={}`` is a boundary, reported not fabricated.
"""
from __future__ import annotations

import gzip
import json

import pytest

from agent_wholly_reach import xhs_read

NID = "6a7f5ce30000000005021790"
OTHER = "6ad57bfb000000002f03224a"
TOKEN = "ABX_mbwtysIdP_je5fcmHAEDDxNuTzRrS5mitkXw_Jibk="
OTHER_TOKEN = "ABlJ1V7w9FuSfhXnMAAzFpMB-gQVut_ifxjZ7Zyq8="
USER_TOKEN = "ABu0ldjxRNyur36KTa-imDSkb9rMtzJxC7nbUyQU0EPg="


# ---------------------------------------------------------------------------
# fake wire
# ---------------------------------------------------------------------------

def _html(state: dict) -> str:
    return ("<!doctype html><html><head><title>x</title></head><body>"
            "<script>window.__INITIAL_STATE__=" + json.dumps(state, ensure_ascii=False)
            + "</script></body></html>")


def _explore_state(rows: list[tuple[str, str]]) -> dict:
    feeds = []
    for note_id, token in rows:
        feeds.append({
            "id": note_id,
            "xsecToken": token,
            "noteCard": {
                "displayTitle": f"标题-{note_id[:6]}",
                # author token: a *different* token, never usable as a note token
                "user": {"userId": "u-" + note_id[:6], "nickname": "作者", "xsecToken": USER_TOKEN},
            },
        })
    return {"feed": {"feeds": feeds}}


def _note_state(note_id: str = NID, *, desc: str = "正文第一行\n正文第二行",
                comments: list[dict] | None = None) -> dict:
    return {"note": {"noteDetailMap": {note_id: {
        "note": {"title": "标题", "desc": desc, "xsecToken": TOKEN,
                 "user": {"nickname": "作者甲", "userId": "uid-1"},
                 "interactInfo": {"likedCount": "12", "collectedCount": "3",
                                  "commentCount": "4", "shareCount": "1"},
                 "imageList": [{"urlDefault": "https://img/1.jpg"}]},
        "comments": {"list": comments or [], "hasMore": True, "cursor": ""},
    }}}}


def _note_404_state() -> dict:
    return {"note": {"noteDetailMap": {}}}


def _reply(url: str, *, status: int = 200, text: str = "", json_payload=None,
           final_url: str | None = None, error: str | None = None) -> dict:
    body = text
    if json_payload is not None:
        body = json.dumps(json_payload, ensure_ascii=False)
    return {"ok": status == 200 and error is None, "status": status, "url": final_url or url,
            "text": body, "json": json_payload if json_payload is not None else None,
            "bytes": len(body.encode("utf-8")), "error": error, "redirected": False}


class Wire:
    """A tiny URL router standing in for :func:`xhs_read._http`."""

    def __init__(self):
        self.calls: list[dict] = []
        self.routes: list[tuple[str, object]] = []

    def on(self, needle: str, handler):
        self.routes.append((needle, handler))
        return self

    def __call__(self, url, *, timeout=25.0, proxy=None, method="GET", headers=None, body=None):
        self.calls.append({"url": url, "method": method, "headers": dict(headers or {}),
                           "body": body})
        # The most specific needle wins, and a later registration beats an earlier one:
        # "/explore" is a prefix of every note page URL, and a test may re-point a route
        # the fixture already wired.
        matched = [(index, row) for index, row in enumerate(self.routes) if row[0] in url]
        if matched:
            _, (_, handler) = max(matched, key=lambda pair: (len(pair[1][0]), pair[0]))
            return handler(url, method=method, headers=headers or {}, body=body)
        raise AssertionError(f"unexpected URL hit the wire: {url}")

    def urls(self) -> list[str]:
        return [call["url"] for call in self.calls]


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """No test may reach the network, and no test may inherit another's token index."""
    xhs_read._forget_index()

    def _boom(url, **_kwargs):
        raise AssertionError(f"network access attempted: {url}")

    monkeypatch.setattr(xhs_read, "_http", _boom)
    yield
    xhs_read._forget_index()


@pytest.fixture()
def wire(monkeypatch):
    fake = Wire()
    # Every obtain_token() that ends in failure also probes note_info (the "it once
    # answered 200 code:0" dead end), so that route is always wired to its real answer.
    note_info_wall(fake)
    monkeypatch.setattr(xhs_read, "_http", fake)
    return fake


@pytest.fixture()
def no_sign(monkeypatch):
    """Signature minting is *optional* — these tests must pass without a browser."""
    def _signed(*_a, **_k):
        return {"ok": True, "reason": None, "headers": {"X-s": "XYS_FAKE", "X-t": "1700000000",
                                                       "X-S-Common": "COMMON"},
                "signer": "_webmsxyw", "cookie_names": ["a1"]}
    monkeypatch.setattr(xhs_read, "_sign", _signed)
    return _signed


def note_info_wall(wire) -> Wire:
    """The dead end the module still probes: 406, empty body, never a token."""
    wire.on("/api/sns/h5/v1/note_info", lambda url, **_: _reply(
        url, status=406, json_payload={"code": -1, "success": False}))
    return wire


# ---------------------------------------------------------------------------
# 1. the documented chain: search card -> token -> note body
# ---------------------------------------------------------------------------

def test_search_token_then_read_covers_the_whole_chain(wire, no_sign):
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(url, json_payload={
        "code": 0, "success": True, "msg": "成功",
        "data": {"items": [{"id": NID, "model_type": "note", "xsec_token": TOKEN,
                            "note_card": {"display_title": "搜索卡片标题",
                                          "user": {"nickname": "作者"}}}]}}))
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state())))
    wire.on("/api/sns/web/v2/comment/page",
            lambda url, **_: _reply(url, status=406, json_payload={"code": -1, "success": False}))

    found = xhs_read.search_notes("AI 副业")
    assert found["ok"] is True, found
    assert found["items"][0]["note_id"] == NID
    assert found["items"][0]["xsec_token"] == TOKEN
    assert "xsec_source=pc_search" in found["items"][0]["url"]

    # the signed POST really carried the minted headers, and edith is the host
    post = next(c for c in wire.calls if c["method"] == "POST")
    assert post["url"].startswith("https://edith.xiaohongshu.com/api/sns/web/v1/search/notes")
    assert post["headers"]["X-s"] == "XYS_FAKE"
    assert json.loads(post["body"])["keyword"] == "AI 副业"

    note = xhs_read.read_note(found["items"][0]["url"])
    assert note["ok"] is True, note
    assert note["note_id"] == NID
    assert note["title"] == "标题"
    assert note["text"].startswith("正文第一行")
    assert note["author"] == "作者甲"
    assert note["likes"] == "12"
    # the token and the source travelled from the search card into the page request
    page_call = next(c for c in wire.calls if c["url"].startswith("https://www.xiaohongshu.com/explore/"))
    assert "xsec_token=" + TOKEN.replace("=", "%3D") in page_call["url"]
    assert "xsec_source=pc_search" in page_call["url"]


def test_search_card_without_token_still_reports_the_item(wire, no_sign):
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(url, json_payload={
        "code": 0, "data": {"items": [{"id": NID, "note_card": {"display_title": "无 token"}}]}}))
    found = xhs_read.search_notes("x")
    assert found["ok"] is True
    assert found["items"][0]["xsec_token"] == ""
    assert found["items"][0]["url"].endswith("/explore/" + NID)


# ---------------------------------------------------------------------------
# 2. signing failure degrades, it does not crash or invent a header
# ---------------------------------------------------------------------------

def test_sign_failure_degrades_to_unsigned_and_reports_the_real_code(wire, monkeypatch):
    monkeypatch.setattr(xhs_read, "_sign", lambda *_a, **_k: {
        "ok": False, "reason": "not_exposed", "headers": {}})
    wire.on("/api/sns/web/v1/search/notes",
            lambda url, **_: _reply(url, status=406, json_payload={"code": -1, "success": False}))

    found = xhs_read.search_notes("AI 副业")
    assert found["ok"] is False
    assert found["reason"] == "signature_rejected"
    assert found["code"] == -1
    sign_attempt = found["attempts"][0]
    assert sign_attempt["via"] == "sign_headers" and sign_attempt["ok"] is False
    post = next(c for c in wire.calls if c["method"] == "POST")
    assert "X-s" not in post["headers"], "an unsigned request must not carry a fake signature"
    assert found["needs"], "a walled search must say what is missing"


def test_anonymous_search_is_refused_by_the_account_not_the_signature(wire, no_sign):
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(url, json_payload={
        "code": -101, "success": False, "msg": "无登录信息，或登录信息为空", "data": {}}))
    found = xhs_read.search_notes("AI 副业")
    assert found["ok"] is False
    assert found["reason"] == "login_required"
    assert found["msg"].startswith("无登录信息")
    assert found["attempts"][0]["ok"] is True, "the signature itself was accepted"


def test_guest_session_search_is_a_permission_refusal(wire, no_sign):
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(url, json_payload={
        "code": -104, "success": False, "msg": "您当前登录的账号没有权限访问", "data": {}}))
    found = xhs_read.search_notes("AI 副业")
    assert found["ok"] is False and found["reason"] == "permission_denied"


# ---------------------------------------------------------------------------
# 3. a 200 that is HTML is not a read
# ---------------------------------------------------------------------------

def test_200_html_search_page_is_not_success(wire, no_sign):
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(
        url, text="<!doctype html><html><body>/404/sec_vXYZ</body></html>"))
    found = xhs_read.search_notes("AI 副业")
    assert found["ok"] is False
    assert found["reason"] == "non_json_response"
    assert found["items"] == []


def test_200_html_comment_page_is_not_success(wire):
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state())))
    wire.on("/api/sns/web/v2/comment/page", lambda url, **_: _reply(
        url, text="<html>sec_vABC</html>"))
    note = xhs_read.read_note(NID, TOKEN)
    assert note["ok"] is True, "the note body itself was read"
    assert note["comments"] == []
    assert note["comments_reason"] == "non_json_response"


def test_200_html_note_page_is_not_a_read(wire):
    wire.on("/explore/" + NID, lambda url, **_: _reply(
        url, text="<!doctype html><html><body>登录</body></html>"))
    note = xhs_read.read_note(NID, TOKEN)
    assert note["ok"] is False
    assert note["reason"] in ("state_missing", "note_detail_empty")


# ---------------------------------------------------------------------------
# 4. token missing: reason, not fabrication
# ---------------------------------------------------------------------------

def test_missing_token_explains_where_to_get_one(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text=_html(_explore_state([(OTHER, OTHER_TOKEN)]))))
    note = xhs_read.read_note(NID)
    assert note["ok"] is False
    assert note["reason"] == "note_not_in_anonymous_listing"
    assert note["needs"] and any("分享链接" in need for need in note["needs"])
    assert note["comments"] == [] and note["text"] == ""


def test_no_listing_at_all_reports_no_token_available(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text="<html>login shell</html>"))
    got = xhs_read.obtain_token(NID)
    assert got["ok"] is False
    assert got["reason"] == "note_not_in_anonymous_listing"
    assert got["xsec_token"] == ""
    assert got["attempts"][0]["via"] == "explore_ssr"
    assert got["attempts"][0]["tokens"] == 0

    empty = xhs_read.obtain_token()
    assert empty["ok"] is False and empty["reason"] == "no_token_available"


def test_bad_note_id_is_refused_before_any_request(wire):
    note = xhs_read.read_note("not-a-note-id")
    assert note["ok"] is False and note["reason"] == "bad_note_id"
    assert wire.calls == []


# ---------------------------------------------------------------------------
# 5. where the token actually comes from
# ---------------------------------------------------------------------------

def test_explore_index_maps_note_ids_and_ignores_the_author_token(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text=_html(_explore_state([(NID, TOKEN), (OTHER, OTHER_TOKEN)]))))
    got = xhs_read.obtain_token(NID)
    assert got["ok"] is True
    assert got["via"] == "explore_ssr"
    assert got["xsec_token"] == TOKEN
    assert got["xsec_source"] == "pc_feed"
    assert got["attempts"][0]["tokens"] == 2
    assert got["attempts"][0]["matched"] is True
    assert USER_TOKEN not in json.dumps(got), "user.xsecToken is not a note token"


def test_second_lookup_is_served_from_the_batch_just_fetched(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text=_html(_explore_state([(NID, TOKEN)]))))
    first = xhs_read.obtain_token()
    assert first["ok"] is True and first["note_id"] == NID
    second = xhs_read.obtain_token(NID)
    assert second["ok"] is True
    assert second["via"] == "explore_ssr_cache"
    assert second["xsec_token"] == TOKEN
    assert len([u for u in wire.urls() if u.endswith("/explore")]) == 1


def test_profile_listing_is_the_pc_user_source(wire):
    profile_state = {"user": {"notes": [[
        {"id": "", "noteCard": {"noteId": NID, "xsecToken": TOKEN,
                                "displayTitle": "主页里的笔记",
                                "user": {"userId": "uid-1", "xsecToken": USER_TOKEN}}},
        {"id": "", "noteCard": {"noteId": OTHER, "xsecToken": OTHER_TOKEN,
                                "displayTitle": "另一条"}},
    ]]}}
    wire.on("/explore", lambda url, **_: _reply(url, text=_html({"feed": {"feeds": []}})))
    wire.on("/user/profile/uid-1", lambda url, **_: _reply(url, text=_html(profile_state)))
    got = xhs_read.obtain_token(NID, user_id="uid-1")
    assert got["ok"] is True
    assert got["via"] == "profile_ssr"
    assert got["xsec_source"] == "pc_user"
    assert got["xsec_token"] == TOKEN
    assert [a["via"] for a in got["attempts"]][-1] == "profile_ssr"


def test_profile_that_redirects_to_login_says_so(wire):
    """The profile rung drifts: same uid rendered 30 tokens at 10:47, /login at 10:57."""
    wire.on("/explore", lambda url, **_: _reply(url, text=_html({"feed": {"feeds": []}})))
    wire.on("/user/profile/uid-1", lambda url, **_: _reply(
        url, text="<html>登录</html>",
        final_url="https://www.xiaohongshu.com/login?redirectPath=..."))
    got = xhs_read.obtain_token(NID, user_id="uid-1")
    assert got["ok"] is False
    profile = [a for a in got["attempts"] if a["via"] == "profile_ssr"][-1]
    assert profile["redirected_to_login"] is True
    assert profile["ok"] is False and profile["tokens"] == 0
    assert "login" in profile["note"]


def test_share_short_link_yields_token_from_the_302_target(wire):
    landed = ("https://www.xiaohongshu.com/404/sec_HoBIcLJf?source=xhs_sec_server"
              "&originalUrl=http%3A%2F%2Fwww.xiaohongshu.com%2Fdiscovery%2Fitem%2F"
              + NID + "%3Fapp_platform%3Dios%26xsec_source%3Dapp_share%26xsec_token%3D"
              + TOKEN.replace("=", "%3D") + "%26share_id%3Dabc")
    wire.on("https://xhslink.com/o/abc", lambda url, **_: _reply(url, final_url=landed))
    got = xhs_read.obtain_token("https://xhslink.com/o/abc")
    assert got["ok"] is True
    assert got["via"] == "short_link"
    assert got["note_id"] == NID
    assert got["xsec_token"] == TOKEN
    assert got["xsec_source"] == "app_share"


def test_a_full_url_that_already_carries_a_token_is_used_as_is(wire):
    carried = (f"https://www.xiaohongshu.com/discovery/item/{NID}"
               f"?xsec_token={TOKEN}&xsec_source=pc_search")
    got = xhs_read.obtain_token(carried)
    assert got["ok"] is True and got["via"] == "input_url"
    assert got["xsec_source"] == "pc_search"
    assert wire.calls == [], "no network needed when the token is already in hand"


# ---------------------------------------------------------------------------
# 6. token binding: wrong token is the same 404 as no token
# ---------------------------------------------------------------------------

def test_foreign_token_lands_on_404_and_is_not_a_read(wire):
    wire.on("/explore/" + NID, lambda url, **_: _reply(
        url, text=_html(_note_404_state()),
        final_url=f"https://www.xiaohongshu.com/404?source=/404/sec_Nmajizzd&redirectPath=..."))
    note = xhs_read.read_note(NID, OTHER_TOKEN)
    assert note["ok"] is False
    assert note["reason"] == "note_not_rendered_404"
    assert note["attempts"][0]["redirected_to_404"] is True
    assert note["needs"] and "配对" in note["needs"][0]


# ---------------------------------------------------------------------------
# 7. comments: what a guest really gets
# ---------------------------------------------------------------------------

def test_ssr_comments_are_parsed_when_present(wire):
    rows = [{"content": "第一条评论", "userInfo": {"nickname": "甲"}},
            {"content": "   ", "userInfo": {"nickname": "空评论"}},
            {"content": "第二条", "userInfo": {"nickname": "乙"}}]
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state(comments=rows))))
    note = xhs_read.read_note(NID, TOKEN)
    assert note["ok"] is True
    assert note["via"] == "note_ssr+comments"
    assert note["comments"] == [{"text": "第一条评论", "user": "甲"},
                                {"text": "第二条", "user": "乙"}]
    assert note["comments_reason"] is None


def test_comment_api_406_is_reported_as_a_boundary(wire):
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state())))
    wire.on("/api/sns/web/v2/comment/page",
            lambda url, **_: _reply(url, status=406, json_payload={"code": -1, "success": False}))
    note = xhs_read.read_note(NID, TOKEN)
    assert note["ok"] is True
    assert note["comments"] == []
    assert note["comments_reason"] == "http_406"
    assert note["comment_count"] == "4", "the count is public even when the rows are not"


def test_signed_comment_retry_reports_the_empty_risk_control_body(wire, no_sign):
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state())))
    wire.on("/api/sns/web/v2/comment/page", lambda url, **_: _reply(
        url, status=461,
        json_payload={"code": 0, "success": True, "msg": "成功", "data": {}}))
    note = xhs_read.read_note(NID, TOKEN, comments_signed=True)
    assert note["ok"] is True
    assert note["comments"] == []
    assert note["comments_reason"] == "comments_risk_control_empty"
    signed_calls = [c for c in wire.calls if "/comment/page" in c["url"]]
    assert any("X-s" in c["headers"] for c in signed_calls)


def test_comment_api_cannot_turn_a_200_shell_into_rows(wire):
    wire.on("/explore/" + NID, lambda url, **_: _reply(url, text=_html(_note_state())))
    wire.on("/api/sns/web/v2/comment/page", lambda url, **_: _reply(
        url, json_payload={"code": 0, "success": True, "data": {}}))
    note = xhs_read.read_note(NID, TOKEN)
    assert note["comments"] == []
    assert note["comments_reason"] == "comments_unavailable"


# ---------------------------------------------------------------------------
# 8. plumbing that the live run depends on
# ---------------------------------------------------------------------------

def test_initial_state_is_brace_matched_and_js_literals_become_json():
    blob = ('<script>window.__INITIAL_STATE__={"a":{"b":"}not-a-close"},"c":undefined,'
            '"d":new Set([1]),"e":new Map()}</script>')
    state = xhs_read._state(blob)
    assert state == {"a": {"b": "}not-a-close"}, "c": None, "d": [], "e": {}}


def test_gzip_and_deflate_bodies_are_decoded():
    payload = json.dumps({"code": 0, "msg": "压缩"}).encode("utf-8")
    assert xhs_read._decode_body(gzip.compress(payload), "gzip") == payload
    assert xhs_read._decode_body(b"plain", "") == b"plain"


def test_available_lists_sources_and_gated_answers():
    info = xhs_read.available()
    assert info["ok"] is True
    assert info["anonymous"] is True and info["cookies_read"] is False
    via = {row["via"] for row in info["token_sources"]}
    assert {"explore_ssr", "profile_ssr", "short_link", "search_api"} <= via
    assert info["gated"]["search_api"]["signed"].startswith("200 code=-101")


def test_search_body_is_signed_for_the_exact_path_that_is_sent(wire, monkeypatch):
    seen = {}

    def _sign(path, payload, *, timeout, proxy):
        seen["path"] = path
        seen["payload"] = payload
        return {"ok": True, "headers": {"X-s": "S", "X-t": "1"}, "reason": None}

    monkeypatch.setattr(xhs_read, "_sign", _sign)
    wire.on("/api/sns/web/v1/search/notes", lambda url, **_: _reply(url, json_payload={
        "code": 0, "data": {"items": []}}))
    found = xhs_read.search_notes("关键词", page=2, page_size=10)
    assert seen["path"] == "/api/sns/web/v1/search/notes"
    assert seen["payload"]["keyword"] == "关键词"
    assert seen["payload"]["page"] == 2 and seen["payload"]["page_size"] == 10
    assert found["ok"] is False and found["reason"] == "search_returned_no_items"


# ---------------------------------------------------------------------------
# 9. note_info: the "it answered 200 code:0 once" dead end, probed rather than assumed
# ---------------------------------------------------------------------------

def test_note_info_is_probed_and_reports_no_token(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text=_html({"feed": {"feeds": []}})))
    got = xhs_read.obtain_token(NID)
    assert got["ok"] is False
    probe = [a for a in got["attempts"] if a["via"] == "note_info"][-1]
    assert probe["status"] == 406
    assert probe["token_in_body"] is False
    assert probe["ok"] is False


def test_note_info_token_is_used_if_the_platform_ever_hands_one_out(wire):
    wire.on("https://www.xiaohongshu.com/explore", lambda url, **_: _reply(
        url, text=_html({"feed": {"feeds": []}})))
    wire.on("/api/sns/h5/v1/note_info", lambda url, **_: _reply(url, json_payload={
        "code": 0, "success": True,
        "data": {"note_list": [{"note_id": NID, "xsec_token": TOKEN}]}}))
    got = xhs_read.obtain_token(NID)
    assert got["ok"] is True
    assert got["via"] == "note_info"
    assert got["xsec_token"] == TOKEN
