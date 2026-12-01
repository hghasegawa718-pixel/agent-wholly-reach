from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.276/facebook-reply-union-1123"
           / "facebook-reply-union-result.json")


def test_facebook_reply_union_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-facebook-reply-union-v1"
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["challenge_solved"] is False
    assert data["identity_rotated"] is False
    counts = data["counts"]
    assert counts["roots"] == 50
    assert counts["replies"] == 15
    assert counts["mobile_target_roots"] == 20
    assert len(data["receipts"]["mobile"]) == 2
    assert data["receipts"]["adlicio"]["sha256"]
    parents = {row.get("parent_hint") for row in data["replies"]}
    assert "27639900848970584" in parents
