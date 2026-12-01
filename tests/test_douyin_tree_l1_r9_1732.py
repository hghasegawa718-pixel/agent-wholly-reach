from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parents[1]/"assets/live-receipts-1.6.331/douyin-reply-tree-l1-r9"

def test_second_douyin_tree_closure():
    m=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert m["cookies_read"] is False
    for n,meta in m["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    c=json.loads((R/"closure.json").read_text(encoding="utf-8"))
    assert c["video_id"]=="7387714210857372940"
    assert c["parent_comment_id"]=="7388519399630717723"
    assert c["root_items"]==9==c["root_total_hint"]
    assert c["grandchildren_checked"]==9 and c["tree_nodes"]==9
    assert c["complete"] is True
