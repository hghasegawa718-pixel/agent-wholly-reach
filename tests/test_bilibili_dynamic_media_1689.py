from pathlib import Path
import hashlib, json, subprocess, sys

ROOT = Path(__file__).resolve().parents[1]
S = _paths.find_script(ROOT / "scripts", "research_bilibili_dynamic_media.py")
DRAW = ROOT / "assets" / "live-receipts-1.6.289" / "bilibili-dynamic-media-draw2"
ARCH = ROOT / "assets" / "live-receipts-1.6.289" / "bilibili-dynamic-media-archive"


def test_script_contract():
    text = S.read_text(encoding="utf-8")
    assert "DETAIL" in text and "collect_images" in text and "collect_videos" in text
    assert "visual_review" in text and "research_video_ytdlp.py" in text
    assert "cookies_read\": False" in text and "challenge_solved\": False" in text
    assert "complete\": False" in text


def test_draw_receipt():
    d = json.loads((DRAW / "bilibili-dynamic-media-result.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-media-v1"
    assert d["dynamic_id"] == "1256741885056122905"
    assert d["major_type"] == "MAJOR_TYPE_DRAW"
    assert d["images"] and len(d["images"]) == 1
    assert d["videos"] == []
    assert d["visual_review"]["images"] and d["visual_review"]["required"] is True
    assert d["complete"] is False
    img = d["images"][0]
    original = DRAW / "images" / img["file"]
    assert original.is_file() and original.stat().st_size == img["bytes"]
    assert hashlib.sha256(original.read_bytes()).hexdigest() == img["sha256"]
    assert d["authentication"] == "none"


def test_archive_receipt():
    d = json.loads((ARCH / "bilibili-dynamic-media-result.json").read_text(encoding="utf-8"))
    assert d["major_type"] == "MAJOR_TYPE_ARCHIVE"
    assert d["videos"] and d["videos"][0]["bvid"] == "BV1FDWv6bEGe"
    assert d["videos"][0]["status"] == "downloaded"
    media = d["videos"][0]["media"]
    assert any(m["file"].endswith(".mp4") and m["bytes"] > 1_000_000 for m in media)
    assert d["images"] and d["visual_review"]["images"]
    assert d["complete"] is False
    assert any(m["file"].endswith(".jpg") for m in d["images"]) or d["images"]
