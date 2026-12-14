import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets/live-receipts-1.6.301/bilibili-dynamic-tree-full-415253806/bilibili-dynamic-tree-full-result.json"
SCRIPT = _paths.find_script(ROOT, "scripts/research_bilibili_dynamic_tree_full.py")

def test_dynamic_children_use_page_cursor_and_close():
    d = json.loads(RESULT.read_text("utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-tree-full-v1"
    assert d["comment_type"] == 11 and d["authentication"] == "none"
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert d["roots_returned"] == 11 and d["child_nodes"] == 14
    assert d["declared_child_nodes"] == 14 and d["children_complete"] is True
    assert d["tree_nodes"] == 25 and d["child_codes"] == {"0": 9}
    assert d["complete"] is False

def test_script_uses_supported_endpoint():
    source = SCRIPT.read_text("utf-8")
    assert "x/v2/reply/reply" in source
    assert "12089" in source
    assert "cookies_read" in source
