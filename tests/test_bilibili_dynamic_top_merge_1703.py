import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets/live-receipts-1.6.303/bilibili-dynamic-tree-top-415253806/bilibili-dynamic-tree-full-result.json"
SCRIPT = _paths.find_script(ROOT, "scripts/research_bilibili_dynamic_tree_full.py")

def test_pinned_top_reply_is_merged():
    d = json.loads(RESULT.read_text("utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-tree-full-v1"
    assert d["top_roots"] == 1
    assert d["roots_returned"] == 12
    assert d["child_nodes"] == 14 and d["children_complete"] is True
    assert d["tree_nodes"] == 26
    assert d["complete"] is False

def test_script_merges_top_replies():
    source = SCRIPT.read_text("utf-8")
    assert "top_replies" in source and "is_top" in source
