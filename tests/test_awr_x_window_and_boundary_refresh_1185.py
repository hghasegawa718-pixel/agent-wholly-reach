from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_anonymous_boundary_refresh_1185.py"
BR = ROOT / "assets" / "live-receipts-1.6.185" / "anonymous-boundary-refresh"
XR = ROOT / "assets" / "live-receipts-1.6.185" / "nitter-expand-1185"


def test_boundary_refresh_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "automatic_retries\": 0" in source
    d = json.loads((BR / "anonymous-boundary-refresh-result.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-anonymous-boundary-refresh-v1"
    assert d["all_expected"] is True and d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["identity_rotated"] is False and d["challenge_solved"] is False
    assert [r["classification"] for r in d["receipts"]] == [
        "RSS_OK", "RATE_LIMITED", "VERIFICATION_SHELL", "HTTP_404", "HTTP_404_JSON"]
    for row in d["receipts"]:
        raw = (BR / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_x_union_expands_by_twenty():
    d = json.loads((XR / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["unique_status_count"] == 40
    assert [r["items_found"] for r in d["query_rows"]] == [20, 0, 0, 0, 20]
    assert d["complete"] is False
    u = json.loads((XR / "nitter-expand-union.json").read_text(encoding="utf-8"))
    assert u["baseline_unique_count"] == 58
    assert u["union_count"] == 78
    assert u["new_count"] == 20
    assert u["complete"] is False
    text = (ROOT / "references" / "x-window-and-boundary-refresh-1.6.185.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "abc897caef8c7a494c133c9912e11df91489dd1c492bc1dc9a03831bd9f19884" in text