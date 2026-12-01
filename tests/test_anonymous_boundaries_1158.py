"""Check 1.6.158 anonymous boundary assets and IG deep receipt."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "assets/anonymous-boundaries-1.6.158"
INDEX = DIR / "boundary-index.json"


def test_boundary_index_and_files():
    raw = INDEX.read_bytes()
    index = json.loads(raw)
    assert index["schema"] == "anonymous-boundary-index-v1"
    assert index["version"] == "1.6.158"
    assert index["complete"] is False
    names = {row["name"] for row in index["files"]}
    assert names == {
        "bilibili-dynamic-legacy-pn-probe.json",
        "dianping-review-window-boundary.json",
        "douyin-reply-legacy-probe.json",
        "instagram-child-reply-script-scan.json",
        "instagram-igwatcher-replies-result.json",
        "xhs-guest-direct-boundary.json",
    }
    for row in index["files"]:
        data = (DIR / row["name"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        assert len(data) == row["bytes"]


def test_instagram_deep_receipt_is_bounded():
    data = json.loads((DIR / "instagram-igwatcher-replies-result.json").read_text(encoding="utf-8"))
    assert data["status"] == "ok"
    assert data["comments_returned"] == 292
    assert data["replies_returned"] == 10
    assert data["pagination"]["complete"] is False
    assert data["credential_handling"]["user_cookie_read"] is False
    assert data["credential_handling"]["browser_profile_used"] is False
    assert data["automatic_retries"] == 0


def test_script_scan_has_no_doc_id_claim():
    data = json.loads((DIR / "instagram-child-reply-script-scan.json").read_text(encoding="utf-8"))
    assert data["scan"]["script_bundles_fetched"] == 599
    assert data["scan"]["matches"] == 0
    assert data["hoisted_query_probe"]["child_reply_nodes"] == 0
    assert data["complete"] is False

