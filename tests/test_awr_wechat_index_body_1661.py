"""Offline behavior checks for the WeChat search-index body bridge."""
import importlib.util
import json
from pathlib import Path

SCRIPT = _paths.find_script(Path(__file__).resolve().parents[1] / "scripts", "research_wechat_index_body.py")


def load():
    spec = importlib.util.spec_from_file_location("wx_index_body", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SOGOU = b'''<li id="sogou_vr_11002601_box_0"><h3><a href="/link?url=SECRET&token=ABC">Test title</a></h3>
<p class="txt-info">Summary</p><div class="s-p"><span class="all-time-y2">Account</span>
<script>timeConvert('1234')</script></div></li>'''
BAIDU = b'''<html><div class="result"><h3><a href="http://baidu.com/link?url=abc">Test title</a></h3>
<div class="c-abstract">snippet</div></div></html>'''
ARTICLE = b'<html><body><div id="js_content"><p>body text</p><p>more text</p></div></body></html>'


class Response:
    def __init__(self, url, body, status=200):
        self.url = url
        self.content = body
        self.status_code = status


class Session:
    def get(self, url, headers=None, timeout=None, allow_redirects=False):
        if "weixin.sogou.com/weixin" in url:
            return Response(url, SOGOU)
        if "baidu.com/s?" in url:
            return Response(url, BAIDU)
        if url.endswith("abc"):
            return Response("https://mp.weixin.qq.com/s?__biz=one", ARTICLE)
        return Response("https://example.com/not-wechat", ARTICLE)


def args(output_dir, **kw):
    base = {"query": "test", "output_dir": str(output_dir), "proxy": None,
            "pages": 1, "baidu_pages": 1, "resolve": 1, "timeout": 5}
    base.update(kw)
    return type("Args", (), base)()


def test_parse_helpers():
    module = load()
    rows = module.parse_sogou(SOGOU)
    assert len(rows) == 1 and rows[0]["title"] == "Test title"
    assert rows[0]["account"] == "Account" and rows[0]["timestamp"] == 1234
    assert module.parse_baidu(BAIDU)[0]["href"].endswith("abc")
    assert module.normalize_title('Test title!') == module.normalize_title('testtitle')
    assert module.normalize_title('Title A!') == module.normalize_title('titlea')
    assert "<redacted>" in module.redact('url=SECRET&token=ABC&signature=XYZ')


def test_resolve_article_body(tmp_path, monkeypatch):
    module = load()
    monkeypatch.setattr(module.requests, "Session", Session)
    out = tmp_path / "out"
    assert module.run(args(out)) == 0
    result = json.loads((out / "wechat-index-body-result.json").read_text(encoding="utf-8"))
    assert result["status"] == "ok" and result["sogou_results"] == 1
    assert result["resolved_articles"] == 1 and result["articles_with_body"] == 1
    assert result["complete"] is False and result["cookies_read"] is False
    assert result["captcha_solved"] is False and result["paid_calls"] == 0
    assert result["results"][0]["body_chars"] > 0
    assert (out / "articles" / "article-01.txt").read_text(encoding="utf-8").startswith("body text")
    assert "<redacted>" in (out / "receipts" / "sogou-page-1.html").read_text(encoding="utf-8")


def test_blocked_baidu_is_recorded(tmp_path, monkeypatch):
    module = load()

    class Blocked(Session):
        def get(self, url, headers=None, timeout=None, allow_redirects=False):
            if "baidu.com/s?" in url:
                return Response(url, "<html>百度安全验证</html>".encode("utf-8"))
            return super().get(url, headers=headers, timeout=timeout, allow_redirects=allow_redirects)

    monkeypatch.setattr(module.requests, "Session", Blocked)
    out = tmp_path / "blocked"
    assert module.run(args(out)) == 2
    result = json.loads((out / "wechat-index-body-result.json").read_text(encoding="utf-8"))
    assert result["baidu_pages"][0]["blocked"] is True
    assert result["articles_with_body"] == 0 and result["complete"] is False


def test_guards(tmp_path):
    module = load()
    try:
        module.run(args(tmp_path / "x", pages=0))
    except ValueError as exc:
        assert str(exc) == "pages_1_10_required"
    else:
        raise AssertionError("bad page count accepted")
    out = tmp_path / "out"
    out.mkdir()
    (out / "wechat-index-body-result.json").write_text("{}", encoding="utf-8")
    try:
        module.run(args(out))
    except FileExistsError as exc:
        assert str(exc) == "result_exists"
    else:
        raise AssertionError("existing result overwritten")
