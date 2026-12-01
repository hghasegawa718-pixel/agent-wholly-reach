from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_instagram_embed_rest_boundary_1183.py"
R = ROOT / "assets" / "live-receipts-1.6.183" / "instagram-embed-rest-boundary"


def test_embed_rest_boundary_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "automatic_retries\": 0" in source
    result = json.loads((R / "instagram-embed-rest-boundary-result.json").read_text(encoding="utf-8"))
    assert result["schema"] == "research-instagram-embed-rest-boundary-v1"
    assert result["media_id"] == "4024683550010689253"
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["identity_rotated"] is False and result["challenge_solved"] is False
    assert result["usable_comment_endpoints"] == []
    assert [r["classification"] for r in result["rest_requests"]] == [
        "html_login_shell", "html_login_shell", "api_status_fail"]
    assert hashlib.sha256((R / "embed.html").read_bytes()).hexdigest() == result["embed_sha256"]
    for row in result["rest_requests"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_reference_does_not_promote_boundary_to_full_tree():
    text = (ROOT / "references" / "instagram-embed-rest-boundary-1.6.183.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "fca640bc3a963b7bac17b062cc3f66fd0ef5819f53aab2dd46017cee314a1137" in text
    assert "92afa60c10ee8b0a97cf8a98af662a9d3f02703ecd3d36c7676c979bccd5d6a4" in text