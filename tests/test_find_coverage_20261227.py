import json
import subprocess
from pathlib import Path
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
    with mock.patch.object(cli, "_find_aggregate", side_effect=fake_one):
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


def test_each_find_invocation_gets_a_fresh_output_dir(monkeypatch, tmp_path, capsys):
    seen = []
    def fake_one(plat, query, limit, city, order, timeout, proxy_url, base_out):
        seen.append(Path(base_out))
        return [], {"platform": plat, "status": "empty", "count": 0,
                    "stop_reason": "EMPTY", "elapsed_seconds": 0.0}
    monkeypatch.setattr(cli, "_find_aggregate", fake_one)
    for _ in range(2):
        cli.main(["find", "同一个查询", "--platforms", "bilibili", "--out", str(tmp_path), "--format", "json"])
        capsys.readouterr()
    assert len(seen) == 2 and seen[0] != seen[1]
    assert all(p.is_dir() and p.parent == tmp_path for p in seen)


def test_run_fallback_chain_consumes_bilibili_wbi_receipt(monkeypatch, tmp_path):
    calls = []
    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        receipt = {
            "schema": "research-bilibili-wbi-search-v1", "status": "ok", "stop_reason": None,
            "videos": [{"bvid": "BV1xx411c7mD", "aid": 1, "title": "fallback row", "author": "u",
                        "description": "desc", "url": "https://www.bilibili.com/video/BV1xx411c7mD",
                        "play": 2, "likes": 1, "published_at": 1}],
        }
        (out / "bilibili-wbi-search-result.json").write_text(json.dumps(receipt, ensure_ascii=False), encoding="utf-8")
        stdout = json.dumps({"schema": "research-bilibili-wbi-search-v1", "status": "ok",
                             "videos_returned": 1, "stop_reason": None})
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")
    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    res = cli._run_fallback_chain("bilibili", "", str(tmp_path), 30, query="q", mode="search")
    assert len(calls) == 1 and any(Path(str(part)).name == "research_bilibili_wbi_search.py" for part in calls[0])
    assert res["tried"] and res["tried"][0]["ok"] is True and res["tried"][0]["rows"] == 1
    assert len(res["items"]) == 1
    row = res["items"][0]
    assert row["id"] == "BV1xx411c7mD" and row["kind"] == "search_hit" and row["source"] == "bilibili"
    assert row["via"] == "platform_fallback_chain"
    assert row["url"] == "https://www.bilibili.com/video/BV1xx411c7mD"


def test_bilibili_partial_receipt_keeps_partial_status_in_find(monkeypatch, tmp_path):
    def fake_spawn(cmd, env, timeout):
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        receipt = {
            "schema": "research-bilibili-wbi-search-v1", "status": "partial",
            "stop_reason": "anti_bot_voucher", "videos_returned": 1,
            "videos": [{"bvid": "BV1part411c7m", "aid": 9, "title": "partial row", "author": "u",
                        "url": "https://www.bilibili.com/video/BV1part411c7m", "description": "d",
                        "play": 3, "likes": 1, "published_at": 1}],
        }
        (out / "bilibili-wbi-search-result.json").write_text(json.dumps(receipt, ensure_ascii=False), encoding="utf-8")
        return 0, "", "", False
    monkeypatch.setattr(cli, "_spawn", fake_spawn)
    hits, summary = cli._find_one_platform("bilibili", "q", 5, "", "pubdate", 10, "", tmp_path)
    assert len(hits) == 1 and hits[0]["id"] == "BV1part411c7m"
    assert summary["status"] == "partial"
    assert summary["stop_reason"] == "PLATFORM_BLOCKED"
    assert summary["count"] == 1
