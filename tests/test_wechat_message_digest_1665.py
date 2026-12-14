"""Offline checks for public WeChat 留言回复汇总 digest reading."""
import importlib.util
import json
from pathlib import Path

SCRIPT = _paths.find_script(Path(__file__).resolve().parents[1] / "scripts", "research_wechat_message_digest.py")

def load():
    spec = importlib.util.spec_from_file_location("wx_digest", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

BODY = """1、问：老师黄豆和萝卜都要吃掉吗
答：吃掉更好哦——小编
2、问：这道萝卜汤是一个人的量吗？
答：一家人的量——小编
3、not a question
"""

def test_parse_digest():
    m = load()
    rows = m.parse_digest(BODY)
    assert len(rows) == 2
    assert rows[0]["item"] == 1 and "黄豆" in rows[0]["question"]
    assert "吃掉更好" in rows[0]["answer"]
    assert rows[1]["item"] == 2 and "萝卜汤" in rows[1]["question"]

def test_from_index_receipt(tmp_path):
    m = load()
    src = tmp_path / "source"
    src.mkdir()
    (src / "article-01.txt").write_text(BODY, encoding="utf-8")
    index = {"query": "test", "sogou_results": 3, "results": [{
        "baidu_title": "digest title", "canonical_url": "https://mp.weixin.qq.com/s/abc",
        "article_sha256": "a" * 64, "body_file": "article-01.txt"}]}
    (src / "wechat-index-body-result.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    args = type("Args", (), {"from_index": str(src / "wechat-index-body-result.json"),
                             "output_dir": str(tmp_path / "out")})()
    assert m.run(args) == 0
    out = json.loads((tmp_path / "out" / "wechat-message-digest-result.json").read_text(encoding="utf-8"))
    assert out["status"] == "ok" and out["articles_read"] == 1
    assert out["digest_rows"] == 2 and out["complete"] is False
    assert out["cookies_read"] is False and out["captcha_solved"] is False
    assert out["digests"][0]["source_url"].endswith("/s/abc")

def test_quoted_messages_filter_ui_noise():
    m = load()
    body = '“都是好样的！”\n“阅读原文”\n“我得试试”\n“打开小程序”\n“真是个好老师！”'
    rows = m.parse_quoted_messages(body)
    assert rows == ['都是好样的！', '我得试试', '真是个好老师！']

def test_from_dir_reuses_receipts(tmp_path):
    m = load()
    src = tmp_path / "receipts" / "nested"
    src.mkdir(parents=True)
    (src / "article-01.txt").write_text(BODY + '\n“都是好样的！”\n', encoding="utf-8")
    index = {"query": "test", "sogou_results": 3, "results": [{
        "baidu_title": "digest title", "canonical_url": "https://mp.weixin.qq.com/s/abc",
        "article_sha256": "a" * 64, "body_file": "article-01.txt"}]}
    (src / "wechat-index-body-result.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    args = type("Args", (), {"from_index": None, "from_dir": str(tmp_path / "receipts"),
                             "output_dir": str(tmp_path / "out")})()
    assert m.run(args) == 0
    out = json.loads((tmp_path / "out" / "wechat-message-digest-result.json").read_text(encoding="utf-8"))
    assert out["articles_read"] == 1 and out["digest_rows"] == 2
    assert out["quoted_rows"] == 1 and out["quoted_messages"][0]["text"] == '都是好样的！'
    assert out["complete"] is False
