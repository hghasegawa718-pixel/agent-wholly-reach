"""Offline regression tests covering P0/P1/security audit fixes."""
from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
import types
import zipfile
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PKG_ROOT / "scripts"


def test_windows_system_proxy_respects_proxy_enable_and_scheme(monkeypatch):
    from agent_wholly_reach import proxy as proxy_mod

    for var in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "AWR_PROXY",
                "https_proxy", "http_proxy", "all_proxy"):
        monkeypatch.delenv(var, raising=False)

    class _FakeKey:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    state = {"ProxyEnable": 0, "ProxyServer": "127.0.0.1:7890"}
    fake_winreg = types.SimpleNamespace(
        HKEY_CURRENT_USER=1,
        OpenKey=lambda root, path: _FakeKey(),
        QueryValueEx=lambda key, name: (state[name], 1),
    )
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)
    monkeypatch.setattr(proxy_mod.os, "name", "nt")

    # Disabled proxy must NOT be returned even when ProxyServer is stale
    assert proxy_mod.system_proxy() == ""

    # Enabled scheme map prefers https over http
    state.update({"ProxyEnable": 1, "ProxyServer": "http=127.0.0.1:8080;https=127.0.0.1:8443"})
    assert proxy_mod.system_proxy() == "http://127.0.0.1:8443"

    # Enabled socks= maps to socks5://
    state.update({"ProxyEnable": 1, "ProxyServer": "socks=127.0.0.1:1080"})
    assert proxy_mod.system_proxy() == "socks5://127.0.0.1:1080"


def test_proxy_redact_strips_password_and_user_only_tokens():
    from agent_wholly_reach import proxy as proxy_mod

    assert "s3cr3t" not in proxy_mod.redact("http://alice:s3cr3t@10.2.3.4:8080")
    assert "alice" not in proxy_mod.redact("http://alice:s3cr3t@10.2.3.4:8080")
    assert "tok999" not in proxy_mod.redact("http://tok999@10.2.3.4:8080")
    assert proxy_mod.redact("http://127.0.0.1:7890") == "http://127.0.0.1:7890"


def test_doctor_handles_stored_credentials_without_crash(tmp_path, monkeypatch):
    from agent_wholly_reach import auth as auth_mod
    from agent_wholly_reach import doctor as doctor_mod

    store = tmp_path / "auth.json"
    monkeypatch.setenv("AWR_AUTH_FILE", str(store))
    importlib.reload(auth_mod)
    auth_mod.set_platform("wechat_mp", cookie="wap_sid2=TOPSECRET_COOKIE_VAL")

    rows = doctor_mod.checks()
    row = next(c for c in rows if c["name"] == "credential platforms")
    assert row["ok"] is True
    assert "wechat_mp" in row["detail"]
    assert "TOPSECRET_COOKIE_VAL" not in row["detail"]


def test_walls_empty_filter_text_does_not_crash():
    from agent_wholly_reach import cli as cli_mod

    out = cli_mod._render_walls_text([], {"solved": 0, "partial": 0, "blocked": 0})
    assert "无匹配平台" in out


def test_with_status_normalizes_lowercase_boundary_code():
    from agent_wholly_reach.cli import with_status

    out = with_status({"ok": False, "error": {"code": "login_required"}})
    assert out["error"]["code"] == "LOGIN_REQUIRED"
    assert out["status"] == "empty"


@pytest.mark.parametrize("bad_url", [
    "http://127.0.0.1/admin",
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.1/secret",
    "http://192.168.1.1/",
    "http://localhost:8080/status",
    "http://service.internal/metrics",
    "http://printer.local/",
    "http://[::1]/",
])
def test_read_resolve_blocks_ssrf_targets(bad_url):
    from agent_wholly_reach import read as read_mod

    assert read_mod.resolve(bad_url) is None


def test_read_resolve_strips_whitespace_and_mobile_x_lists():
    from agent_wholly_reach import read as read_mod

    assert read_mod.resolve("  https://mobile.twitter.com/i/lists/123456789  ") == (
        "x_list_public", "mobile.twitter.com"
    )
    assert read_mod.resolve("https://m.x.com/i/lists/987654321") == (
        "x_list_public", "m.x.com"
    )


