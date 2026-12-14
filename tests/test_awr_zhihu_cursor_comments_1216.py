from pathlib import Path
import hashlib, json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_zhihu_article_cursor_comments as zc
BASE=ROOT/"assets/live-receipts-1.6.216"
P=BASE/"zhihu-article-cursor-comments/result.json"
C=BASE/"zhihu-article-cursor-comments/comments.json"
ADAPTER=_paths.find_script(ROOT, "scripts/research_zhihu_article_cursor_comments.py")
BOUNDARY=BASE/"question-v5-browser-raw.json"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s=ADAPTER.read_text(encoding="utf-8")
    assert "paging.next" in s and "url_sha256" in s
    assert "cookies_read" in s and "identity_rotated" in s
    assert sha(ADAPTER)=="a87f3becea0ffd51595c2ebd4010582748750ef8d4c84d14aaa1c30f9b305062"

def test_live_cursor_result():
    d=json.loads(P.read_text(encoding="utf-8"))
    assert sha(P)=="4662ec2cbafb00019991779085023ad85a7e4b798656a4bd4f832919ef0877db"
    assert d["article_id"]=="2068355085243871946"
    assert d["root_hint"]==258 and d["roots_read"]==181
    assert d["children_read"]==67 and d["comments_total"]==248
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["tokens_read"] is False and d["identity_rotated"] is False
    assert "next" not in P.read_text(encoding="utf-8")
    assert sha(C)=="72f488d1c68eac1e77caedaa28efe78c61b3d14fd834aaa65e774ee56890178d"
    rows=json.loads(C.read_text(encoding="utf-8"))["comments"]
    assert len(rows)==248

def test_question_boundary_is_retained():
    raw=BOUNDARY.read_text(encoding="utf-8")
    assert sha(BOUNDARY)=="7aa1733e1b5db85cec819468530d9823225c02374534721ac8676cc4d9a3ce92"
    assert "40353" in raw and "need_login" in raw

def test_article_id_extraction():
    assert zc.article_id("https://zhuanlan.zhihu.com/p/2068355085243871946")=="2068355085243871946"
    assert zc.article_id("2068355085243871946")=="2068355085243871946"
