from pathlib import Path
import hashlib, json

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=_paths.find_script(ROOT, "scripts/research_bilibili_article_wbi_tree.py")
R=ROOT/"assets/live-receipts-1.6.328/bilibili-article-closure"


def test_article_adapter_closure_contract():
    text=SCRIPT.read_text(encoding="utf-8")
    assert "anonymous WBI article comment nodes reach or exceed the public all_count hint" in text
    assert "complete_basis" in text and "challenge bypass" in text


def test_article_closure_receipts():
    man=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert man["cookies_read"] is False
    for name,meta in man["files"].items():
        assert hashlib.sha256((R/name).read_bytes()).hexdigest()==meta["sha256"]
    c=json.loads((R/"closure.json").read_text(encoding="utf-8"))
    assert c["complete"] is True
    assert c["articles"]["7860869"]["hint"]==73==c["articles"]["7860869"]["nodes"]
    assert c["articles"]["16246385"]["hint"]==70==c["articles"]["16246385"]["nodes"]
    assert c["articles"]["16246385"]["fresh_recheck"].startswith("article view API returned code -509")
    b=json.loads((R/"boundary.json").read_text(encoding="utf-8"))
    assert b["api_code"]==-509
