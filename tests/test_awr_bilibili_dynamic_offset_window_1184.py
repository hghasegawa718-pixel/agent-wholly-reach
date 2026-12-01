from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_bilibili_dynamic_offset_window_1184.py"
R = ROOT / "assets" / "live-receipts-1.6.184" / "bilibili-dynamic-offset-window"
M2 = ROOT / "assets" / "live-receipts-1.6.184" / "bilibili-dynamic-offset-window-m2" / "dynamic-offset-window-result.json"


def test_server_cursor_window():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "automatic_retries\": 0" in source
    result = json.loads((R / "dynamic-offset-window-result.json").read_text(encoding="utf-8"))
    assert result["schema"] == "research-bilibili-dynamic-offset-window-v1"
    assert result["pages_read"] == 107
    assert result["stop_reason"] == "no_next_offset"
    assert result["unique_root_count"] == 1782
    assert result["hinted_root_count"] == 2125
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["identity_rotated"] is False and result["challenge_solved"] is False
    assert all(row["cursor_sha256"] is None or len(row["cursor_sha256"]) == 64 for row in result["pages"])
    for row in result["pages"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]
    other = json.loads(M2.read_text(encoding="utf-8"))
    assert other["mode"] == 2
    assert other["unique_root_count"] == 1782
    assert {r["rpid"] for r in other["roots"]} == {r["rpid"] for r in result["roots"]}


def test_union_and_reference_do_not_claim_full_tree():
    union = json.loads((R / "dynamic-offset-union.json").read_text(encoding="utf-8"))
    assert union["unique_root_count"] == 1782
    assert union["new_root_count"] == 0
    assert union["complete"] is False
    text = (ROOT / "references" / "bilibili-dynamic-offset-window-1.6.184.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "6e974ebd5f4b6bb5a49827c7edd3d88a17873633131c29c8124cdd83f954e593" in text