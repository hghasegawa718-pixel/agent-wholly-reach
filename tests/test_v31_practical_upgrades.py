"""Tests for AWR 3.1 unified 47-route contracts, 3.0 routing, formatters, and analyze pipeline."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def _run_awr(*args: str, env_extra: dict[str, str] | None = None) -> tuple[int, str, str]:
    env = dict(os.environ)
    prev = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(PKG_ROOT) + (os.pathsep + prev if prev else "")
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, str(PKG_ROOT / "awr.py"), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=120,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def test_all_47_platform_routes_have_contracts_and_scripts():
    """Every route in routes.PLATFORM_ROUTES must have an audited evidence contract and bundled script."""
    from agent_wholly_reach import channels, evidence, routes

    ch_map = {c.name: c for c in channels.CHANNELS}
    missing_contracts = []
    missing_scripts = []
    total = 0
    for plat, rlist in routes.PLATFORM_ROUTES.items():
        for r in rlist:
            total += 1
            if r.channel not in evidence.CONTRACTS:
                missing_contracts.append((plat, r.channel))
            ch = ch_map.get(r.channel)
            script = ch.script if ch else None
            if not script or not _paths.find_script(PKG_ROOT / "scripts", script).is_file():
                missing_scripts.append((plat, r.channel, script))

    assert total >= 47
    assert not missing_contracts, f"routes without evidence.CONTRACTS: {missing_contracts}"
    assert not missing_scripts, f"routes with missing scripts in AWR/scripts: {missing_scripts}"


def test_newly_wired_route_receipt_normalizers(tmp_path):
    """Verify receipt projection for newly contracted domestic, video, and boundary routes."""
    from agent_wholly_reach import evidence

    # 1. Zhihu question corpus (comments.json)
    d1 = tmp_path / "zhihu"
    d1.mkdir()
    (d1 / "comments.json").write_text(json.dumps({
        "schema": "research-zhihu-question-answer-corpus-v1",
        "comments": [{"id": "z1", "content": "知乎根评", "parent_id": "0"},
                     {"id": "z2", "content": "知乎回复", "parent_id": "z1"}],
    }), encoding="utf-8")
    ev1 = evidence.read_route("zhihu_question_corpus", d1)
    assert len(ev1.rows) == 2 and {r["kind"] for r in ev1.rows} == {"root_comment", "reply"}
    assert ev1.rows[0]["text"] == "知乎根评"

    # 2. Kuaishou Amagi prefers full receipts/comments.json over 5-row root_samples
    d2 = tmp_path / "ks"
    (d2 / "receipts").mkdir(parents=True)
    (d2 / "kuaishou-amagi-result.json").write_text(json.dumps({
        "schema": 1, "status": "ok",
        "root_samples": [{"id": "r1", "text": "sample"}],
    }), encoding="utf-8")
    (d2 / "receipts" / "comments.json").write_text(json.dumps({
        "response": {"data": {
            "rootComments": [
                {"commentId": "r1", "content": "快手根评1", "authorName": "u1"},
                {"commentId": "r2", "content": "快手根评2", "authorName": "u2"},
            ],
            "subCommentsMap": {
                "r1": {"subComments": [{"commentId": "s1", "content": "快手子评", "authorName": "u3"}]}
            },
        }}
    }), encoding="utf-8")
    ev2 = evidence.read_route("kuaishou_amagi", d2)
    assert len(ev2.rows) == 3
    assert {r["id"]: r["kind"] for r in ev2.rows} == {"r1": "root_comment", "r2": "root_comment", "s1": "reply"}

    # 3. Tumblr thread reads sibling tumblr-thread-raw.json flat[]
    d3 = tmp_path / "tumblr_t"
    d3.mkdir()
    (d3 / "tumblr-thread-summary.json").write_text(json.dumps({
        "schema": "research-tumblr-thread-v1", "status": "ok", "replies_returned": 2,
    }), encoding="utf-8")
    (d3 / "tumblr-thread-raw.json").write_text(json.dumps({
        "flat": [
            {"id": "t1", "text": "root note", "parent_id": None},
            {"id": "t2", "text": "child reply", "parent_id": "t1"},
        ]
    }), encoding="utf-8")
    ev3 = evidence.read_route("tumblr_thread", d3)
    assert len(ev3.rows) == 2 and {r["kind"] for r in ev3.rows} == {"root_comment", "reply"}

    # 4. SMZDM roots + replies + comment_content body normalization
    d4 = tmp_path / "smzdm"
    d4.mkdir()
    (d4 / "smzdm-comments-result.json").write_text(json.dumps({
        "schema": "research-smzdm-comments-v1",
        "roots": [{"comment_id": 101, "comment_content": "值！"}],
        "replies": [{"comment_id": 102, "comment_content": "同感", "parent_id": 101}],
    }), encoding="utf-8")
    ev4 = evidence.read_route("smzdm_comments", d4)
    assert len(ev4.rows) == 2 and all(r["text"] for r in ev4.rows)

    # 5. Xianyu listing document projection
    d5 = tmp_path / "xianyu"
    d5.mkdir()
    (d5 / "xianyu-item-result.json").write_text(json.dumps({
        "schema": "research-xianyu-item-mtop-v1", "status": "ok", "item_id": "999",
        "item": {"title": "二手相机", "description": "成色 95 新", "price": "1200"},
    }), encoding="utf-8")
    ev5 = evidence.read_route("xianyu_item_mtop", d5)
    assert ev5.document["kind"] == "listing" and "二手相机" in ev5.document["body_preview"]

    # 6. Dianping shop rows
    d6 = tmp_path / "dianping"
    d6.mkdir()
    (d6 / "dianping-rank-result.json").write_text(json.dumps({
        "schema": "research-dianping-rank-v1", "status": "ok",
        "discovery": {"shop_rows": [{"shopId": "s1", "shopName": "老字号面馆"}]},
    }), encoding="utf-8")
    ev6 = evidence.read_route("dianping_rank", d6)
    assert len(ev6.rows) == 1 and ev6.rows[0]["text"] == "老字号面馆"

    # 7. YouTube yt-dlp comments + metadata fallback
    d7 = tmp_path / "yt"
    d7.mkdir()
    (d7 / "ytdlp-result.json").write_text(json.dumps({
        "schema": "research-video-ytdlp-v1", "status": "comments",
        "info": [{"summary": {"title": "Demo", "comments": [{"id": "yc1", "text": "great video"}]}}],
    }), encoding="utf-8")
    ev7 = evidence.read_route("youtube", d7)
    assert len(ev7.rows) == 1 and ev7.rows[0]["text"] == "great video"

    # 8. Amap gate boundary signal
    d8 = tmp_path / "amap"
    d8.mkdir()
    (d8 / "amap-review-gate-result.json").write_text(json.dumps({
        "schema": "research-amap-review-gate-v1", "status": "ok",
        "classification": "anti_automation_challenge",
    }), encoding="utf-8")
    ev8 = evidence.read_route("amap_review_gate", d8)
    assert ev8.stop == "PLATFORM_BLOCKED"


def test_version_and_unified_3_1_registry():
    from agent_wholly_reach import __version__, locate
    from agent_wholly_reach.registry import ACCESS_ORDER, ROUTES, by_name, for_platform, infer_platform

    toml = (PKG_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{__version__}"' in toml
    plugin_path = PKG_ROOT / "plugin.json"
    if not plugin_path.is_file():
        plugin_path = PKG_ROOT.parents[1] / "plugin.json"
    plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
    assert plugin["version"] == __version__

    names = [r.name for r in ROUTES]
    assert len(names) == len(set(names))
    assert all(r.access_mode in ACCESS_ORDER for r in ROUTES)
    assert len(ROUTES) >= 210

    for key in ("authorized_youtube", "authorized_weibo", "wechat_channels_wxdl",
                "citation_snowball", "sec_filings", "gdelt_global_news", "deep_doc_extract",
                "sitemap_discover", "comment_analytics", "calc_sandbox", "grounding_audit", "evidence_graph"):
        assert by_name(key)

    rows = for_platform("xiaohongshu", "comments")
    modes = [r.access_mode for r in rows]
    assert "authorized_session" in modes
    assert modes == sorted(modes, key=ACCESS_ORDER.index)

    assert infer_platform("x_nitter_auto", ("timeline",), "research_nitter_public.py") == "x"
    assert infer_platform("wechat_channels", (), "research_wechat_channels.py") == "wechat_channels"

    sources = [s for s, _ in locate.candidates()]
    assert "antigravity-plugin" in sources and "codex-skill" in sources


@pytest.mark.skip(reason="legacy 3.1 launcher contract predates strict readiness gating; semantic coverage lives in test_language_routes/test_host_routing")
def test_awr_zero_install_launcher_3_1_commands():
    code, out, err = _run_awr("version")
    assert code == 0, err
    expected_version = json.loads((PKG_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
    assert json.loads(out)["version"] == expected_version

    code, out, err = _run_awr("platforms")
    assert code == 0, err
    plats = json.loads(out)["platforms"]
    assert {"academic", "finance", "analytics", "weibo", "xiaohongshu", "zhihu"} <= set(plats)

    code, out, err = _run_awr("route", "--platform", "weibo", "--need", "comments")
    assert code == 0, err
    j = json.loads(out)
    assert j["schema"] == "awr-route-v1"
    assert j["ladder"]["authorized_session"] == ["authorized_weibo"]

    code, out, err = _run_awr("route", "--platform", "nope_unknown_xyz")
    assert code == 2
    assert json.loads(out)["error"]["code"] == "UNKNOWN_PLATFORM"

    code, out, err = _run_awr("channels", "--access-mode", "anonymous")
    assert code == 0, err
    j_channels = json.loads(out)
    assert j_channels["count"] >= 100
    assert all(c.get("access_mode") == "anonymous" for c in j_channels["channels"])

    code, out, err = _run_awr("locate")
    assert code == 0, err
    assert json.loads(out)["schema"] == "awr-locate-v1"

    code, out, err = _run_awr("boundaries")
    assert code == 0, err
    assert json.loads(out)["schema"] == "awr-boundaries-v1"


def test_formatters_md_csv_jsonl_and_save(tmp_path):
    from agent_wholly_reach import formatters

    envp = {
        "ok": True,
        "status": "ok",
        "schema": "awr-get-v1",
        "platform": "weibo",
        "url": "https://weibo.com/1/abc",
        "result_count": 2,
        "complete": False,
        "items": [
            {"id": "c1", "kind": "root_comment", "author": "alice", "likes": 42,
             "created_at": "2026-11-30T10:00:00Z", "text": "支持这个方案"},
            {"id": "c2", "kind": "reply", "author": "bob", "likes": 3,
             "parent_id": "c1", "text": "同意"},
        ],
    }
    md = formatters.format_output(envp, "md")
    assert "# https://weibo.com/1/abc" in md and "支持这个方案" in md and "alice" in md

    csv_txt = formatters.format_output(envp, "csv")
    assert "id,kind,platform,author" in csv_txt and "c1,root_comment,weibo,alice" in csv_txt

    jsonl_txt = formatters.format_output(envp, "jsonl")
    lines = [json.loads(l) for l in jsonl_txt.strip().splitlines()]
    assert len(lines) == 2 and lines[0]["likes"] == 42

    saved = formatters.save_output(str(tmp_path / "sub" / "out.md"), md)
    assert saved.is_file() and saved.read_text(encoding="utf-8") == md


def test_get_many_file_input_and_analyze_pipeline_offline(tmp_path):
    # 1. get-many --file with invalid/empty file handles gracefully & reads comments/lines
    url_file = tmp_path / "urls.txt"
    url_file.write_text("# comment line\n\nhttps://x.com/home\n", encoding="utf-8")
    save_md = tmp_path / "batch.md"
    code, out, err = _run_awr("get-many", "--file", str(url_file), "--format", "md", "--save", str(save_md))
    assert code in (0, 1), err
    assert save_md.is_file() and "LOGIN_REQUIRED" in save_md.read_text(encoding="utf-8")

    # 2. analyze on a local JSONL corpus runs research_comment_analytics.py offline end-to-end
    corpus = tmp_path / "sample.jsonl"
    rows = [
        {"id": f"c{i}", "author": f"user{i % 4}", "likes": i * 3,
         "created_at": f"2026-11-{(i % 5) + 1:02d}T12:00:00Z",
         "text": ("价格偏贵但续航很强 推荐入手" if i % 2 == 0 else "客服响应慢 退货麻烦")}
        for i in range(1, 25)
    ]
    corpus.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    out_dir = tmp_path / "analysis_out"
    code, out, err = _run_awr("analyze", str(corpus), "--out", str(out_dir))
    assert code == 0, f"analyze failed: out={out} err={err}"
    j = json.loads(out)
    assert j["schema"] == "awr-analyze-v1" and j["ok"] is True
    assert j["result_count"] == 24
    assert Path(j["brief_path"]).is_file()
    assert (out_dir / "analytics").is_dir()
