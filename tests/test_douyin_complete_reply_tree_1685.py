from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT, "scripts/research_douyin_complete_reply_tree.py")
RECEIPT = ROOT / "assets/live-receipts-1.6.285/douyin-complete-reply-tree/douyin-complete-reply-tree-result.json"


def test_script_and_receipt_exist():
    assert SCRIPT.is_file() and RECEIPT.is_file()


def test_complete_reply_tree_rebuilds_nested_levels():
    j = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert j["schema"] == "research-douyin-complete-reply-tree-v1"
    assert j["video_id"] == "7387714210857372940"
    s = j["summary"]
    assert s["roots_fetched"] == 5
    assert s["hinted_replies"] == 28
    assert s["nodes_rebuilt"] == 26
    assert s["roots_fully_covered"] == 4
    assert s["max_depth"] == 4
    assert j["complete"] is False
    assert j["cookies_read"] is False
    assert j["tokens_read"] is False
    assert j["browser_profile_used"] is False
    assert j["challenge_bypass"] is False
    assert j["identity_rotation"] is False
    assert j["automatic_retries"] == 0
    deep = [root for root in j["subtrees"] if root["tree"]["max_depth"] == 4]
    assert len(deep) == 1
    assert deep[0]["tree"]["node_count"] == 9
    assert deep[0]["covered"] is True


def test_receipt_sha256():
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == (
        "978fde3eb0a763119ac6afcb19b052701f374b54a88c1a7bb5308dce949d127e"
    )