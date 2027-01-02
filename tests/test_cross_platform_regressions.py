"""Cross-platform regressions for defect classes first exposed by the Bilibili fixes."""
from __future__ import annotations

import json
import hashlib
import subprocess
import sys
import types
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import research_zhihu_tardis as zhihu  # noqa: E402
import research_sogou_wechat as sogou  # noqa: E402
import research_weibo_pc_search as weibo_pc  # noqa: E402
import research_xhs_search as xhs_search  # noqa: E402
import research_dianping_rank as dianping_rank  # noqa: E402
import research_xhs_ssr_state as xhs_ssr_state  # noqa: E402
import research_smzdm_search as smzdm_search  # noqa: E402
import research_weibo_light as weibo_light  # noqa: E402
import research_douyin_search as douyin_search  # noqa: E402
import research_zhihu_search as zhihu_search  # noqa: E402
import research_tieba_aiotieba as tieba  # noqa: E402


def test_zhihu_parse_props_handles_closing_brace_semicolon_inside_string():
    props = {
        "renderHtml": {
            "type": "ans",
            "title": "syntax note }; not the end",
            "content": "<p>body with }; inside text</p>",
            "author": {"name": "author"},
        },
        "meta": {"nested": {"text": "another }; value"}},
    }
    page = (
        "<html><script>window.g_initialProps = "
        + json.dumps(props, ensure_ascii=False)
        + ";</script></html>"
    )
    parsed = zhihu.parse_props(page)
    assert parsed == props
    item = zhihu.normalize("answer", "123", parsed)
    assert item is not None and item["title"] == "syntax note }; not the end"
    assert "}; inside text" in item["text"]


SOGOU_GOOD_PAGE = (
    b'<li id="sogou_vr_1_box_0"><h3><a href="/link?url=SECRET&amp;token=ABCDEF">Title</a></h3>'
    b'<p class="txt-info">Summary</p><div class="s-p"><span class="all-time-y2">Account</span>'
    b"<script>timeConvert('1234')</script></div></li>"
)


@pytest.mark.parametrize("second,expected_reason", [
    ({"http_status": 200, "raw": b"<html>antispider captcha seccode</html>", "error": None,
      "final_url": "https://weixin.sogou.com/antispider/", "location": None}, "PLATFORM_BLOCKED"),
    ({"http_status": 503, "raw": b"", "error": "http_503", "final_url": None, "location": None}, "http_503"),
])
def test_sogou_wechat_later_page_failure_keeps_partial_receipt(tmp_path, monkeypatch, second, expected_reason):
    responses = [
        {"http_status": 200, "raw": SOGOU_GOOD_PAGE, "error": None,
         "final_url": "https://weixin.sogou.com/weixin?query=q", "location": None},
        second,
    ]
    calls = []
    def fake_fetch(url, proxy, timeout):
        calls.append(url)
        return responses[len(calls) - 1]
    monkeypatch.setattr(sogou, "fetch_search", fake_fetch)
    args = SimpleNamespace(query="q", proxy=None, timeout=10, pages=2,
                           output_dir=str(tmp_path), probe_redirect=False)
    rc = sogou.run(args)
    out = json.loads((tmp_path / "sogou-wechat-result.json").read_text(encoding="utf-8"))
    assert len(calls) == 2
    assert out["results_returned"] == 1 and len(out["pages"]) == 2
    assert out["status"] == "partial"
    assert out["stop_reason"] == expected_reason
    assert rc == 0


def test_find_wechat_partial_receipt_keeps_partial_status(monkeypatch, tmp_path):
    from agent_wholly_reach import cli
    def fake_spawn(cmd, env, timeout):
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        receipt = {
            "schema": "research-sogou-wechat-v1", "status": "partial",
            "stop_reason": "PLATFORM_BLOCKED", "results_returned": 1,
            "results": [{"result_id": "r1", "title": "partial row", "account": "acct",
                         "url": "https://mp.weixin.qq.com/s/demo", "summary": "sum", "timestamp": 1234}],
        }
        (out / "sogou-wechat-result.json").write_text(json.dumps(receipt, ensure_ascii=False), encoding="utf-8")
        return 0, "", "", False
    monkeypatch.setattr(cli, "_spawn", fake_spawn)
    hits, summary = cli._find_one_platform("wechat", "q", 5, "", "default", 10, "", tmp_path)
    assert len(hits) == 1 and hits[0]["source"] == "wechat"
    assert summary["status"] == "partial"
    assert summary["stop_reason"] == "PLATFORM_BLOCKED"
    assert summary["count"] == 1


