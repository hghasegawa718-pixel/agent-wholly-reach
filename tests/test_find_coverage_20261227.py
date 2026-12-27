import json
from unittest import mock

from agent_wholly_reach import cli, bypass_kernel as bk


def test_all_registered_platforms_are_covered():
    available = set(bk.available_platforms())
    native = set(cli._FIND_BUILTIN) | set(cli._FIND_HTTP_SEARCH)
    reader_only = set(cli._FIND_READER_ONLY)
    assert available <= native | reader_only
    assert not (native & reader_only)
    assert cli._FIND_DEFAULT == "all"
    for name in ("amap", "youtube", "x", "tiktok", "xueqiu", "tieba", "xiaohongshu"):
        assert name in cli._FIND_BUILTIN


def test_default_find_expands_to_every_registered_platform(capsys):
    calls = []
    def fake_one(plat, query, limit, city, order, timeout, proxy_url, base_out):
        calls.append(plat)
        return [], {"platform": plat, "status": "empty", "count": 0,
                    "stop_reason": "EMPTY", "elapsed_seconds": 0.0}
    with mock.patch.object(cli, "_find_one_platform", side_effect=fake_one):
        cli.main(["find", "静音键盘", "--format", "json"])
    out = json.loads(capsys.readouterr().out)
    assert set(out["platforms"]) == set(bk.available_platforms())
    assert set(calls) == set(bk.available_platforms())


def test_reader_only_platform_uses_reader_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(bk, "search_via_reader", lambda *a, **k: {
        "ok": True, "via": "test_reader", "items": [{"title": "Boss job", "url": "https://www.zhipin.com/job/1"}]
    })
    hits, summary = cli._find_one_platform("boss", "test", 5, "北京", "default", 10, "", tmp_path)
    assert hits
    assert summary["adapter"] is False
    assert summary["reader_only"] is True
    assert summary["fallback_used"] == "test_reader"
    assert summary["status"] == "ok"
