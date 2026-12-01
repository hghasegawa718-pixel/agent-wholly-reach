from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_reddit_public_endpoints_1179.py"
RECEIPTS = ROOT / "assets" / "live-receipts-1.6.179" / "reddit-public-endpoints"


def test_reddit_public_endpoint_boundary_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "identity_rotated\": False" in source
    result = json.loads((RECEIPTS / "reddit-public-endpoint-boundary-result.json").read_text(encoding="utf-8"))
    assert result["schema"] == "research-reddit-public-endpoint-boundary-v1"
    assert result["all_classifications_expected"] is True
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["challenge_solved"] is False and result["identity_rotated"] is False
    expected = {"www_json": "network_security_block", "api_json": "network_security_block",
                "old_json": "html_shell_no_json", "shreddit": "network_security_block"}
    assert {row["key"] for row in result["receipts"]} == set(expected)
    for row in result["receipts"]:
        assert row["classification"] == expected[row["key"]]
        raw = (RECEIPTS / row["raw_file"]).read_bytes()
        assert len(raw) == row["bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        if row["key"] == "old_json":
            assert b"Welcome to Reddit" in raw[:8192]


def test_reference_has_interface_boundary_not_full_claim():
    text = (ROOT / "references" / "reddit-public-endpoint-boundary-1.6.179.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "13bcba13bd1bad5aace04e8a76880b710337a8d595224967e874401832cc203c" in text
    assert "ae75c6b81667193838b246c85062a55563f67d6940c346f00a7a22615ead8614" in text