def test_find_public_platform_with_partial_reason_is_not_marked_full_ok(monkeypatch, tmp_path):
    from agent_wholly_reach import cli
    row = {"id": "1", "kind": "issue", "title": "partial issue", "url": "https://github.com/o/r/issues/1",
           "text": "body", "author": "u", "published_at": "2027-01-01", "via": "github_public"}
    monkeypatch.setattr(cli, "_public_receipt", lambda *a, **k: ([row], "RATE_LIMITED", tmp_path))
    hits, summary = cli._find_one_platform("github", "q", 5, "", "default", 10, "", tmp_path)
    assert len(hits) == 1
    assert summary["stop_reason"] == "RATE_LIMITED"
    assert summary["status"] == "partial"


@pytest.mark.parametrize("second_payload,second_status,expected_reason", [
    ({"ok": -100, "msg": "anonymous login required"}, 200, "LOGIN_REQUIRED"),
    (None, 503, "http_503"),
])
def test_weibo_pc_search_later_page_failure_keeps_partial_status(tmp_path, monkeypatch,
                                                                 second_payload, second_status, expected_reason):
    monkeypatch.setattr(weibo_pc, "build_opener", lambda *h: object())
    monkeypatch.setattr(weibo_pc, "ajax_visitor_bootstrap", lambda *a: ("visitor", None))
    calls = []
    def fake_fetch(url, opener, timeout):
        calls.append(url)
        if "page=1" in url:
            payload = {"ok": 1, "total_number": 2, "statuses": [
                {"id": 1, "idstr": "1", "mblogid": "abc", "text": "hello",
                 "user": {"id": 7, "screen_name": "u"}, "created_at": "now"}
            ]}
            return {"http_status": 200, "raw": json.dumps(payload).encode("utf-8"), "error": None}
        raw = json.dumps(second_payload).encode("utf-8") if second_payload is not None else b""
        return {"http_status": second_status, "raw": raw,
                "error": None if second_payload is not None else "http_503"}
    monkeypatch.setattr(weibo_pc, "ajax_fetch", fake_fetch)
    args = SimpleNamespace(query="q", output_dir=str(tmp_path), sorts=["default"], pages=2,
                           proxy=None, timeout=10)
    rc = weibo_pc.run(args)
    out = json.loads((tmp_path / "weibo-pc-search-result.json").read_text(encoding="utf-8"))
    assert len(calls) == 2 and out["statuses_returned"] == 1
    assert out["status"] == "partial"
    assert out["stop_reason"] == expected_reason
    assert rc == 0


def test_find_weibo_pc_partial_receipt_keeps_partial_status(monkeypatch, tmp_path):
    from agent_wholly_reach import cli
    def fake_spawn(cmd, env, timeout):
        script = Path(str(cmd[3] if cmd[1:3] == ["-X", "utf8"] else cmd[1])).name
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        if script == "research_weibo_search.py":
            receipt = {"schema": "research-weibo-search-v1", "status": "no_results", "items": []}
            (out / "weibo-search-result.json").write_text(json.dumps(receipt), encoding="utf-8")
        else:
            receipt = {"schema": "research-weibo-pc-search-v1", "status": "partial",
                       "stop_reason": "LOGIN_REQUIRED", "statuses_returned": 1,
                       "statuses": [{"id": "1", "text": "partial weibo", "author": "u",
                                     "url": "https://weibo.com/7/abc", "likes": 1, "created_at": "now"}]}
            (out / "weibo-pc-search-result.json").write_text(json.dumps(receipt, ensure_ascii=False), encoding="utf-8")
        return 0, "", "", False
    monkeypatch.setattr(cli, "_spawn", fake_spawn)
    hits, summary = cli._find_one_platform("weibo", "q", 5, "", "default", 10, "", tmp_path)
    assert len(hits) == 1 and hits[0]["source"] == "weibo"
    assert summary["status"] == "partial"
    assert summary["stop_reason"] == "LOGIN_REQUIRED"
    assert summary["count"] == 1


