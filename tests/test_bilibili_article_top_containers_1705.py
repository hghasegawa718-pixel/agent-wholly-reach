import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT, "scripts/research_bilibili_article_wbi_tree.py")

def test_article_adapter_merges_all_root_containers():
    source = SCRIPT.read_text("utf-8")
    assert "for key in (\"replies\",\"top_replies\",\"top\",\"hots\"):" in source
    assert "root_rows" in source
    assert "top_replies" in source
