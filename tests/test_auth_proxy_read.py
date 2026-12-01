"""Tests for the opt-in session store, proxy pool and URL dispatch.

All tests are offline: they use tmp_path and never touch the network or the real
user config.  Secrets must never appear in printed output.
"""
import json
import os

import pytest

from agent_wholly_reach import auth, proxy, read


# --------------------------------------------------------------------------- auth

def test_auth_roundtrip(tmp_path, monkeypatch):
    store = tmp_path / "auth.json"
    monkeypatch.setenv("AWR_AUTH_FILE", str(store))
    assert auth.status() == []
    auth.set_platform("weibo", cookie="SUB=abc; SUBP=def", headers={"Referer": "https://m.weibo.cn"})
    rows = auth.status()
    assert rows == [{"platform": "weibo", "present": True, "fields": ["cookie", "headers"]}]
    env = auth.env_for("weibo")
    assert env["AWR_SESSION_COOKIE"] == "SUB=abc; SUBP=def"
    assert json.loads(env["AWR_SESSION_HEADERS"])["Referer"] == "https://m.weibo.cn"
    assert auth.has("weibo") is True
    auth.clear_platform("weibo")
    assert auth.status() == []
    assert auth.has("weibo") is False


def test_auth_status_never_leaks_values(tmp_path, monkeypatch, capsys):
    store = tmp_path / "auth.json"
    monkeypatch.setenv("AWR_AUTH_FILE", str(store))
    auth.set_platform("xiaohongshu", cookie="secret-cookie-value")
    print(json.dumps(auth.status()))
    captured = capsys.readouterr().out
    assert "secret-cookie-value" not in captured
    assert "cookie" in captured


def test_auth_missing_file_is_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("AWR_AUTH_FILE", str(tmp_path / "nope.json"))
    assert auth.status() == []
    assert auth.env_for("weibo") == {}


# -------------------------------------------------------------------------- proxy

def test_proxy_roundtrip(tmp_path, monkeypatch):
    pool = tmp_path / "proxies.json"
    monkeypatch.setenv("AWR_PROXY_FILE", str(pool))
    assert proxy.list_pool() == []
    proxy.add("sg1", "http://user:pass@127.0.0.1:7890", "SG")
    rows = proxy.list_pool()
    assert len(rows) == 1
    assert rows[0]["name"] == "sg1"
    assert rows[0]["region"] == "SG"
    # credentials must never be printed
    assert "user" not in rows[0]["url"] and "pass" not in rows[0]["url"]
    picked = proxy.pick(name="sg1")
    assert picked["url"] == "http://user:pass@127.0.0.1:7890"
    assert proxy.pick(region="SG")["name"] == "sg1"
    assert proxy.pick(region="US") is None
    proxy.remove("sg1")
    assert proxy.list_pool() == []


def test_proxy_redact():
    assert proxy.redact("http://a:b@host:1") == "http://***:***@host:1"
    assert proxy.redact("socks5://host:1080") == "socks5://host:1080"


def test_apply_to_env_injects_proxy(monkeypatch):
    for key in ("HTTP_PROXY", "http_proxy", "https_proxy", "HTTPS_PROXY", "AWR_PROXY", "NO_PROXY", "no_proxy"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7890")
    env: dict = {}
    used = proxy.apply_to_env(env)
    assert used == "http://127.0.0.1:7890"
    assert env["HTTP_PROXY"] == "http://127.0.0.1:7890"
    assert env["HTTPS_PROXY"] == "http://127.0.0.1:7890"
    assert "127.0.0.1" in env["NO_PROXY"]


def test_apply_to_env_respects_existing(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:7890")
    env = {"HTTP_PROXY": "http://other:1"}
    proxy.apply_to_env(env)
    assert env["HTTP_PROXY"] == "http://other:1"


def test_system_proxy_returns_string(monkeypatch):
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "AWR_PROXY"):
        monkeypatch.delenv(key, raising=False)
    assert isinstance(proxy.system_proxy(), str)


def test_socks_opener_never_leaks_global_socket(monkeypatch):
    """If PySocks is absent the patch never happens; if present, cleanup restores it."""
    import socket
    before = socket.socket
    try:
        _opener, cleanup = proxy._opener("socks5://127.0.0.1:1")
    except RuntimeError:
        assert socket.socket is before
        return
    assert socket.socket is not before
    cleanup()
    assert socket.socket is before


# --------------------------------------------------------------------------- read

@pytest.mark.parametrize("url,expected", [
    ("https://weibo.com/123/abc", "weibo"),
    ("https://m.weibo.cn/detail/1", "weibo"),
    ("https://www.bilibili.com/video/BV1xx", "bilibili"),
    ("https://b23.tv/abc", "bilibili"),
    ("https://www.xiaohongshu.com/explore/1", "xiaohongshu"),
    ("https://xhslink.com/a/1", "xiaohongshu"),
    ("https://www.instagram.com/p/abc/", "instagram"),
    ("https://www.tiktok.com/@a/video/1", "tiktok"),
    ("https://www.reddit.com/r/a/comments/1", "reddit"),
    ("https://x.com/a/status/1", "x"),
    ("https://twitter.com/a/status/1", "x"),
    ("https://mp.weixin.qq.com/s/abc", "wechat_mp_article"),
    ("https://www.zhihu.com/question/1", "zhihu_answer_comments"),
    ("https://tieba.baidu.com/p/1", "tieba"),
    ("https://www.douyin.com/video/1", "douyin"),
    ("https://www.kuaishou.com/short-video/1", "kuaishou_amagi"),
])
def test_read_resolve_known(url, expected):
    match = read.resolve(url)
    assert match is not None
    assert match[0] == expected


def test_read_unknown_host():
    """Unknown hosts fall through to the generic article extractor, not to None.

    Changed 2026-11-29 when trafilatura was added as the last-resort route: a blog, docs
    page, wiki or forum no longer leaves `get` with nothing to do.
    """
    assert read.resolve("https://example.com/x") == ("generic_article", "example.com")
    assert read.host_of("not a url") == ""


def test_read_still_rejects_non_urls():
    """Strings that cannot be a URL must not reach the generic extractor.

    Note: a bare host like "example.com/no-scheme" IS accepted — resolve() prepends
    https:// for scheme-less input, which is deliberate so pasting a host works.
    """
    for junk in ("not a url", "", "://missing-scheme", "ftp://x/y", "   "):
        assert read.resolve(junk) is None, junk


def test_read_accepts_schemeless_hosts():
    """Pasting "host/path" without a scheme must work, via the generic route."""
    assert read.resolve("example.com/no-scheme") == ("generic_article", "example.com")
    assert read.resolve("example.com") == ("generic_article", "example.com")


def test_read_never_invents_channels():
    from agent_wholly_reach.channels import by_name
    for _url, (channel, _host) in [
        ("https://weibo.com/1", read.resolve("https://weibo.com/1")),
        ("https://b23.tv/x", read.resolve("https://b23.tv/x")),
    ]:
        assert by_name(channel) is not None