@pytest.mark.parametrize("primary_reason", ["TIMEOUT", "NO_RECEIPT"])
def test_find_aggregate_primary_failure_still_runs_legacy_adapter(monkeypatch, tmp_path, primary_reason):
    from agent_wholly_reach import cli
    monkeypatch.setattr(cli, "_public_receipt", lambda *a, **k: ([], primary_reason, tmp_path))
    calls = []
    def fake_legacy(platform, query, limit, city, order, timeout, proxy_url, base_out):
        calls.append(platform)
        return ([{"id": "1", "kind": "post", "source": "x", "title": "legacy hit",
                  "url": "https://x.com/a/status/1", "text": "body"}],
                {"platform": platform, "status": "ok", "count": 1, "stop_reason": None,
                 "fallback_used": "anon_tweet", "elapsed_seconds": 0.0})
    monkeypatch.setattr(cli, "_find_one_platform", fake_legacy)
    hits, summary = cli._find_aggregate("x", "q", 5, "", "default", 30, "", tmp_path)
    assert calls == ["x"]
    assert len(hits) == 1 and hits[0]["url"] == "https://x.com/a/status/1"
    assert summary["status"] == "ok" and summary["stop_reason"] is None
    assert any(a.get("via") == "anon_tweet" for a in summary["attempts"])


def test_xhs_search_primary_transport_error_still_runs_independent_yahoo_index(tmp_path, monkeypatch):
    note_id = "a" * 24
    fake_yahoo = types.ModuleType("research_yahoo_index")
    fake_yahoo.search_yahoo = lambda q, timeout, limit: {
        "ok": True, "rows": [{"url": f"https://www.xiaohongshu.com/explore/{note_id}",
                              "title": "Yahoo fallback note", "snippet": "from second index"}]
    }
    monkeypatch.setitem(sys.modules, "research_yahoo_index", fake_yahoo)
    def offline(*args, **kwargs):
        raise urllib.error.URLError("primary index offline")
    monkeypatch.setattr(xhs_search.urllib.request, "urlopen", offline)
    rc = xhs_search.main(["--query", "q", "--output-dir", str(tmp_path), "--timeout", "10"])
    out = json.loads((tmp_path / "xhs-search-result.json").read_text(encoding="utf-8"))
    assert rc == 0
    assert out["status"] == "ok" and out["stop_reason"] is None
    assert out["items_returned"] == 1 and out["items"][0]["id"] == note_id
    assert out["items"][0]["source"] == "yahoo_public_index"
    assert out["index_fallback"] == "yahoo_public_index"
    assert out["error"] is None
    assert "URLError" in (out.get("primary_error") or "")


@pytest.mark.parametrize("platform,script,receipt_name,key,row", [
    ("wechat", "research_sogou_wechat.py", "sogou-wechat-result.json", "results",
     {"result_id": "r1", "title": "wechat result", "account": "acct", "url": "https://mp.weixin.qq.com/s/demo", "summary": "s"}),
    ("baidu_map", "research_baidu_map_places.py", "baidu-map-result.json", "places",
     {"id": "poi-1", "name": "place", "title": "place", "url": "https://map.baidu.com/poi/poi-1"}),
])
def test_run_fallback_chain_consumes_results_and_places_receipts(monkeypatch, tmp_path, platform, script,
                                                                 receipt_name, key, row):
    from agent_wholly_reach import cli
    calls = []
    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / receipt_name).write_text(json.dumps({"status": "ok", "stop_reason": None, key: [row]}), encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"status": "ok", f"{key}_returned": 1}), stderr="")
    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    res = cli._run_fallback_chain(platform, "", str(tmp_path), 30, query="q", mode="search")
    assert len(calls) == 1 and any(Path(str(x)).name == script for x in calls[0])
    assert res["tried"][0]["ok"] is True and res["tried"][0]["rows"] == 1
    assert len(res["items"]) == 1
    item = res["items"][0]
    assert item["kind"] == "search_hit" and item["source"] == platform and item["via"] == "platform_fallback_chain"


