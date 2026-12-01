from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets/live-receipts-1.6.294/bilibili-dynamic-guest-limit-recheck/bilibili-dynamic-guest-limit-result.json"


def test_dynamic_guest_limit_recheck():
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-guest-limit-v1"
    assert d["dynamic_id"] == "1256741885056122905"
    assert d["oid"] == 411665573
    assert d["subject_description"]["guest_limit"] is True
    assert d["subject_description"]["count"] == "2125"
    assert d["union"]["mode3_unique"] == 1783
    assert d["union"]["mode2_unique"] == 1783
    assert d["union"]["mode2_new_ids"] == 0
    assert d["union"]["sorts_identical_sets"] is True
    assert d["union"]["probe_rows_with_new_ids"] == 0
    assert d["mode3_walk"]["pages_read"] == 71
    assert d["mode3_walk"]["stop_reason"] == "no_next_offset"
    assert d["mode2_walk"]["pages_read"] == 71
    assert d["conclusion"]["guest_limit_flag"] is True
    assert d["conclusion"]["anonymous_ceiling_confirmed"] is False
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["automatic_retries"] == 0


def test_reference_records_browser_mask_honestly():
    s = (ROOT / "references/bilibili-dynamic-guest-limit-recheck-1.6.294.md").read_text(encoding="utf-8")
    assert "browser_login_mask=false" in s
    assert "complete=false" in s
