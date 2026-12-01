from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.254" / "tumblr-images-1654"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_tumblr_media_result_is_hash_bound():
    d = load("tumblr-post-media-result.json", "2de3f99be3b55c78509f1e7bd5ecc10b246b81417a4fc0fb96e10bbf6262fa2e")
    assert d["schema"] == "research-tumblr-post-media-v1" and d["post_id"] == "832577330595643392"
    assert d["media_found"]["images"] == 8 and len(d["items"]) == 4
    assert all(len(i["visual_review_paths"]) == 1 for i in d["items"])
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["browser_profile_read"] is False and d["identity_rotated"] is False
    load("browser-bridge-stdout.json", "59e19f09711ef3ecb800dfbc5c7bccf97f4e2613f4cc38253726c9720f7e729a")


def test_tumblr_images_and_visual_review_are_hash_bound():
    for rel, digest, size in [
        ("read-0/image-view.png", "f85193dc8a32a130601ae74005761a5f22bdd71e9f7dbf98117c34de66467925", 70790),
        ("read-1/image-view.gif", "4bb80080ab88d45adb701fbfdc1c753a00706c68082fe403ad690daf55eddd5a", 17124),
        ("read-2/image-view.png", "9baa5787a8f9b65a5a1c149a682d04ff573201a8a31c6310a118e137b6472a25", 27631),
        ("read-3/image-view.png", "7ce2ed6adc5eacb278d827b20403abd69974f8152ebf8b8a1d480e1fbe2e545d", 99118),
    ]:
        raw = (B / rel).read_bytes()
        assert len(raw) == size and hashlib.sha256(raw).hexdigest() == digest
    notes = (B / "visual-review-1654.md").read_bytes()
    assert hashlib.sha256(notes).hexdigest() == "eed8ec6955ee470ef92225409b85de22a88cd45da9de6204027f65eec21d6ea4"
    text = notes.decode("utf-8")
    assert "tumblr staff" in text and "BETTS" in text

