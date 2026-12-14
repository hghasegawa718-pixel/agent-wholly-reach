"""Tests for signature-free platform endpoints (douyin app feed)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_wholly_reach import plain_api  # noqa: E402

TARGET = "7665930064613199114"

AWEME_PAYLOAD = {
    "status_code": 0,
    "aweme_list": [
        {
            "aweme_id": "7709678327996696059",
            "desc": "推荐流里的另一条",
            "author": {"nickname": "别人"},
            "statistics": {"digg_count": 5},
        },
        {
            "aweme_id": TARGET,
            "desc": "目标视频：我把脚本交给 Agent 跑完了",
            "author": {"nickname": "鱼亦乐."},
            "statistics": {"digg_count": 7272, "comment_count": 178, "share_count": 2922},
        },
    ],
}


def test_aweme_rows_parse():
    rows = plain_api._aweme_rows(AWEME_PAYLOAD)
    assert len(rows) == 2
    target = [r for r in rows if r["id"] == TARGET][0]
    assert target["author"] == "鱼亦乐."
    assert target["metrics"]["digg_count"] == 7272
    assert target["source"] == "plain_api:douyin_mobile_feed"


def test_target_aweme_is_first(monkeypatch):
    monkeypatch.setattr(plain_api, "_request_json",
                        lambda url, **k: {"ok": True, "status": 200, "bytes": 459015,
                                          "json": AWEME_PAYLOAD, "url": url})
    result = plain_api.douyin_detail(TARGET)
    assert result["ok"] is True
    assert result["matched"] is True
    assert result["recommended_count"] == 1
    assert result["rows"][0]["id"] == TARGET


def test_primary_failure_falls_back_to_secondary(monkeypatch):
    calls = []

    def fake(url, **kwargs):
        calls.append(url)
        if "api5-normal" in url:
            return {"ok": False, "status": 403, "bytes": 46,
                    "error": "ARGUS_BLOCKED", "url": url}
        return {"ok": True, "status": 200, "bytes": 443215, "json": AWEME_PAYLOAD, "url": url}

    monkeypatch.setattr(plain_api, "_request_json", fake)
    result = plain_api.douyin_detail(TARGET)
    assert result["ok"] is True
    assert len(calls) == 2 and "snssdk" in calls[1]
    assert result["attempts"][0]["error"] == "ARGUS_BLOCKED"


def test_all_endpoints_blocked_reports_reason(monkeypatch):
    monkeypatch.setattr(plain_api, "_request_json",
                        lambda url, **k: {"ok": False, "status": 403, "bytes": 46,
                                          "error": "ARGUS_BLOCKED", "url": url})
    result = plain_api.douyin_detail(TARGET)
    assert result["ok"] is False
    assert result["reason"] == "ARGUS_BLOCKED"
    assert len(result["attempts"]) == 2


def test_non_matching_payload_keeps_recommendations(monkeypatch):
    payload = {"status_code": 0, "aweme_list": AWEME_PAYLOAD["aweme_list"][:1]}
    monkeypatch.setattr(plain_api, "_request_json",
                        lambda url, **k: {"ok": True, "status": 200, "bytes": 1000,
                                          "json": payload, "url": url})
    result = plain_api.douyin_detail(TARGET)
    assert result["ok"] is True
    assert result["matched"] is False
    assert result["rows"][0]["id"] != TARGET


def test_status_code_nonzero_is_failure(monkeypatch):
    payload = {"status_code": 2154, "aweme_list": []}
    monkeypatch.setattr(plain_api, "_request_json",
                        lambda url, **k: {"ok": False, "status": 200, "bytes": 40,
                                          "error": "status_code=2154", "json": payload, "url": url})
    result = plain_api.douyin_detail(TARGET)
    assert result["ok"] is False
    assert "2154" in str(result["reason"])


@pytest.mark.parametrize("text,expected", [
    ("Blocked by ArgusSecurityPlugin Uifid Not Found", "ARGUS_BLOCKED"),
    ("请完成安全验证", "CAPTCHA"),
    ("Forbidden", "HTTP_403"),
    ("", "HTTP_ERROR"),
])
def test_classify(text, expected):
    assert plain_api._classify(text) == expected


def test_run_dispatch_and_unknown_platform():
    assert plain_api.run("douyin", aweme_id=TARGET)["via"] == "douyin_mobile_feed"
    unknown = plain_api.run("myspace")
    assert unknown["ok"] is False
    assert unknown["reason"] == "no_plain_endpoint_for_platform"


def test_available_reports_anonymous():
    report = plain_api.available()
    assert "douyin" in report["platforms"]
    assert report["anonymous"] is True and report["cookies_read"] is False


def test_request_json_parses_real_shape(monkeypatch):
    class FakeResponse:
        status = 200

        def read(self, _n=None):
            return json.dumps(AWEME_PAYLOAD).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class FakeOpener:
        def open(self, request, timeout=None):
            return FakeResponse()

    monkeypatch.setattr(plain_api.urllib.request, "build_opener",
                        lambda *a, **k: FakeOpener())
    result = plain_api._request_json("https://example.invalid/feed")
    assert result["ok"] and result["status"] == 200
    assert result["json"]["status_code"] == 0
