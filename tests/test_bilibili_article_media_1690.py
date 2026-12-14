from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
S = _paths.find_script(ROOT / "scripts", "research_bilibili_article_media.py")
R = ROOT / "assets" / "live-receipts-1.6.290" / "bilibili-article-media" / "bilibili-article-media-result.json"
RETRY = ROOT / "assets" / "live-receipts-1.6.290" / "bilibili-article-retry" / "retry.json"
SHA = "fa4f598313a0d1059ee8cbae891988835acd702e81e4a0182c61817453bc23b4"


def test_article_receipt():
    assert hashlib.sha256(R.read_bytes()).hexdigest() == SHA
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-article-media-v1"
    assert d["article_id"] == "51021310"
    assert d["title"] == "显卡天梯图2026.7.1版，3DMark 2K 4K显卡性能统计"
    assert d["author"] == "显卡长安"
    assert d["dyn_id_str"] == "1219641815850811400"
    assert d["visitor_cookie_names"] == ["buvid3", "b_nut"]
    assert len(d["images"]) == 3 and d["errors"] == []
    assert len(d["visual_review"]["images"]) == 3
    assert len(d["body_text"]) > 300
    assert "5090D" in d["body_text"] and "Time Spy" in d["body_text"]
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert d["authentication"] == "anonymous_site_visitor"
    for row in d["images"]:
        p = ROOT / "assets/live-receipts-1.6.290/bilibili-article-media/images" / row["file"]
        assert p.is_file() and p.stat().st_size == row["bytes"]
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"]


def test_script_contract():
    s = S.read_text(encoding="utf-8")
    assert "HOME" in s and "VIEW" in s and "http.cookiejar" in s
    assert "collect_urls" in s and "paragraph_text" in s and "visual_review" in s
    assert "buvid3" not in s or "visitor_cookie_names" in s
    assert "cookies_read\": False" in s and "complete\": False" in s


def test_anonymous_visitor_recovery_receipt():
    r = json.loads(RETRY.read_text(encoding="utf-8"))
    assert r["code"] == 0 and "buvid3" in r["visitor"] and "b_nut" in r["visitor"]
