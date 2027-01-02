"""Tests for the per-platform reader wiring inside `awr get`."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import agent_wholly_reach as pkg  # noqa: E402
from agent_wholly_reach import cli  # noqa: E402


def test_rows_from_zhihu_reader():
    result = {"ok": True, "answers": [{"id": "1", "author": "张三", "text": "回答正文",
                                       "voteup": 42}],
              "comments": [{"id": "c1", "text": "评论一句"}]}
    rows = cli._rows_from_reader("zhihu_read", result, "https://www.zhihu.com/question/1")
    assert len(rows) == 2
    assert rows[0]["kind"] == "post" and rows[0]["author"] == "张三"
    assert rows[0]["metrics"]["voteup"] == 42
    assert rows[1]["kind"] == "reply"
    assert rows[0]["source"] == "reader:zhihu_read"


def test_rows_from_xhs_reader():
    result = {"ok": True, "note_id": "abc", "title": "标题", "text": "笔记正文",
              "author": "作者", "likes": "8.4万", "comment_count": 6077, "comments": []}
    rows = cli._rows_from_reader("xhs_read", result, "https://www.xiaohongshu.com/explore/abc")
    assert len(rows) == 1
    assert rows[0]["title"] == "标题"
    assert rows[0]["metrics"]["comment_count"] == 6077
    assert rows[0]["source"] == "reader:xhs_read"


def test_rows_from_reader_ignores_empty_and_unknown():
    assert cli._rows_from_reader("zhihu_read", {"ok": True, "answers": []}, "u") == []
    assert cli._rows_from_reader("zhihu_read", {"answers": [{"id": "1", "text": ""}]}, "u") == []
    assert cli._rows_from_reader("mystery", {"text": "x"}, "u") == []


def _patch_router(monkeypatch, *, platform="zhihu"):
    """Make the adapter chain produce nothing so the reader stage is reached."""
    monkeypatch.setattr(cli, "_supports", lambda script, flag: flag == "--output-dir")
    monkeypatch.setattr(cli.proxy, "system_proxy", lambda: "")
    monkeypatch.setattr(cli, "_run_script",
                        lambda script, argv, timeout: {"ok": False,
                                                       "result": {"failure_category": "captcha_required"}})
    # Keep the bypass *enabled* (the reader stage sits behind `use_bypass`) but make the
    # transport ladder answer "nothing worked" so the test never touches the network.
    monkeypatch.setenv("AWR_BYPASS", "1")
    monkeypatch.setenv("AWR_NO_ESCALATE", "1")
    monkeypatch.setenv("AWR_NO_SIGN_REPLAY", "1")
    monkeypatch.setattr(cli.bypass_kernel, "fetch_with_bypass",
                        lambda *a, **k: {"ok": False, "via": "", "wall": None,
                                         "stop_reason": "NO_DATA", "chars": 0,
                                         "levels_tried": 0, "attempts": [],
                                         "egress_attempts": [], "url_variants": [],
                                         "reachability": {}}, raising=False)


def test_zhihu_reader_runs_when_chain_is_empty(tmp_path, monkeypatch):
    _patch_router(monkeypatch, platform="zhihu")
    calls = {}

    def fake_read_question(qid, **kwargs):
        calls["qid"] = qid
        return {"ok": True, "via": "daily", "answers": [{"id": "9", "author": "李四",
                                                         "text": "读到的回答", "voteup": 1}],
                "comments": [], "attempts": [{"route": "daily", "status": 200}]}

    module = types.SimpleNamespace(read_question=fake_read_question)
    monkeypatch.setitem(sys.modules, "agent_wholly_reach.zhihu_read", module)
    # `from . import zhihu_read` resolves against the *package* attribute.
    monkeypatch.setattr(pkg, "zhihu_read", module, raising=False)

    out = cli._do_get("https://www.zhihu.com/question/19550225", 5, "", str(tmp_path), 10)
    assert calls.get("qid") == "19550225"
    block = out.get("platform_reader") or {}
    assert block.get("reader") == "zhihu_read"
    assert block.get("ok") is True
    assert block.get("rows") == 1
    assert any(r.get("text") == "读到的回答" for r in out.get("items") or [])


def test_reader_error_does_not_break_get(tmp_path, monkeypatch):
    _patch_router(monkeypatch, platform="zhihu")

    def boom(*args, **kwargs):
        raise RuntimeError("reader exploded")

    monkeypatch.setattr(pkg, "zhihu_read",
                        types.SimpleNamespace(read_question=boom), raising=False)
    out = cli._do_get("https://www.zhihu.com/question/19550225", 5, "", str(tmp_path), 10)
    block = out.get("platform_reader") or {}
    assert block.get("reader") == "error"
    assert "reader exploded" in str(block.get("reason"))
    assert out.get("schema") == "awr-get-v1"


def test_xhs_reader_uses_url_token(tmp_path, monkeypatch):
    from agent_wholly_reach import url_router
    monkeypatch.setattr(url_router, "public_target", lambda url: None)
    monkeypatch.setenv("AWR_BYPASS", "1")
    monkeypatch.setattr(cli.bypass_kernel, "fetch_with_bypass",
                        lambda *a, **k: {"ok": False, "via": "", "wall": None,
                                         "stop_reason": "NO_DATA", "chars": 0, "levels_tried": 0,
                                         "attempts": [], "egress_attempts": [], "url_variants": [],
                                         "reachability": {}, "error": "offline"})
    _patch_router(monkeypatch, platform="xiaohongshu")
    seen = {}

    def fake_read_note(note_id, token="", **kwargs):
        seen["note_id"] = note_id
        seen["token"] = token
        return {"ok": True, "via": "note_ssr", "text": "笔记正文", "title": "t",
                "author": "a", "comments": []}

    monkeypatch.setitem(sys.modules, "agent_wholly_reach.xhs_read",
                        types.SimpleNamespace(read_note=fake_read_note))
    monkeypatch.setattr(pkg, "xhs_read",
                        types.SimpleNamespace(read_note=fake_read_note), raising=False)
    url = ("https://www.xiaohongshu.com/explore/6add80a5000000002c0204d2"
           "?xsec_token=ABfxD24QiigRwPic&xsec_source=pc_feed")
    out = cli._do_get(url, 5, "", str(tmp_path), 10)
    assert seen["note_id"] == "6add80a5000000002c0204d2"
    assert seen["token"] == "ABfxD24QiigRwPic"
    assert (out.get("platform_reader") or {}).get("rows") == 1
