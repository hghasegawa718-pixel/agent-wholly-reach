import pytest
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets/live-receipts-1.6.307/bilibili-video-reread2/media-full-read-result.json"
SCRIPT = _paths.find_script(ROOT, "scripts/research_media_full_read.py")

def test_local_file_bypasses_network_download():
    source = SCRIPT.read_text("utf-8")
    assert "local_direct = bool(args.local_file and Path(args.local_file).is_file())" in source
    assert "retained_local_bytes" in source
    assert "if local_direct or direct_url:" in source

@pytest.mark.skip(reason='requires historical local-file receipt assets')
def test_local_reread_receipt_contains_visual_paths():
    d = json.loads(RESULT.read_text("utf-8"))
    assert d["download_status"] == "direct_download" and d["acquisition"] == "retained_local_bytes"
    assert len(d["frames"]) == 8 and isinstance(d["audio"], dict)
    assert len(d["visual_review"]["images"]) == 9
    assert d["complete"] is False
    paths = [row["absolute_path"] for row in d["visual_review"]["images"]]
    assert any(path.endswith("contact-sheet.jpg") for path in paths)
    assert all(pathlib.Path(path).is_file() for path in paths)