def test_routes_weibo_base62_youtube_live_and_platform_coverage():
    from agent_wholly_reach import routes

    # Weibo Base62 bid with trailing slash -> positive numeric mid
    mid = routes.weibo_mid("https://weibo.com/2803301701/Oz8aB1cDe/")
    assert mid.isdigit() and len(mid) >= 14
    assert routes.weibo_mid("https://m.weibo.cn/detail/5081234567890123/") == "5081234567890123"

    # YouTube /live/, /embed/, /v/
    assert routes.youtube_id("https://www.youtube.com/live/dQw4w9WgXcQ?si=abc") == "dQw4w9WgXcQ"
    assert routes.youtube_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert routes.youtube_id("https://www.youtube.com/v/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    # x_list_id must reject non-X hosts
    assert routes.x_list_id("https://example.com/i/lists/123456") == ""
    assert routes.x_list_id("https://mobile.twitter.com/i/lists/123456") == "123456"

    # Domestic platforms routed
    for plat in ("dianping", "xianyu", "amap", "jd", "taobao"):
        assert plat in routes.PLATFORM_ROUTES and routes.PLATFORM_ROUTES[plat]


def test_evidence_bluesky_preserves_kind_and_single_unidentified_count(tmp_path):
    from agent_wholly_reach import evidence

    receipt = {
        "schema": "research-bluesky-public-v1",
        "items": [
            {"id": "at://did:plc:1/app.bsky.feed.post/a", "kind": "post", "text": "root"},
            {"id": "at://did:plc:2/app.bsky.feed.post/b", "kind": "reply", "text": "reply"},
            {"kind": "reply", "text": "missing id"},
        ],
    }
    (tmp_path / "bluesky-public-result.json").write_text(
        json.dumps(receipt), encoding="utf-8"
    )
    ev = evidence.read_route("bluesky_public", tmp_path)
    assert len(ev.rows) == 2
    assert {i["kind"] for i in ev.rows} == {"post", "reply"}
    assert ev.unidentified == 1


def test_cli_flag_in_help_matches_exact_option_boundaries():
    from agent_wholly_reach import cli as cli_mod

    help_text = "usage: tool [--post-id POST_ID] [--url URL]\n"
    assert cli_mod._flag_in_help("--post-id", help_text) is True
    assert cli_mod._flag_in_help("--post", help_text) is False
    assert cli_mod._flag_in_help("--url", help_text) is True


def test_compact_items_prevents_filename_collisions(tmp_path):
    from agent_wholly_reach import cli as cli_mod

    envp = {
        "ok": True,
        "output_dir": str(tmp_path),
        "items": [
            {"id": "same/id", "text": "A" * 2500},
            {"id": "same:id", "text": "B" * 2500},
        ],
    }
    out = cli_mod.compact_items(envp, preview_chars=100)
    f0 = Path(out["items"][0]["text_full_file"])
    f1 = Path(out["items"][1]["text_full_file"])
    assert f0 != f1
    assert f0.read_text(encoding="utf-8") == "A" * 2500
    assert f1.read_text(encoding="utf-8") == "B" * 2500


def test_non_terminal_route_error_allows_fallback(tmp_path, monkeypatch):
    from agent_wholly_reach import cli as cli_mod
    from agent_wholly_reach import evidence
    from agent_wholly_reach import routes

    r_chain = routes.chain_for("reddit")
    second_channel = r_chain[1].channel
    fname, schema, groups = evidence.CONTRACTS[second_channel]
    list_key = groups[0][0]
    calls = []

    def fake_run(script, argv, timeout):
        calls.append(script)
        out_dir = Path(argv[argv.index("--output-dir") + 1])
        out_dir.mkdir(parents=True, exist_ok=True)
        if len(calls) == 1:
            return {"ok": False, "stdout": {"stop_reason": "NETWORK_ERROR"}}
        (out_dir / fname).write_text(
            json.dumps({"schema": schema, list_key: [{"id": "c1", "text": "fallback ok"}]}),
            encoding="utf-8",
        )
        return {"ok": True, "stdout": {}}

    monkeypatch.setattr(cli_mod, "_run_script", fake_run)
    monkeypatch.setattr(cli_mod, "_supports", lambda script, flag: True)
    monkeypatch.setattr(cli_mod, "_url_flag", lambda script: "--url")
    monkeypatch.setattr(cli_mod, "_try_platform_adapters",
                        lambda *a, **k: {"tried": [], "items": [], "documents": []})

    res = cli_mod._do_get(
        "https://www.reddit.com/r/python/comments/abc123/test/",
        deep=True, max_items=5,
        proxy_url="",
        out_dir=str(tmp_path),
        timeout=30,
        budget=60,
    )
    assert len(calls) >= 2
    assert res["ok"] is True
    assert res["items"][0]["text"] == "fallback ok"


@pytest.mark.parametrize('deep', [False, True])
def test_reddit_denial_stops_the_object(tmp_path, monkeypatch, deep):
    from agent_wholly_reach import cli
    calls = []
    def denied(script, argv, timeout):
        calls.append(script)
        return {'ok': False, 'stdout': {'stop_reason':'ACCESS_DENIED'}}
    monkeypatch.setattr(cli, '_run_script', denied)
    monkeypatch.setattr(cli, '_try_platform_adapters',
                        lambda *a, **k: {"tried": [], "items": [], "documents": []})
    result = cli._do_get('https://www.reddit.com/r/python/comments/abc123/test/', 5, '', str(tmp_path), 30, deep=deep)
    assert len(calls) == 1 and not result['ok']
    assert result['stop_reason'] == 'ACCESS_DENIED'


def test_result_cache_default_root_is_outside_package(monkeypatch):
    from agent_wholly_reach import result_cache

    monkeypatch.delenv("AWR_CACHE_DIR", raising=False)
    root = result_cache.cache_root().resolve()
    assert not str(root).startswith(str((PKG_ROOT / "assets").resolve()))


def test_generic_article_ssrf_guard():
    sys.path.insert(0, str(SCRIPTS_DIR))
    import research_generic_article as ga

    assert ga.is_safe_public_url("https://example.com/article") is True
    assert ga.is_safe_public_url("http://127.0.0.1/secret") is False
    assert ga.is_safe_public_url("http://169.254.169.254/latest/meta-data/") is False
    assert ga.is_safe_public_url("http://localhost:8000") is False
    assert ga.is_safe_public_url("file:///etc/passwd") is False


def test_xhs_guest_comments_extract_comment_items_no_duplication():
    sys.path.insert(0, str(SCRIPTS_DIR))
    import research_xhs_comments_guest as xcg

    flat_payload = {
        "note_id": "n1",
        "comments": [
            {"id": "c1", "body": "hello", "author": "u1", "likes": 3},
            {"id": "c2", "body": "world", "author": "u2", "likes": 1},
            {"id": "c1", "body": "dup", "author": "u1", "likes": 3},
        ],
    }
    rows = xcg.extract_comment_items(flat_payload)
    assert [r["id"] for r in rows] == ["xhs:n1:c1", "xhs:n1:c2"]

    grouped_payload = {
        "note_id": "",
        "comments": [
            {"source_note": "n2", "source_title": "T",
             "items": [{"id": "g1", "body": "ok", "author": "u3", "likes": 5}]},
        ],
    }
    grows = xcg.extract_comment_items(grouped_payload)
    assert len(grows) == 1 and grows[0]["id"] == "xhs:n2:g1"


def test_safe_extract_blocks_zipslip(tmp_path):
    sys.path.insert(0, str(SCRIPTS_DIR))
    import _safe_extract

    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../escape.txt", "pwned")

    dest = tmp_path / "out"
    with pytest.raises(ValueError, match="unsafe_zip_member"):
        _safe_extract.safe_extract_zip(evil_zip, dest)
    assert not (tmp_path / "escape.txt").exists()


def test_release_manifest_strict_utf8_without_bom():
    manifest = PKG_ROOT / "release-manifest.json"
    raw = manifest.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "UTF-8 BOM must not be present"
    doc = json.loads(raw.decode("utf-8"))
    assert isinstance(doc, dict)


@pytest.mark.external_live
def test_wechat_mp_comments_never_silently_reads_external_auth(tmp_path):
    script = _paths.find_script(SCRIPTS_DIR, "research_wechat_mp_comments.py")
    env = dict(os.environ)
    env.pop("AWR_SESSION_COOKIE", None)
    env["USERPROFILE"] = str(tmp_path)
    env["HOME"] = str(tmp_path)
    # Plant a fake ~/.codex auth file; adapter must ignore it unless passed explicitly
    fake = tmp_path / ".codex" / "agent-wholly-reach" / "auth.json"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text(json.dumps({"wechat_mp": {"cookie": "wap_sid2=SHOULD_NOT_READ"}}), encoding="utf-8")

    out_dir = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, str(script), "--url", "https://mp.weixin.qq.com/s/test123",
         "--output-dir", str(out_dir)],
        capture_output=True, text=True, encoding="utf-8", env=env, timeout=30,
    )
    assert proc.returncode == 2
    receipt = json.loads((out_dir / "wechat-mp-comments-result.json").read_text(encoding="utf-8"))
    assert receipt["status"] == "needs_auth"
    assert receipt["cookies_read"] is False


