from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_full_read.py")
V = ROOT / "assets" / "live-receipts-1.6.194" / "media-full-read-bili"
I = ROOT / "assets" / "live-receipts-1.6.194" / "media-full-read-image"


def test_mandatory_media_adapter_present():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "cookies_read\": False" in source
    assert "semantic_review_required\": True" in source
    assert "IMAGE_RE" in source


def test_video_full_read_receipt():
    d = json.loads((V / "media-full-read-result.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-media-full-read-v1"
    assert d["media_type"] == "video"
    assert d["download_status"] == "downloaded"
    assert len(d["media_files"]) == 1
    assert len(d["frames"]) == 4
    assert d["audio"]["transcription"] == "pending_agent_review"
    assert d["semantic_review_required"] is True and d["complete"] is False
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((V / "contact-sheet.jpg").read_bytes()).hexdigest() == "3a122a002bd45c19c5b5c967a8f23fab28c7e09b51f1c7aba915a1fadefb694c"
    assert hashlib.sha256((V / "audio.m4a").read_bytes()).hexdigest() == "2376935b055a993b7a81814a3237e3ab9d73b20905df112d41f1069e5ccb9319"


def test_image_route_receipt():
    d = json.loads((I / "media-full-read-result.json").read_text(encoding="utf-8"))
    assert d["media_type"] == "image"
    assert d["image"]["bytes"] == 224566
    assert d["image"]["sha256"] == "c4e870d358d64ce677e958c156d0e3fba466993d8e915fc81c5dc64937a9b696"
    assert d["complete"] is False


def test_reference_states_mandatory_rule():
    text = (ROOT / "references" / "mandatory-media-reading-1.6.194.md").read_text(encoding="utf-8")
    assert "必须实际获取视频并读取其中信息" in text
    assert "complete=false" in text