from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets/live-receipts-1.6.293/bilibili-video-full-read/media-full-read-result.json"


def test_video_full_media_receipt():
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-media-full-read-v1"
    assert d["url"] == "https://www.bilibili.com/video/BV1FDWv6bEGe"
    assert d["download_status"] == "downloaded"
    assert d["media_files"][0]["bytes"] == 50434625
    assert d["media_files"][0]["sha256"] == "830243846e685af9480766e0aca2b06f986187d607b8e69a807287043d6d6bae"
    assert d["probe"]["streams"][0]["codec_name"] == "av1"
    assert d["probe"]["streams"][1]["codec_type"] == "audio"
    assert len(d["frames"]) == 8
    assert len(d["visual_review"]["images"]) == 9
    assert d["visual_review"]["required"] is True
    assert d["audio"]["bytes"] == 15084975
    assert d["audio"]["extraction"] == "aac_reencode"
    assert d["subtitles"] == []
    assert len(d["frame_ocr"]) == 8
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False


def test_semantic_review_reference_exists():
    p = ROOT / "references/bilibili-video-media-read-1.6.293.md"
    s = p.read_text(encoding="utf-8")
    for phrase in ("view_image", "你们说这个副本里面", "我们跟着他去打小怪", "我去我变羊了"):
        assert phrase in s

