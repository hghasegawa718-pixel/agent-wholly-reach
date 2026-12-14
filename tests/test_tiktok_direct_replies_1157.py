"""Check the 1.6.157 TikTok anonymous reply adapter and receipt."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.157/tiktok-direct-replies-full/tiktok-direct-replies-result.json"
SCRIPT = _paths.find_script(ROOT, "scripts/research_tiktok_direct_replies.py")


def test_receipt_contract():
    raw = RECEIPT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "10f6df5438bdabff3fee9f345585a8a2888565adb17e24e3519075fe32f44d85"
    data = json.loads(raw)
    assert data["status"] == "ok"
    assert data["roots_targeted"] == 111
    assert data["root_reply_total_hint"] == 200
    assert data["endpoint_last_total_hint_sum"] == 200
    assert data["unique_replies"] == 188
    assert data["pages"] == 226
    assert data["failed_requests"] == 0
    assert data["stop"] == "empty_or_no_new_nodes"
    assert data["authentication"] == "none"
    assert data["user_credentials_read"] is False
    assert data["cookies_read"] is False
    assert data["browser_profile_read"] is False
    assert data["captcha_solved"] is False
    assert data["complete"] is False
    ids = {row["id"] for row in data["replies"]}
    assert len(ids) == 188
    for row in data["receipts"]:
        assert row["status"] == "ok"
        assert row["sha256"]
        assert (RECEIPT.parent / row["raw_file"]).is_file()
        assert "has_more_flag" in row


def test_script_uses_no_new_nodes_stop():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "if not batch or fresh == 0" in source
    assert "has_more" not in source.split("if not batch or fresh == 0")[1][:200]
    assert "PROXY_RE" in source
    assert '"user_credentials_read": False' in source
