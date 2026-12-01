from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.271"


def load(relative, name):
    return json.loads((BASE / relative / name).read_text(encoding="utf-8"))


def test_bilibili_article_wbi_full_trees():
    for article_id, roots, replies in (("7860869", 43, 30), ("16246385", 37, 33)):
        data = load(f"bilibili-article-wbi-tree-{article_id}",
                    "bilibili-article-wbi-tree-result.json")
        assert data["schema"] == "research-bilibili-article-wbi-tree-v1"
        assert data["status"] == "ok"
        assert data["article_id"] == article_id
        assert data["roots_returned"] == roots
        assert data["replies_returned"] == replies
        assert data["nodes"] == roots + replies
        assert data["comment_total_hint"] == data["nodes"]
        assert data["coverage_hint"] == 1.0
        assert data["complete"] is False
        assert data["authentication"] == "none"
        assert data["cookies_read"] is False
        assert data["tokens_read"] is False
        assert data["browser_profile_read"] is False
        assert data["modes"] == [2, 3]
        assert all(row.get("http_status") == 200 for row in data["receipts"])


def test_bilibili_article_51021310_comment_window():
    data = load("bilibili-article-wbi-typed-51021310", "bilibili-wbi-typed-result.json")
    assert data["target_type"] == 12
    assert data["roots_returned"] == 40
    assert data["children_returned"] == 117
    assert data["nodes"] == 157
    assert data["comment_total_hint"] == 161
    assert data["complete"] is False
    assert data["cookies_read"] is False
