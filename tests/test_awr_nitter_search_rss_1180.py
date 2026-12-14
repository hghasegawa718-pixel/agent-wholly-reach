from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_nitter_search_rss_1180.py")
RECEIPTS = ROOT / "assets" / "live-receipts-1.6.180" / "nitter-search-rss"


def test_nitter_search_rss_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "identity_rotated\": False" in source
    assert "automatic_retries\": 0" in source
    result = json.loads((RECEIPTS / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert result["schema"] == "research-nitter-search-rss-v1"
    assert result["ok"] is True and result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["challenge_solved"] is False and result["identity_rotated"] is False
    assert len(result["query_rows"]) == 3
    assert all(row["usable"] for row in result["query_rows"])
    assert [row["items_found"] for row in result["query_rows"]] == [20, 19, 20]
    assert result["unique_status_count"] == 58
    for row in result["query_rows"]:
        raw = (RECEIPTS / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_union_receipt_and_reference():
    union = json.loads((RECEIPTS / "nitter-search-rss-union.json").read_text(encoding="utf-8"))
    assert union["schema"] == "research-nitter-search-rss-union-v1"
    assert union["unique_status_count"] == 58
    assert union["new_status_count"] == 38
    assert union["complete"] is False
    text = (ROOT / "references" / "nitter-search-rss-1.6.180.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "ce2c101dd044b8f0766142ba6f99190f4900d516e7cbd5ae513964a86e0e4981" in text
    assert "21085407e4354f945beaa748023a415a43f33d1fb5b2dd1d52afc2041e65d9b2" in text