def test_platform_fallback_partial_receipt_is_normalized_and_preserved(monkeypatch, tmp_path):
    from agent_wholly_reach import cli
    def fake_run(cmd, **kwargs):
        script = Path(str(cmd[1])).name
        assert script == "research_xueqiu.py"
        out = Path(cmd[cmd.index("--output-dir") + 1])
        out.mkdir(parents=True, exist_ok=True)
        receipt = {"status": "partial", "stop_reason": "RATE_LIMITED", "items": [
            {"id": "SH600519", "kind": "stock", "title": "partial quote", "url": "https://xueqiu.com/S/SH600519", "text": "quote"}
        ]}
        (out / "result.json").write_text(json.dumps(receipt), encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({"status": "partial", "stop_reason": "RATE_LIMITED"}),
                                           stderr="")
    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    chain = cli._run_fallback_chain("xueqiu", "", str(tmp_path / "chain"), 30, query="q", mode="search")
    assert chain["status"] == "partial" and chain["stop_reason"] == "RATE_LIMITED"
    assert chain["items"][0]["kind"] == "search_hit" and chain["items"][0]["object_kind"] == "stock"
    assert chain["items"][0]["source"] == "xueqiu" and chain["items"][0]["via"] == "platform_fallback_chain"


def test_dianping_rank_http_403_writes_failed_receipt(monkeypatch, tmp_path):
    def forbidden(*a, **k):
        raise urllib.error.HTTPError(dianping_rank.DEFAULT_URL, 403, "Forbidden", {}, None)
    monkeypatch.setattr(dianping_rank, "fetch", forbidden)
    args = SimpleNamespace(url=dianping_rank.DEFAULT_URL, output_dir=str(tmp_path), proxy=None, timeout=10)
    rc = dianping_rank.run(args)
    out = json.loads((tmp_path / "dianping-rank-result.json").read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] == "failed"
    assert out["error"] == "PLATFORM_BLOCKED" and out["page"]["http_status"] == 403


def test_dianping_rank_bad_state_json_writes_failed_receipt(monkeypatch, tmp_path):
    page = b'<script>window.__INITIAL_STATE__ = {"baseInfo": {}, "shopInfo": undefined}</script>'
    monkeypatch.setattr(dianping_rank, "fetch", lambda *a, **k: (200, page, dianping_rank.DEFAULT_URL))
    args = SimpleNamespace(url=dianping_rank.DEFAULT_URL, output_dir=str(tmp_path), proxy=None, timeout=10)
    rc = dianping_rank.run(args)
    out = json.loads((tmp_path / "dianping-rank-result.json").read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] == "failed" and out["error"] == "state_decode_failed"


def test_xhs_ssr_state_transport_timeout_writes_structured_failure(monkeypatch, tmp_path):
    def timeout(*a, **k):
        raise TimeoutError("synthetic connect timeout")
    monkeypatch.setattr(xhs_ssr_state, "fetch", timeout)
    monkeypatch.setattr(sys, "argv", ["research_xhs_ssr_state.py", "--url",
                                      "https://www.xiaohongshu.com/explore/" + "a" * 24 + "?xsec_token=demo",
                                      "--output-dir", str(tmp_path), "--timeout", "5"])
    rc = xhs_ssr_state.main()
    out = json.loads((tmp_path / "xhs-ssr-state-result.json").read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] == "failed"
    assert "TimeoutError" in out["error"] and out["page"]["http_status"] is None


def test_smzdm_search_nonzero_child_exit_is_not_ok(monkeypatch, tmp_path):
    payload = {"title": "page", "url": "https://search.smzdm.com/?s=q",
               "links": [{"href": "https://post.smzdm.com/p/abc123/", "title": "deal", "meta": ["¥9.9"]}]}
    monkeypatch.setattr(smzdm_search, "find_python", lambda: "fake-python")
    monkeypatch.setattr(smzdm_search.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a[0], 1, stdout=json.dumps(payload), stderr=""))
    rc = smzdm_search.main(["--query", "coffee", "--output-dir", str(tmp_path)])
    out = json.loads((tmp_path / "smzdm-search-result.json").read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] != "ok"
    assert "runner_exit_1" in (out.get("error") or "")


