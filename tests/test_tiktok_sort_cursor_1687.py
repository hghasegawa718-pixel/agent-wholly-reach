from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets/live-receipts-1.6.287/tiktok-sort-variants2/tiktok-sort-variants-result.json"
U = ROOT / "assets/live-receipts-1.6.287/tiktok-union-stride1/tiktok-comment-union-result.json"


def test_tiktok_sort_and_cursor_boundary():
    assert R.is_file() and U.is_file()
    j = json.loads(R.read_text(encoding="utf-8"))
    assert j["schema"] == "research-tiktok-sort-variants-v1"
    assert j["video_id"] == "7304809083817774382"
    assert j["country"] == "sg"
    assert j["complete"] is False
    assert j["cookies_read"] is False
    assert j["identity_rotated"] is False
    variants = j["variants"]
    assert set(variants) == {"0", "1", "2"}
    assert all(v["unique"] == 237 for v in variants.values())
    assert all(v["hint"] == 2947 for v in variants.values())
    ids = [set(v["ids"]) for v in variants.values()]
    assert ids[0] == ids[1] == ids[2]
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_roots"] == 2628
    assert u["union_replies"] == 182
    assert u["union_nodes"] == 2810