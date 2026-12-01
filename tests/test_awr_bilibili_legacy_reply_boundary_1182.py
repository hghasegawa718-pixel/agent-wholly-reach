from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_bilibili_legacy_reply_boundary_1182.py"
R = ROOT / "assets" / "live-receipts-1.6.182" / "bilibili-legacy-reply-boundary"


def test_legacy_reply_boundary_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "automatic_retries\": 0" in source
    result = json.loads((R / "bilibili-legacy-reply-boundary-result.json").read_text(encoding="utf-8"))
    assert result["schema"] == "research-bilibili-legacy-reply-boundary-v1"
    assert result["unique_root_count"] == 3
    assert result["hinted_root_count"] == 2125
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["challenge_solved"] is False and result["identity_rotated"] is False
    assert len(result["requests"]) == 9
    for row in result["requests"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_reference_keeps_hint_separate_from_coverage():
    text = (ROOT / "references" / "bilibili-legacy-reply-boundary-1.6.182.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "2125" in text
    assert "ae076cdbbff2fcef2f51e024079085f67e78ed3671f8570c67c6eb6d4a74e6ab" in text