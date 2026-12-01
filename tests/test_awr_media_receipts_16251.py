from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.251"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_douyin_source_receipt_is_hash_bound():
    d = load("douyin-source-1211/douyin-video-result.json", "1f15310c8e43c590422a66ce0aa6329fcf2938d30b5b70bf6c040ef27ab8108d")
    assert d["status"] == "ok" and d["url"] == "https://www.douyin.com/video/7461071941089103155"
    assert d["media"]["bytes"] == 756459
    assert d["media"]["sha256"] == "7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe"


def test_douyin_media_reread_is_hash_bound():
    m = load("douyin-retained-read-1651/media-full-read-result.json", "f95d60a3ea3ac9e5c5535610f14d2693cbb9bbe71f9ba02e40a674db20e8c1d6")
    assert m["schema"] == "research-media-full-read-v1" and m["download_status"] == "direct_download"
    assert m["acquisition"] == "retained_local_bytes" and len(m["frames"]) == 4
    assert m["audio"]["file"] == "audio.m4a" and len(m["subtitles"]) == 0
    assert len(m["visual_review"]["images"]) == 5
    assert m["complete"] is False and m["cookies_read"] is False


def test_douyin_frames_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("douyin-retained-read-1651/downloaded/direct-media.mp4", "7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe", 756459),
        ("douyin-retained-read-1651/contact-sheet.jpg", "599b2ad109dcd8981b4dede96a4caae42321f0557daf20b7d566773d86612a1b", 49554),
        ("douyin-retained-read-1651/frames/frame-01.jpg", "0f4228a5ae3174b22d74af1104006e3f9245eb114907848a43aa082a3856dd02", 17117),
        ("douyin-retained-read-1651/frames/frame-04.jpg", "1c7a1cf93f857f5af2f79088c7428f37550cf6ce8a14a0075349ba087165afdc", 20434),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    asr = (B / "douyin-retained-read-1651/transcript.txt").read_bytes()
    assert len(asr) == 264 and hashlib.sha256(asr).hexdigest() == "39714a32bae2e33b58eea6f939562264336685e8a6a7173fa50ea9c96603d856"
    notes = (B / "douyin-retained-read-1651/visual-review-1651.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "4a4eef88d039ba8f5d3902b12516c7f3ebfb1ec6d07fd5a420e6857e75a6c151"
    assert "订单显示区域" in notes.decode("utf-8")