def test_verify_injects_stored_cookie_on_probe(tmp_path, monkeypatch):
    from agent_wholly_reach import auth as auth_mod
    from agent_wholly_reach import cli as cli_mod

    store = tmp_path / "auth.json"
    monkeypatch.setenv("AWR_AUTH_FILE", str(store))
    importlib.reload(auth_mod)
    auth_mod.set_platform("wechat_mp", cookie="wap_sid2=TEST_SESSION_123")

    captured = {}

    def fake_run_script(script, argv, platform=None, authorized=False, timeout=90, proxy_url=""):
        captured.update({"script": script, "argv": argv, "platform": platform, "authorized": authorized})
        out_dir = Path(argv[argv.index("--output-dir") + 1])
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "wechat-mp-comments-result.json").write_text(
            json.dumps({"status": "ok", "items": [{"id": "1", "text": "hi"}]}),
            encoding="utf-8",
        )
        return {"ok": True, "stdout": {"status": "ok"}}

    monkeypatch.setattr(cli_mod, "_run_script", fake_run_script)
    ns = types.SimpleNamespace(platform="wechat_mp", url="https://mp.weixin.qq.com/s/abc",
                               out="", timeout=30, proxy="")
    rc = cli_mod._cmd_verify(ns)
    assert rc == 0
    assert captured["platform"] == "wechat_mp"
    assert captured["authorized"] is True
    assert captured["script"] == "research_wechat_mp_comments.py"
