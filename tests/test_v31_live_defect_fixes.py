"""Offline regression tests for AWR 3.1 live-exposed fixes & `find` command."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from agent_wholly_reach import cli, evidence, formatters, routes  # noqa: E402


def _cli_env() -> dict[str, str]:
    env = dict(os.environ)
    prev = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(PKG_ROOT) + (os.pathsep + prev if prev else "")
    return env


def test_bilibili_deep_route_limit_within_script_cap():
    bili_route = routes.PLATFORM_ROUTES["bilibili"][0]
    deep_dict = dict(bili_route.deep_extra)
    assert int(deep_dict["--limit"]) <= 49
    assert "--expand-replies" in deep_dict


def test_bilibili_evidence_projects_video_metadata_even_without_comments():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "bilibili-comments-result.json").write_text(json.dumps({
            "schema": "research-bilibili-comments-v1",
            "status": "failed",
            "title": "【顺丰快递】手办内盒撞烂拒赔实测",
            "description": "没有当面签收验货一律不赔，务必让快递员当面验视。",
            "owner": "爱吃鱼的老贤",
            "stat": {"view": 4290, "reply": 15},
            "items": [],
            "stop_reason": "PLATFORM_BLOCKED",
        }, ensure_ascii=False), encoding="utf-8")
        ev = evidence.read_route("bilibili", d)
        assert ev.document["kind"] == "video_metadata"
        assert "手办内盒撞烂" in ev.document["title"]
        assert "当面签收验货" in ev.document["body_preview"]
        assert ev.document["author"] == "爱吃鱼的老贤"
        assert ev.stop == "PLATFORM_BLOCKED"


def test_find_rejects_unknown_platform():
    proc = subprocess.run(
        [sys.executable, "-m", "agent_wholly_reach.cli", "find", "test", "--platforms", "not_a_platform"],
        capture_output=True, text=True, encoding="utf-8", env=_cli_env(),
    )
    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "BAD_INPUT"


def test_find_parallel_aggregation_and_markdown_export(capsys):
    def fake_one(plat, query, limit, city, order, timeout, proxy_url, base_out):
        if plat == "bilibili":
            return ([{
                "id": "BV1QG4y1E7Bk", "kind": "search_hit", "source": "bilibili",
                "title": "TAITO初音未来美人鱼测评", "author": "正经的韭菜",
                "url": "https://www.bilibili.com/video/BV1QG4y1E7Bk",
                "snippet": "景品天花板", "views": 53037, "likes": 1200, "published": 1680000000,
            }], {"platform": "bilibili", "status": "ok", "count": 1, "stop_reason": None, "elapsed_seconds": 0.4})
        return ([], {"platform": plat, "status": "empty", "count": 0,
                     "stop_reason": "LOGIN_REQUIRED", "elapsed_seconds": 0.2})

    with mock.patch.object(cli, "_find_one_platform", side_effect=fake_one):
        rc = cli.main(["find", "TAITO 初音", "--platforms", "bilibili,weibo", "--format", "json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "awr-find-v1"
    assert out["item_kind"] == "search_hit"
    assert out["result_count"] == 1
    assert out["complete"] is False
    assert len(out["platforms_summary"]) == 2
    assert out["platforms_summary"][1]["stop_reason"] == "LOGIN_REQUIRED"

    md = formatters.render_markdown(out)
    assert "平台检索状态" in md
    assert "LOGIN_REQUIRED" in md
    assert "TAITO初音未来美人鱼测评" in md
    # Title must remain in heading even when text falls back to title
    no_snip = dict(out, items=[{**out["items"][0], "snippet": None}])
    md2 = formatters.render_markdown(no_snip)
    assert "**[search_hit]** TAITO初音未来美人鱼测评" in md2
    # JSONL emits both likes and like_count plus access_mode for comment analytics
    rows = formatters.extract_rows({"schema": "awr-get-v1", "platform": "bilibili", "login_free": True,
                                    "items": [{"id": "1", "kind": "root_comment", "likes": 42, "text": "hello"}]})
    assert rows[0]["like_count"] == 42 and rows[0]["access_mode"] == "anonymous"


def test_generic_article_stdlib_html_fallback():
    import importlib.util
    script = _paths.find_script(PKG_ROOT / "scripts", "research_generic_article.py")
    spec = importlib.util.spec_from_file_location("rga_mod", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    html = (
        "<html><head><title>DuckDB Docs</title><meta name='description' content='Fast OLAP'></head>"
        "<body><nav>Nav Noise</nav><main><h1>Why DuckDB</h1>"
        "<p>" + ("DuckDB is an in-process analytical database management system. " * 6) + "</p>"
        "</main><footer>Footer Noise</footer></body></html>"
    )
    text, meta = mod.stdlib_extract(html, min_chars=100)
    assert meta["title"] == "DuckDB Docs"
    assert meta["description"] == "Fast OLAP"
    assert "Why DuckDB" in text and "Nav Noise" not in text and "Footer Noise" not in text


def test_tieba_route_extracts_numeric_tid_and_x_following_resolves():
    tb_args = routes.PLATFORM_ROUTES["tieba"][0].build("https://tieba.baidu.com/p/9000000000")
    assert tb_args == ["--action", "thread", "--input", "9000000000"]

    proc = subprocess.run(
        [sys.executable, "-m", "agent_wholly_reach.cli", "resolve", "https://x.com/sama/following"],
        capture_output=True, text=True, encoding="utf-8", env=_cli_env(),
    )
    j = json.loads(proc.stdout)
    assert j["ok"] is True and j["platform"] == "x_following" and j["routes"] == ["x_following_public"]


def test_document_only_envelope_result_count_and_run_aliases():
    # Document-only WeChat MP article reports result_count=1 while --max 0 truncation stays 0
    doc_env = cli.with_status({"ok": True, "items": [], "unique": 0, "documents": [{"kind": "article", "chars": 3000}]})
    assert doc_env["result_count"] == 1
    trunc_env = cli.with_status({"ok": True, "items": [], "unique": 5, "documents": []})
    assert trunc_env["result_count"] == 0

    # 3.0 short aliases resolve properly
    script, plat, preset = cli._resolve_run_target("worldbank")
    assert script == "research_primary_sources.py" and preset == ["worldbank"]
    script2, plat2, preset2 = cli._resolve_run_target("hn")
    assert script2 == "research_global_breadth.py" and preset2 == ["hn"]


def test_scholar_search_arxiv_expr_and_aliases():
    import importlib.util
    script = _paths.find_script(PKG_ROOT / "scripts", "research_scholar_search.py")
    spec = importlib.util.spec_from_file_location("rss_mod", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._arxiv_query_expr("DeepSeek R1 GRPO") == "all:DeepSeek AND all:R1 AND all:GRPO"
    assert "hn" in mod.SOURCES and "stackoverflow" in mod.SOURCES


def test_classify_bubbles_run_counts_and_fuzzy_hint():
    env = cli._classify(0, json.dumps({"ok": True, "non_null_points": 36}), "")
    assert cli.with_status(env)["result_count"] == 36
    env_gh = cli._classify(0, json.dumps({"ok": True, "releases_count": 8, "commits_count": 8}), "")
    assert cli.with_status(env_gh)["result_count"] == 8
    miss = cli._run_script("worldban", [])
    assert miss["ok"] is False and "worldbank" in miss["error"]["hint"]


def test_csv_formatter_no_blank_lines_and_query_sanitizer_and_reddit_redlib_bounds():
    import csv
    import io
    rendered = formatters.render_csv({
        "schema": "awr-search-v1",
        "items": [
            {"id": "1", "kind": "paper", "source": "hn", "title": "Row 1", "url": "https://a.test", "text": "hello"},
            {"id": "2", "kind": "paper", "source": "hn", "title": "Row 2", "url": "https://b.test", "text": "world"},
        ],
    })
    assert "\r\n" not in rendered
    rows = list(csv.reader(io.StringIO(rendered)))
    assert len(rows) == 3 and all(len(r) == len(rows[0]) for r in rows)

    assert cli._sanitize_search_query('🤖 AI & "LLM" 100%') == "AI LLM 100"

    redlib_route = [r for r in routes.PLATFORM_ROUTES["reddit"] if r.channel == "reddit_redlib"][0]
    extra_d = dict(redlib_route.extra)
    assert int(extra_d["--max-instances"]) <= 2 and int(extra_d["--budget"]) <= 15




