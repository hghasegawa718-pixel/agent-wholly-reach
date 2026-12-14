import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets/live-receipts-1.6.304/bilibili-dual-cursor-top-av117629809328977/bilibili-dual-cursor-tree-result.json"
SCRIPT = _paths.find_script(ROOT, "scripts/research_bilibili_dual_cursor_tree.py")

def test_dual_cursor_also_merges_top_container():
    d = json.loads(RESULT.read_text("utf-8"))
    assert d["schema"] == "research-bilibili-dual-cursor-tree-v1"
    assert d["top_roots"] == 0
    assert d["roots_returned"] == 187 and d["tree_nodes_reported"] == 425
    assert d["complete"] is False and d["cookies_read"] is False

def test_script_handles_top_replies():
    source = SCRIPT.read_text("utf-8")
    assert "top_replies" in source and "is_top" in source
    assert "fresh_plain_session" in source and "fresh_visitor_session" in source
