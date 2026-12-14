import hashlib, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets/live-receipts-1.6.297/bilibili-dual-cursor-tree-two-sessions-av117629809328977/bilibili-dual-cursor-tree-result.json"
RAW = RESULT.with_name("bilibili-dual-cursor-tree-raw.json")
SCRIPT = _paths.find_script(ROOT, "scripts/research_bilibili_dual_cursor_tree.py")

def test_dual_cursor_receipt_is_a_bounded_union():
    d = json.loads(RESULT.read_text("utf-8"))
    assert d["schema"] == "research-bilibili-dual-cursor-tree-v1"
    assert d["complete"] is False and d["authentication"] == "none"
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert d["roots_returned"] == 187
    assert d["floor_cursor_nodes"] > 0 and d["page_cursor_nodes"] >= 0
    assert d["union_child_nodes"] >= d["floor_cursor_nodes"]
    assert d["union_child_nodes"] >= d["page_cursor_nodes"]
    assert d["missing_vs_hint"] == max(0, d["comment_total_hint"] - d["tree_nodes_reported"])

def test_two_independent_anonymous_sessions_keep_both_cursors_usable():
    result = json.loads(RESULT.read_text("utf-8"))
    assert result["floor_cursor_session"] == "fresh_plain_no_cookie_jar"
    assert result["page_cursor_session"] == "fresh_site_issued_anonymous_visitor"
    assert result["cookies_read"] is False and result["cookie_values_persisted"] is False
    assert result["floor_cursor_nodes"] == 231 and result["page_cursor_nodes"] == 238
    assert result["page_only_nodes"] == 7 and result["tree_nodes_reported"] == 425
    raw = json.loads(RAW.read_text("utf-8"))
    rows = raw["child_pages"]
    assert len([r for r in rows if r["shape"] == "floor"]) == 61
    assert len([r for r in rows if r["shape"] == "page"]) == 61
    assert all(r.get("code") == 0 for r in rows)

def test_script_declares_no_login_and_two_shapes():
    source = SCRIPT.read_text("utf-8")
    assert "reply/detail" in source and "reply/reply" in source
    assert "cookies_read" in source and "browser_profile" in source
    assert "complete\": False" in source
