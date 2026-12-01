from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_anonymous_route_boundaries_1178.py"
RECEIPTS = ROOT / "assets" / "live-receipts-1.6.178" / "anonymous-route-boundaries"


def test_adapter_and_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "identity_rotated\": False" in source
    assert "challenge_solved\": False" in source
    result_path = RECEIPTS / "anonymous-route-boundaries-result.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["schema"] == "research-anonymous-route-boundaries-v1"
    assert result["all_classifications_expected"] is True
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["browser_profile_read"] is False and result["challenge_solved"] is False
    expected = {"jd_legacy_comment": "dead_endpoint", "amap_legacy_review": "endpoint_404",
                "amap_ssr_shell": "ssr_shell", "ks_graphql_introspection": "introspection_disabled",
                "ig_embed_captioned": "embed_no_comments"}
    for row in result["receipts"]:
        assert expected[row["key"]] == row["classification"]
        raw = (RECEIPTS / row["raw_file"]).read_bytes()
        assert len(raw) == row["bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]


def test_reference_describes_boundaries_without_full_claim():
    text = (ROOT / "references" / "anonymous-route-boundaries-1.6.178.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    for token in ("1234abb8152212526d0aeb1cd0612df7ad601eb41981911bc4ef553c46acc43f",
                  "25074c19814452b611bd0bce3a51914e60dc80c803d774168a2ad2423f5b1240"):
        assert token in text
