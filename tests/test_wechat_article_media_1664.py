"""Offline checks for embedded media extraction from WeChat article bodies."""
import importlib.util
import json
from pathlib import Path

SCRIPT = _paths.find_script(Path(__file__).resolve().parents[1] / "scripts", "research_wechat_index_body.py")

def load():
    spec = importlib.util.spec_from_file_location("wx_media_body", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

ARTICLE = b"""<html><body><div id="js_content">
<p>text</p>
<img data-src="https://mmbiz.qpic.cn/mmbiz_png/abcd?wx_fmt=png&amp;token=SECRET" src="https://example.com/placeholder.png">
<img src="https://mmbiz.qpic.cn/mmbiz_jpg/efgh?wx_fmt=jpeg">
<img data-src="https://mmbiz.qpic.cn/mmbiz_jpg/efgh?wx_fmt=jpeg">
<video src="https://example.com/clip.mp4"></video>
<a href="https://example.com/report.pdf">report</a>
</div></body></html>"""

class Response:
    def __init__(self, url, body, status=200):
        self.url = url; self.content = body; self.status_code = status

class Session:
    def get(self, url, headers=None, timeout=None, allow_redirects=False):
        if "weixin.sogou.com/weixin" in url:
            return Response(url, b"""<li id="sogou_vr_1_box_0"><h3><a href="/link?url=x">Title</a></h3></li>""")
        if "baidu.com/s?" in url:
            return Response(url, b"""<div class="result"><h3><a href="http://baidu.com/link?url=abc">Title</a></h3></div>""")
        if url.endswith("abc"):
            return Response("https://mp.weixin.qq.com/s?__biz=one", ARTICLE)
        return Response("https://example.com/not-wechat", ARTICLE)

def args(out):
    return type("Args", (), {"query": "test", "output_dir": str(out), "proxy": None,
        "pages": 1, "baidu_pages": 1, "resolve": 1, "timeout": 5})()

def test_media_extraction_strips_tokens_and_dedupes():
    m = load()
    urls = m.parse_article_media(ARTICLE)
    assert len(urls) == 4
    assert all("token=" not in u and "SECRET" not in u for u in urls)
    assert sum("mmbiz.qpic.cn" in u for u in urls) == 2
    assert any(u.endswith("clip.mp4") for u in urls)
    assert any(u.endswith("report.pdf") for u in urls)

def test_run_writes_media_receipt(tmp_path, monkeypatch):
    m = load()
    monkeypatch.setattr(m.requests, "Session", Session)
    out = tmp_path / "out"
    assert m.run(args(out)) == 0
    result = json.loads((out / "wechat-index-body-result.json").read_text(encoding="utf-8"))
    assert result["media_url_count"] == 4
    row = result["results"][0]
    assert row["media_url_count"] == 4 and row["media_file"].endswith(".media.json")
    media = json.loads((out / row["media_file"]).read_text(encoding="utf-8"))
    assert media["count"] == 4 and media["complete"] is False
    assert all("SECRET" not in u for u in media["urls"])
