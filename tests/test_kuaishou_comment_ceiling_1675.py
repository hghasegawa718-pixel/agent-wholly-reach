from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.275/kuaishou-comment-ceiling-1123"
           / "kuaishou-comment-ceiling-result.json")


def test_kuaishou_comment_ceiling_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-kuaishou-comment-ceiling-v1"
    assert data["status"] == "ok"
    assert data["anonymous_ceiling_confirmed"] is True
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["challenge_solved"] is False
    assert data["identity_rotated"] is False
    assert data["root_hint"] == 51
    assert data["union_nodes"] == 49
    assert data["union_roots"] == 32
    assert data["union_children"] == 17
    assert data["amagi_requested_comments"] == 500
    assert data["route_counts"]["tesla"] == 32
    assert data["route_counts"]["amagi"] == 49
