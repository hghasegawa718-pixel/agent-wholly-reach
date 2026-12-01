from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.250"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_wbi_search_and_ytdlp_route_are_hash_bound():
    s = load("bili-wbi-search/bilibili-wbi-search-result.json", "aae608aafb40a8dda50faf738aa95dddb88b88fc1359282dc317188bd8844fcc")
    d = load("bili-video/ytdlp-result.json", "e66bb55d1abdc5fdd6ecb12bea9b47513adb1c2ad5117e1005841d4bcca816f8")
    assert s["status"] == "ok" and s["videos_returned"] == 10
    assert any(v["bvid"] == "BV1L6Hc6nEQK" for v in s["videos"])
    assert d["status"] == "downloaded" and d["platform"] == "bilibili"
    assert d["video_url"] == "https://www.bilibili.com/video/BV1L6Hc6nEQK"
    assert d["cookie_browser"] is None


def test_bilibili_media_read_is_hash_bound():
    m = load("bili-read/media-full-read-result.json", "88d2e1e3e5be04ddd8aa0f36da84d5e08d3cab0311589e7b6ea7ff5e328f94f9")
    assert m["schema"] == "research-media-full-read-v1" and m["download_status"] == "downloaded"
    assert len(m["frames"]) == 4 and m["audio"]["file"] == "audio.m4a"
    assert len(m["subtitles"]) == 0 and len(m["visual_review"]["images"]) == 5
    assert m["complete"] is False and m["cookies_read"] is False


def test_bilibili_media_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("bili-video/BV1L6Hc6nEQK.mp4", "667ace590b52e5af1201b1ef45baa6aa7c8c6440aebd153f0712ebae9c96e0e4", 5650406),
        ("bili-read/contact-sheet.jpg", "c3d33f951760d8bf525b202ed5a74004df2294ba37371fd372fefe36ea80c5b1", 84762),
        ("bili-read/frames/frame-01.jpg", "3b5698335c5ed62231ce74a988c26638577c74b8a556deb78e1f076747723f0b", 25202),
        ("bili-read/frames/frame-04.jpg", "b14daa18af1289918dac77126a7617903aaf68ff72b8d106c6a63de5c65ab7eb", 58829),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    asr = (B / "bili-read/transcript.txt").read_bytes()
    assert len(asr) == 262 and hashlib.sha256(asr).hexdigest() == "45e31a7bad34ec985385b91b673726780675eecd1bae71a7c364f4de449ed814"
    notes = (B / "bili-read/visual-review-1650.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "299ff4d28a3956f1d804863f9bb0b7f031a3dc0717f48903f04f7ea34d79a1ab"
    assert "Bert Dicht" in notes.decode("utf-8")

