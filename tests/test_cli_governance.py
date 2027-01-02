"""CLI governance tests: pass-through, timeout tree-kill, deprecated filtering."""
import json
import sys
import time

from agent_wholly_reach import cli
from agent_wholly_reach.channels import CHANNELS, by_name, platform_for

import pytest


@pytest.fixture(autouse=True)
def _assume_local_readiness(monkeypatch):
    """Governance tests exercise argument plumbing; host readiness lives in adapter_status tests."""
    monkeypatch.setattr(cli, 'assess_script', lambda *a, **k: {
        'status': 'READY', 'reason': 'test fixture', 'missing': [], 'evidence': []})
    monkeypatch.setattr(cli, 'assess_routes', lambda rows, *a, **k: (rows, []))


def _run(argv):
    return cli.main(argv)


def test_child_args_pass_through_after_double_dash(capsys):
    # --help proves the child received the pass-through tail verbatim.
    code = _run(["run", "adlicio_rate_limit", "--", "--help"])
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert "research_facebook_adlicio.py" in json.dumps(data)
    assert data["script"] == "research_facebook_adlicio.py"


def test_outer_option_does_not_swallow_child_args(capsys):
    # Regression: argparse REMAINDER used to drop everything after --platform.
    code = _run(["run", "adlicio_rate_limit", "--platform", "weibo", "--", "--help"])
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert "research_facebook_adlicio.py" in json.dumps(data)


def test_timeout_kills_child_and_reports_code(tmp_path, capsys):
    script = tmp_path / "sleep_probe.py"
    script.write_text("import time\nprint('started', flush=True)\ntime.sleep(30)\n", encoding="utf-8")
    started = time.time()
    code = _run(["run", str(script), "--timeout", "1"])
    elapsed = time.time() - started
    data = json.loads(capsys.readouterr().out)
    assert code == 2
    assert data["error"]["code"] == "TIMEOUT"
    assert data["returncode"] == 124
    assert elapsed < 15


def test_deprecated_channels_hidden_by_default(capsys):
    _run(["channels"])
    default = json.loads(capsys.readouterr().out)
    names = {c["name"] for c in default["channels"]}
    assert "x_search_rss_98" not in names
    assert "adlicio_rate_limit" in names
    _run(["channels", "--all"])
    everything = json.loads(capsys.readouterr().out)
    assert "x_search_rss_98" in {c["name"] for c in everything["channels"]}
    assert everything["count"] > default["count"]


def test_platform_for_uses_longest_prefix():
    assert platform_for("wechat_channels") == "wechat_channels"
    assert platform_for("wechat_mp_article") == "wechat_mp"
    assert platform_for("xhs_rednote") == "xiaohongshu"
    assert platform_for("qq_channel_comments") == "qq_channel"
    assert platform_for("bilibili_comments") == "bilibili"
    assert platform_for("x_public") == "x"


def test_no_duplicate_channel_names():
    names = [c.name for c in CHANNELS]
    assert len(names) == len(set(names))


def test_every_channel_script_name_is_a_python_file():
    for channel in CHANNELS:
        assert channel.script.endswith(".py"), channel.name


def test_read_output_items_collects_rows_from_files(tmp_path):
    # Several adapters write rows to files instead of stdout.
    route_dir = tmp_path / "x"
    route_dir.mkdir()
    (route_dir / "x-public-result.json").write_text(
        json.dumps({"replies": [{"id": "1", "text": "a"}, {"id": "2", "text": "b"}]}),
        encoding="utf-8",
    )
    items = cli._read_output_items(route_dir)
    assert [row["id"] for row in items] == ["1", "2"]


def test_read_output_items_ignores_broken_json(tmp_path):
    route_dir = tmp_path / "broken"
    route_dir.mkdir()
    (route_dir / "bad.json").write_text("{not json", encoding="utf-8")
    assert cli._read_output_items(route_dir) == []


def test_channel_name_normalises_to_platform():
    # read.resolve returns channel names; route chains are keyed by platform.
    from agent_wholly_reach import read, routes
    for url, channel in [
        ("https://www.douban.com/group/topic/1/", "douban_group_topic"),
        ("https://www.zhihu.com/question/1", "zhihu_answer_comments"),
        ("https://www.bilibili.com/video/BV1xx", "bilibili"),
    ]:
        resolved, _host = read.resolve(url)
        assert resolved == channel
        assert routes.chain_for(platform_for(resolved)), resolved
