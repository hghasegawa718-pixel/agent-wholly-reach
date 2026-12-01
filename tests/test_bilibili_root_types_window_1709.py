from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.309"

def load(rel):
    p = BASE / rel
    return json.loads(p.read_text(encoding="utf-8")), hashlib.sha256(p.read_bytes()).hexdigest()

def test_dynamic_root_types_are_both_read():
    d, sha = load("dynamic-tree-full-fixed-415253806/bilibili-dynamic-tree-full-result.json")
    assert sha == "d644aa418f1662b39e31555c1be86082a92818833f8fb4db9f608711f78d5d41"
    assert d["root_reply_types"] == [1, 11]
    assert d["roots_by_type"] == {"1": 12, "11": 163}
    assert d["roots_returned"] == 175
    assert d["declared_child_nodes"] == 90 and d["child_nodes"] == 90
    assert d["children_complete"] is True and d["tree_nodes"] == 265
    assert d["complete"] is False and d["cookies_read"] is False

def test_dynamic_id_resolution_and_fresh_windows():
    r, sha = load("dynamic-window-resolved2-1256741885056122905/dynamic-window-recheck-result.json")
    assert sha == "0d91f5b420c9ce6a99d95399c7c9181783ba548798c0c76acd8f66d45c7e5f5c"
    assert r["target"]["resolved_from_dynamic_id"] is True
    assert r["target"]["oid"] == 411665573 and r["target"]["resolved_reply_type"] == 11
    h, sha2 = load("dynamic-window-full-411665573/dynamic-window-recheck-result.json")
    assert sha2 == "122171d9b378e154b714998908fbb5470f529abc68364b18a6cb63ab1846e6cc"
    assert h["plain"]["unique_ids"] == 1783 and h["plain"]["stop"] == "no_next_offset"
    assert h["visitor"]["unique_ids"] == 4 and h["complete"] is False
    c, sha3 = load("dynamic-window-full-415253806/dynamic-window-recheck-result.json")
    assert sha3 == "8c95ca1df5afe27c08fea50949d1ed23992b820238b4373fd58f17e4d56bf3eb"
    assert c["plain"]["unique_ids"] == 163 and c["visitor"]["unique_ids"] == 3

def test_comment_gap_and_danmaku_boundaries():
    tree, sha = load("dual-cursor-av117629809328977/bilibili-dual-cursor-tree-result.json")
    assert sha == "e71330085a058764ab2fb77d4107e62592e5997543c7f9f5c23a8c7fefb50bf5"
    assert tree["roots_returned"] == 187 and tree["tree_nodes_reported"] == 425
    assert tree["page_only_nodes"] == 7 and tree["complete"] is False
    gap, sha2 = load("browser-gap-receipts/bilibili-gap-root-browser-boundary-result.json")
    assert sha2 == "e7269a5c68032d8b35ccffcb2d1a373352563ee4937216b52f35587607d1d978"
    assert gap["desktop_browser"]["ui_control_present"] is False
    assert gap["mobile_browser"]["ui_control_present"] is False
    assert gap["rea_capture"]["coverage"] == "incomplete"
    assert gap["complete"] is False
    dan, sha3 = load("danmaku-wbi-app/bilibili-danmaku-wbi-app-result.json")
    assert sha3 == "d8c4fb4b56e6b67db48b7d99a67b63df2ee733d1b5bd5ac4a70c9ce7ba728349"
    assert dan["segments_with_messages"] == 23 and dan["unique_messages"] == 5337
    assert dan["hint_is_not_coverage"] is True and dan["complete"] is False

def test_script_contracts():
    a = (ROOT / "scripts/research_bilibili_dynamic_tree_full.py").read_text(encoding="utf-8")
    b = (ROOT / "scripts/research_bilibili_dynamic_window_recheck.py").read_text(encoding="utf-8")
    c = (ROOT / "scripts/research_bilibili_wbi_comments.py").read_text(encoding="utf-8")
    assert "root_reply_types" in a and 'reply_type=root_type' in a
    assert "resolve_dynamic" in b and "dynamic-detail.json" in b
    assert "def page_params(aid, mode, page_size, offset=None, reply_type=1)" in c
