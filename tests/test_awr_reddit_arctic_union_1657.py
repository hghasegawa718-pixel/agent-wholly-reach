from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.257"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_reddit_1657_receipts_are_hash_bound():
    first = load("reddit-arctic-window-1657/reddit-arctic-window-result.json", "b07325100a7a5cb778958895db5a8c0bee22c066af610099089c760991b9d416")
    assert first["status"] == "ok" and first["post_id"] == "1xtzyoo"
    assert first["page_count"] == 17 and first["window_rows"] == 1500
    assert first["unique_window_comments"] == 1288
    assert first["prior_comments"] == 9072 and first["union_unique"] == 9073
    assert first["new_ids_over_prior"] == 1
    assert first["stop_reasons"] == {"asc": "empty_batch", "desc": "empty_batch"}
    assert first["complete"] is False

    second = load("reddit-arctic-1y10ss6-1657/reddit-arctic-window-result.json", "d888ba04297b62440b8f99c732dc8a98bed5ba3fc30611c642c94a66d0daedd4")
    assert second["status"] == "ok" and second["post_id"] == "1y10ss6"
    assert second["page_count"] == 30 and second["unique_window_comments"] == 2574
    assert second["comment_count_hint"] == 3961 and second["complete"] is False
    assert second["cookies_read"] is False and second["login_state_read"] is False
    assert second["browser_profile_read"] is False and second["challenge_solved"] is False


def test_reddit_all_receipt_union_is_hash_bound():
    union = load("reddit-union-all-1657/reddit-union-result.json", "a2bbb0a537fced2963805212cc56ed07255a695be39f5675cffdbc2a5e1701cb")
    assert union["post_id"] == "1xtzyoo"
    assert union["unique_comments"] == 9073
    assert union["roots"] == 3030 and union["replies"] == 6043
    assert union["comment_count_hint"] == 9165
    assert union["complete"] is False