def test_fetch_fallback_cloakbrowser_rung_has_defined_runtime_dependencies():
    import research_fetch_fallback as fetch_fallback
    assert callable(getattr(getattr(fetch_fallback, "subprocess", None), "run", None))
    source = Path(fetch_fallback.__file__).read_text(encoding="utf-8")
    assert "SCRIPTS_DIR / \"research_cloakbrowser.py\"" not in source
    assert "with_name(\"research_cloakbrowser.py\")" in source


def test_weibo_light_merge_rejects_receipt_from_another_post(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    (old / "weibo-light-result.json").write_text(json.dumps({
        "schema": "research-weibo-light-v1", "post_id": "1111111111111111111", "status": "ok",
        "items": [{"id": "c-old-1", "post_id": "1111111111111111111", "text": "old comment"}],
        "next_cursor": "CUR",
    }), encoding="utf-8")
    new = tmp_path / "new"
    rc = weibo_light.main(["--post", "2222222222222222222", "--output-dir", str(new), "--merge-from", str(old)])
    out = json.loads((new / "weibo-light-result.json").read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] == "failed"
    assert out["error"] == "post_id_mismatch"
    assert out["comments_returned"] == 0 and out["items"] == []
    assert out["merged_from"][0]["error"] == "post_id_mismatch"


@pytest.mark.parametrize("module,filename", [
    (douyin_search, "douyin-search-result.json"),
    (zhihu_search, "zhihu-search-result.json"),
])
def test_search_index_fallback_exception_keeps_primary_evidence(tmp_path, monkeypatch, module, filename):
    body = b"<html><body>HTTP 200 index page with no matching platform links</body></html>"
    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=None): return body
    monkeypatch.setattr(module.urllib.request, "urlopen", lambda *a, **k: Response())
    fake_yahoo = types.ModuleType("research_yahoo_index")
    def broken(*a, **k):
        raise RuntimeError("yahoo down")
    fake_yahoo.search_yahoo = broken
    monkeypatch.setitem(sys.modules, "research_yahoo_index", fake_yahoo)
    rc = module.main(["--query", "咖啡", "--output-dir", str(tmp_path), "--timeout", "5"])
    out = json.loads((tmp_path / filename).read_text(encoding="utf-8"))
    assert rc == 2 and out["status"] == "error"
    assert out["http_status"] == 200
    assert out["raw_sha256"] == hashlib.sha256(body).hexdigest()
    assert out["primary_error"] is None
    assert "RuntimeError: yahoo down" in out["fallback_error"]
    assert out["stop_reason"] == "UPSTREAM_ERROR"


def test_tieba_thread_later_page_wall_marks_partial_not_ok(tmp_path, monkeypatch):
    fake_aiotieba = types.ModuleType("aiotieba")
    fake_aiotieba.__version__ = "4.8.4"
    monkeypatch.setitem(sys.modules, "aiotieba", fake_aiotieba)
    calls = []
    async def fake_acquire(args):
        calls.append(args.page)
        if args.page == 1:
            return {"items": [{"floor": 1, "url": "TARGET_URL_1"}], "has_more": True, "page": 1, "error": None}
        raise RuntimeError("captcha required 验证码")
    monkeypatch.setattr(tieba, "acquire", fake_acquire)
    rc = tieba.main(["--action", "thread", "--input", "123456", "--pages", "3",
                     "--output-dir", str(tmp_path)])
    out = json.loads((tmp_path / "tieba-aiotieba-result.json").read_text(encoding="utf-8"))
    assert calls == [1, 2]
    assert out["status"] == "partial" and out["stop_reason"] == "PLATFORM_BLOCKED"
    assert out["paging"]["errors"][0]["code"]["code"] == "PLATFORM_BLOCKED"
    assert "验证码" in out["paging"]["errors"][0]["code"]["message"]
    assert rc == 0
