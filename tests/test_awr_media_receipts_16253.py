from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.253" / "instagram-video-1653"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_instagram_video_result_is_hash_bound():
    d = load("instagram-video-media-result.json", "a84b81f5c12fd2a7c4f97920e9b960095afb5319d8cc3b13e05dd3150fd20bf3")
    assert d["status"] == "ok" and d["shortcode"] == "DfajF1zvsbl"
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["browser_profile_read"] is False and d["identity_rotated"] is False
    assert d["media_read"]["visual_review_paths"]


def test_instagram_full_read_is_hash_bound():
    m = load("video-read/media-full-read-result.json", "0a282c8b112f0c4e710dc8f4768faa3094f1b53af756cd73b492cb5e94c3a5a6")
    assert m["schema"] == "research-media-full-read-v1"
    assert len(m["frames"]) == 4 and len(m["visual_review"]["images"]) == 5
    assert m["audio"]["file"] == "audio.m4a" and len(m["subtitles"]) == 0
    assert m["complete"] is False and m["cookies_read"] is False


def test_instagram_media_frames_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("retained-video.mp4", "7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0", 4244858),
        ("video-read/contact-sheet.jpg", "7705a596dc9f6219a4eb494b3294011324e6dce73f159f29c3f0025f3adf6f08", 72778),
        ("video-read/frames/frame-02.jpg", "09cad0b85f493685979db053ccf17e3085bf0e859f1053da914505e3eb2fd46b", 43633),
        ("video-read/frames/frame-03.jpg", "a936af694549afbb7d5bc5636d8d0586830ef733838379921035ccc4d5be2fe1", 36559),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    asr = (B / "video-read/transcript.txt").read_bytes()
    assert len(asr) == 9 and hashlib.sha256(asr).hexdigest() == "5961e0ef0d7be2a5a0452c5b17c4dd78be43b8c8f45b64ef0982a7b45df34858"
    notes = (B / "visual-review-1653.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "356826e59ed8db0a37803f647c08a33aef213a1d1fd770922771c7414ced857c"
    assert "握手" in notes.decode("utf-8")
