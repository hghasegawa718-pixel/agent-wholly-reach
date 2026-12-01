from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "research_public_reader_boundary_1189.py"
R = ROOT / "assets" / "live-receipts-1.6.189" / "public-reader-boundary"


def test_public_reader_boundary_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "automatic_retries\": 0" in source
    d = json.loads((R / "public-reader-boundary-result.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-public-reader-boundary-v1"
    assert d["all_expected"] is True and d["complete"] is False
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert len(d["receipts"]) == 6
    expected = ["READER_NOT_FOUND", "READER_NOT_FOUND", "VERIFICATION_SHELL",
                "RATE_LIMITED", "RATE_LIMITED"]
    assert [r["classification"] for r in d["receipts"][:5]] == expected
    assert d["receipts"][5]["classification"] in ("RATE_LIMITED", "HTTP_404")
    for row in d["receipts"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert len(raw) == row["raw_bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_reference_keeps_scope():
    text = (ROOT / "references" / "public-reader-boundary-1.6.189.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "7dd183b5fc825622333524e33479eecdf9c079c945d9217f5eaecc0b4c6fa324" in text