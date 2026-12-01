from pathlib import Path
import hashlib, json
import pytest

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.193" / "ytdlp-bilibili"


def test_bundled_ytdlp_bilibili_metadata():
    result_path = R / "ytdlp-result.json"
    if not result_path.is_file():
        pytest.skip("historical assets/live-receipts-1.6.193 excluded in slim package")
    result = json.loads(result_path.read_text(encoding="utf-8"))
    assert result["schema"] == "research-video-ytdlp-v1"
    assert result["platform"] == "bilibili"
    assert result["status"] == "metadata_only"
    assert result["commands"][0]["returncode"] == 0
    assert result["cookie_browser"] is None
    assert hashlib.sha256(result_path.read_bytes()).hexdigest() == "f08ee8a909396e537cdd6479bfc3996d5155fad6242ebec23ce4a93457d9cc07"
    info = R / "BV1GJ411x7h7.info.json"
    assert hashlib.sha256(info.read_bytes()).hexdigest() == "17e036c4a0142e8c9f3fe75375d6bfe442c28d4c859df1946bbc25752818a910"


def test_reference_keeps_metadata_scope():
    text = (ROOT / "references" / "ytdlp-bilibili-metadata-1.6.193.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "BV1GJ411x7h7" in text