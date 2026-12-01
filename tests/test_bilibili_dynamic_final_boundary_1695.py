from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.295/bilibili-dynamic-final-boundary"
RESULT = BASE / "bilibili-dynamic-final-boundary-result.json"


def test_bilibili_dynamic_final_boundary():
    d = json.loads(RESULT.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-final-boundary-v1"
    assert d["target"]["dynamic_id"] == "1256741885056122905"
    assert d["baseline"]["union_unique"] == 1783
    assert d["baseline"]["hinted_all_count"] == 2125
    assert d["baseline"]["mode3_pages"] == 71 and d["baseline"]["mode2_pages"] == 71
    assert d["new_request_shapes"]["count"] == 16
    assert d["new_request_shapes"]["new_ids_total"] == 0
    assert d["new_request_shapes"]["type17_codes"] == [-404, -404]
    assert d["nested"]["child_nodes_added"] == 1
    assert d["conclusion"]["both_server_cursors_exhausted"] is True
    assert d["conclusion"]["all_count_not_coverage"] is True
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["automatic_retries"] == 0


def test_boundary_receipt_bytes():
    assert hashlib.sha256(RESULT.read_bytes()).hexdigest() == (
        "b29be0493be86f381c46490f77d49392d6acc45b78ebd84397f586f488f240b4")
    for row in json.loads(RESULT.read_text(encoding="utf-8"))["receipts"]:
        p = ROOT / row["file"]
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"], row["file"]
