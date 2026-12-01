from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.310/bilibili-seek-child-boundary/bilibili-seek-child-boundary-result.json"


def test_seek_child_boundary_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == "6c005245b3e669c96d77d716fc282716d917663feb9c7da0dee3841e6174453e"
    assert data["gap_root"]["rpid"] == "324267650736"
    assert data["gap_root"]["wbi_declared_rcount"] == 1
    assert data["anchor_seek"]["verified"] is True
    assert data["official_component"]["request"] == "/x/v2/reply/reply"
    assert data["official_component"]["getlist_rows"] == 0
    assert data["request_shapes"]["total_shapes"] == 18
    assert data["request_shapes"]["child_endpoint_rows"] == 0
    assert data["request_shapes"]["root_only_rows"] == [3, 3, 9]
    assert data["h5_detail"]["root_rcount"] == 0
    assert data["h5_detail"]["root_replies"] == 0
    assert data["h5_detail"]["cursor_is_end"] is True
    assert data["jump"]["child_rows"] == 0
    assert [(c["declared"], c["reply_rows"]) for c in data["controls"]] == [(9, 9), (5, 5), (9, 9)]
    assert data["complete"] is False
    assert data["cookies_read"] is False and data["login_used"] is False
