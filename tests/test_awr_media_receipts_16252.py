from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.252" / "kuaishou-video-1652"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_kuaishou_media_result_is_hash_bound():
    d = load("kuaishou-video-media-result.json", "1216a15dee0ccaccf737af8901af315c0b7db595e9fab5b9bd7a14047f09634c")
    p = load("photo-info.json", "1f13445bb5e68b6f816dcd88e2e7f55dbb0936253e96cc8b4b198741de00d24c")
    assert d["schema"] == "research-kuaishou-video-media-v1"
    assert d["photo_id"] == "3x939pzdn2kawvw" and d["frames"] == 4
    assert d["visual_review_images"] == 5 and d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert p and p.get("response") or p.get("photo")


def test_kuaishou_full_read_is_hash_bound():
    m = load("media/media-full-read-result.json", "64d221a3ccbfa51537cd387a727a12f6ce6c7876acdd5c5253a5914dfe0253ee")
    assert m["schema"] == "research-media-full-read-v1"
    assert len(m["frames"]) == 4 and len(m["visual_review"]["images"]) == 5
    assert m["audio"]["file"] == "audio.m4a" and len(m["subtitles"]) == 0
    assert m["complete"] is False and m["cookies_read"] is False


def test_kuaishou_media_frames_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("media/downloaded/direct-media.mp4", "5fd78a66a814382d7c31baa29306dac656842bcc107ef5a13242c677aa9d78cd", 9557027),
        ("media/contact-sheet.jpg", "cbbceef7002fae6a989be892af5f41e3448db898846608ee140305295a08b8a4", 158993),
        ("media/frames/frame-01.jpg", "fd3e1a12d63f1a3b93f46fc289023e10c173222c19932b64ca128ad4d1f128b1", 45294),
        ("media/frames/frame-04.jpg", "8abff752a50919834931e4581f359855555155cb7bcaaf2607679a57acdf3ea9", 91583),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    asr = (B / "media/transcript.txt").read_bytes()
    assert len(asr) == 9 and hashlib.sha256(asr).hexdigest() == "5961e0ef0d7be2a5a0452c5b17c4dd78be43b8c8f45b64ef0982a7b45df34858"
    notes = (B / "visual-review-1652.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "6426ca2166be86780a9586da4baf9f12103e1d18e2a15871d552bbc80d567b99"
    assert "霍启刚" in notes.decode("utf-8")
