from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.277/tiktok-comment-union-1123"
           / "tiktok-comment-union-result.json")


def test_tiktok_comment_union_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-tiktok-comment-union-v1"
    assert data["video_ids"] == ["7304809083817774382"]
    assert 2950 in data["hint_values"]
    assert 2770 in data["hint_values"]
    assert data["union_roots"] == 2628
    assert data["union_replies"] == 182
    assert data["union_nodes"] == 2810
    assert len(data["inputs"]) == 3
    assert data["inputs"][2]["new_roots"] == 145
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["identity_rotated"] is False
