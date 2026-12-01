from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.278/reddit-arctic-1y10ss6-deep-1123"
           / "reddit-arctic-window-result.json")


def test_reddit_arctic_deep_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-reddit-arctic-window-v1"
    assert data["post_id"] == "1y10ss6"
    assert data["page_count"] == 29
    assert data["window_rows"] == 2700
    assert data["unique_window_comments"] == 2475
    assert data["prior_comments"] == 2574
    assert data["new_ids_over_prior"] == 998
    assert data["union_unique"] == 3572
    assert data["comment_count_hint"] == 3961
    assert data["automatic_retries"] == 0
    assert data["complete"] is False
    assert data["cookies_read"] is False
    assert data["login_state_read"] is False
    assert data["browser_profile_read"] is False
    assert data["challenge_solved"] is False
