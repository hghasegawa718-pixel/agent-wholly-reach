from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.249"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_youtube_ytdlp_receipt_is_hash_bound():
    d = load("youtube-artemis-video/ytdlp-result.json", "7b625e2bba4d22886d86f22809bd824a54aca1c6d00815d81fe8d102bd5d486d")
    assert d["status"] == "downloaded" and d["platform"] == "youtube"
    assert d["video_url"] == "https://www.youtube.com/watch?v=Ke6XX8FHOHM"
    assert d["proxy"] == "http://127.0.0.1:7890"
    assert d["cookie_browser"] is None and d["automatic_retries"]["network"] == 2


def test_youtube_media_read_is_hash_bound():
    m = load("youtube-artemis-read/media-full-read-result.json", "e2f1bd5f09792fae377e6bec84b3246a66291f5df6f6692e0ebeb3d476c3e87b")
    assert m["schema"] == "research-media-full-read-v1" and m["download_status"] == "downloaded"
    assert len(m["frames"]) == 4 and m["audio"]["file"] == "audio.m4a"
    assert len(m["subtitles"]) == 3 and len(m["visual_review"]["images"]) == 5
    assert m["complete"] is False and m["cookies_read"] is False and m["identity_rotated"] is False


def test_downloaded_media_subtitles_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("youtube-artemis-read/downloaded/Ke6XX8FHOHM.webm", "ba556e64418174b6e0d2f419fa63c7709f7c1baa6815c39fc27510710584514b", 13896665),
        ("youtube-artemis-read/downloaded/Ke6XX8FHOHM.en.vtt", "e6d09017d5aed2eed7a4940b0569ed80f20cbff79ed0918a7e27c647e1888a88", 11284),
        ("youtube-artemis-read/contact-sheet.jpg", "992255be5408e311df500f70638695763d3fdf3a16d35cbcbdcf82adf5e28746", 30868),
        ("youtube-artemis-read/frames/frame-01.jpg", "8e29f23847dac985020ae5c756eba30ed650a0e8d8426dd539e2e7680b24581d", 13457),
        ("youtube-artemis-read/frames/frame-04.jpg", "86c036fef529eab7581fac6016d4121b7d1d1ee9713df543dd8fa1c51d873df7", 8796),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    notes = (B / "youtube-artemis-read/visual-review-1649.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "11fea4d2153c2fd26ea3e7a15a1d52f66d521a48b76f3ec5c26fd63b171a39a4"
    text = notes.decode("utf-8")
    assert "39B" in text and "322" in text and "Orion" in text

