import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

def test_all_bilibili_root_adapters_merge_pinned_containers():
    expected = [
        "research_bilibili_wbi_union.py",
        "research_bilibili_wbi_typed_comments.py",
        "research_bilibili_comments.py",
        "research_bilibili_main_roots.py",
        "research_bilibili_dual_cursor_tree.py",
        "research_bilibili_dynamic_tree_full.py",
        "research_bilibili_article_wbi_tree.py",
    ]
    for name in expected:
        source = (_paths.find_script(SCRIPTS, name)).read_text("utf-8")
        assert "top_replies" in source, name
        assert "hots" in source or name in ("research_bilibili_dual_cursor_tree.py",
                                            "research_bilibili_dynamic_tree_full.py"), name

def test_root_container_helper_merges_all_types():
    source = (_paths.find_script(SCRIPTS, "research_bilibili_comments.py")).read_text("utf-8")
    assert "def root_container_rows(data)" in source
    assert "for key in (\"replies\", \"top_replies\", \"top\", \"hots\")" in source
