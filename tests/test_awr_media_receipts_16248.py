from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.248" / "x-video-tesla-1648"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_x_video_receipt_is_hash_bound():
    d = load("x-video-media-result.json", "ba9ea09a784d9b06ddf59afcd4fb091b9450cc3b789ead0f9242f15b566f8b9d")
    assert d["schema"] == "research-x-video-media-v1" and d["status_id"] == "2124222447855743019"
    assert d["selected_media"]["width"] == 1280 and d["selected_media"]["height"] == 720
    assert abs(d["selected_media"]["duration"] - 46.506) < 0.001
    assert d["media_read"]["frames"] == 4 and len(d["media_read"]["visual_review_paths"]) == 5
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["identity_rotated"] is False and d["automatic_retries"] == 0


def test_downloaded_media_and_visual_review_are_hash_bound():
    f = load("fxtwitter-status.json", "29a5321760236f15fb0ed878dca3497217f46cfef006222b3e2556afa9c36259")
    m = load("video-read/media-full-read-result.json", "665e1ebf42f5e1d8e4556110ea0b77be899171c7c450c001124407f578f8d8bc")
    for rel, digest, size in [
        ("video-read/downloaded/direct-media.mp4", "79dba33ae6256b44cdc4542c85debf52c6d4a185ddafd1ee95e4ab363bef50ff", 6327642),
        ("video-read/contact-sheet.jpg", "c30dc9b50fde540cc1f978127532d589afe4e988aef40d221f8c19fcc2b252c7", 49550),
        ("video-read/frames/frame-01.jpg", "4e95795487884c9f3b9baa426027ebb15e14de6e5f9e417631b0560188917e65", 15286),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    notes = (B / "visual-review-1648.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "cb7a8397b895a08b2f8a3d123800394cdd6b191a7abdcdfa545f40c6c1ab2c8e"
    assert "Self-Driving Engaged" in notes.decode("utf-8")
    assert "12:37" in notes.decode("utf-8")
    assert f and m


