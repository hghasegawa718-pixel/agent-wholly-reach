from pathlib import Path
import hashlib, json, importlib.util

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT, "scripts/research_douyin_reply_tree_sfkj.py")
TREE = ROOT / "assets/live-receipts-1.6.327/douyin-reply-tree-1728"
MEDIA = ROOT / "assets/live-receipts-1.6.327/douyin-video-review-1728"


def test_tree_script_contract():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "root reply window is fully read and every grandchild window reports zero clean results" in text
    assert "cookies_read" in text and "challenge_bypass" in text


def test_tree_receipt():
    manifest = json.loads((TREE / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((TREE / name).read_bytes()).hexdigest() == meta["sha256"]
    closure = json.loads((TREE / "closure.json").read_text(encoding="utf-8"))
    assert closure["video_id"] == "7387714210857372940"
    assert closure["parent_comment_id"] == "7389145149521085194"
    assert closure["root_items"] == 6 == closure["root_total_hint"]
    assert closure["grandchildren_checked"] == 6
    assert closure["tree_nodes"] == 6
    assert closure["complete"] is True


def test_media_receipt():
    manifest = json.loads((MEDIA / "manifest.json").read_text(encoding="utf-8"))
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((MEDIA / name).read_bytes()).hexdigest() == meta["sha256"]
    review = json.loads((MEDIA / "media-review.json").read_text(encoding="utf-8"))
    assert review["video"]["bytes"] > 0
    assert len(review["frames"]) == 4
    assert len(review["model_viewed"]) == 5
    assert "airline approval" in " ".join(review["visual_observations"])
