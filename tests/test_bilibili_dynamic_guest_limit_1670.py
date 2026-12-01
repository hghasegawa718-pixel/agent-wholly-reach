from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.270/bilibili-dynamic-guest-limit"
           / "bilibili-dynamic-guest-limit-result.json")


def test_bilibili_dynamic_guest_limit_receipt():
    assert RECEIPT.is_file()
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-bilibili-dynamic-guest-limit-v1"
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["identity_rotated"] is False

    assert data["conclusion"]["anonymous_ceiling_confirmed"] is True
    assert data["conclusion"]["guest_limit_flag"] is True
    assert data["conclusion"]["browser_login_mask"] is True
    assert data["subject_description"]["api_code"] == 0
    assert data["subject_description"]["count"] == "2125"
    assert data["subject_description"]["site_session_source"] == "browser_same_origin_fetch"

    assert data["ssr"]["comment_nodes_found"] == 0
    assert "comment_id_str" in data["ssr"]["comment_related_keys"]

    union = data["union"]
    assert union["mode3_unique"] == 1783
    assert union["mode2_unique"] == 1783
    assert union["mode2_new_ids"] == 0
    assert union["sorts_identical_sets"] is True
    assert union["probe_rows_with_new_ids"] == 0

    for key in ("mode3_walk", "mode2_walk"):
        assert data[key]["stop_reason"] in ("no_next_offset", "is_end")
        assert data[key]["unique_ids"] == 1783

    browser = data["browser"]
    assert browser["ok"] is True
    assert browser["probe"]["shadow_root"] is True
    assert "登录后查看" in browser["probe"]["limit_mask"]
    assert "评论" in browser["probe"]["limit_mask"]
