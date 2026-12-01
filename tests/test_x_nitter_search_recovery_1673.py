from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.273/x-nitter-search-recovery-1123"
           / "x-nitter-search-recovery-result.json")


def test_x_nitter_search_recovery_receipt():
    assert RECEIPT.is_file()
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-x-nitter-search-recovery-v1"
    assert data["status"] == "ok"
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["identity_rotated"] is False
    assert data["automatic_retries"] == 0

    assert len(data["healthy_search_instances"]) >= 4
    assert data["selected_instance"] in data["healthy_search_instances"]
    assert data["unique_status_count"] == 75
    assert data["statuses"]

    rows = data["receipts"]["raw_rss"]
    assert len(rows) == 3
    assert [row["items_found"] for row in rows] == [23, 26, 26]
    assert all(row["sha256"] and row["bytes"] > 0 for row in rows)
    assert data["receipts"]["readiness"]["sha256"]
    assert data["receipts"]["search"]["sha256"]
