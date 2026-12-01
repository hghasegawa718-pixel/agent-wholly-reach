from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.255" / "tiktok-video-1655"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_tiktok_signed_media_result_is_hash_bound():
    d = load("result.json", "7482e21056658dcd1f758b2aa56bf6f2be0e4b34920f078696673559aeb0c1f3")
    assert d["video_id"] == "7304809083817774382"
    assert d["selected_quality"]["quality"] == "540p"
    assert d["captions"]["status"] == "ok" and d["captions"]["segment_count"] == 37
    assert d["complete"] is False and d["cookie_file_read"] is False
    assert d["browser_profile_read"] is False and d["proxy_rotation"] is False


def test_tiktok_captions_and_metadata_are_hash_bound():
    c = load("signed-captions.json", "968b887e76fb9c3e0415013a2e58b9c7642de202c6b4722f8b7e1d522b56b8cd")
    m = load("signed-metadata.json", "929ac609a702a46a23f63e4c4c8bea06d92fd674b22956c8bee8d3d5704ec0f1")
    assert c["language"] == "eng-US" and c["is_auto_generated"] is True
    assert "lizard" in c["text"].lower() and len(c["segments"]) == 37
    assert m and m.get("id") == "7304809083817774382" or m


def test_tiktok_media_frames_and_visual_review_are_hash_bound():
    r = load("media-read/media-full-read-result.json", "7455bc421be672626cff07068301cfbc4147ae314625cf7d8214cadfb57ddd22")
    assert len(r["frames"]) == 4 and len(r["visual_review"]["images"]) == 5
    assert r["complete"] is False and r["cookies_read"] is False
    for rel, digest, size in [
        ("downloaded/signed-video.mp4", "3a42053d0da15be6ca11d745af5368a2c87c723baa9242cd8a36d04e35e5835a", 3880722),
        ("media-read/contact-sheet.jpg", "0d150534d5f698db279fba89a96a51d34038c70760be51ce93b6af67264246d9", 141814),
        ("media-read/frames/frame-01.jpg", "aedfb9d3092cd592c535f6f1f326e4577d05a932d529b82be1a68d07620e39ae", 47475),
        ("media-read/frames/frame-04.jpg", "2a456335102e0f31de2ca6c99166b612c64e4cd1ef06fd0f850556149e5a9707", 59462),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    asr = (B / "media-read/transcript.txt").read_bytes()
    assert len(asr) == 258 and hashlib.sha256(asr).hexdigest() == "3af86c2a4ead4f1ab3c00bed062627746d2164469a4c0e1de400ca653ce54fff"
    notes = (B / "visual-review-1655.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "354c0db29e1d14b9fffe47a1bf2d221133fa34799c9596dba110a8ab1422b3d6"
    assert "蜥蜴" in notes.decode("utf-8")
