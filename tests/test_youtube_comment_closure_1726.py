from pathlib import Path
import hashlib, json, importlib.util
ROOT = Path(__file__).resolve().parents[1]
ADAPTER = _paths.find_script(ROOT, "scripts/research_youtube_comments_api.py")
RECEIPTS = ROOT / "assets/live-receipts-1.6.325/youtube-comment-closure"


def test_youtube_closure_logic_and_defaults():
    spec = importlib.util.spec_from_file_location("yt_closure_adapter", ADAPTER)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.coverage_closed(806, 806, []) is True
    assert mod.coverage_closed(806, 805, []) is False
    assert mod.coverage_closed(806, 806, [{"error": "x"}]) is False
    text = ADAPTER.read_text(encoding="utf-8")
    assert "anonymous Innertube continuations reach or exceed the public comment_count_hint" in text
    assert "default=5000" in text and "default=40" in text and "default=20000" in text


def test_youtube_live_closure_receipt():
    manifest = json.loads((RECEIPTS / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False and manifest["tokens_read"] is False
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((RECEIPTS / name).read_bytes()).hexdigest() == meta["sha256"]
    closure = json.loads((RECEIPTS / "closure.json").read_text(encoding="utf-8"))
    assert closure["video_id"] == "LF9sd-2jCoY"
    assert closure["public_hint"] == 806 == closure["unique_comments"]
    assert closure["root_comments"] == 689 and closure["reply_comments"] == 117
    assert closure["failed_pages"] == 0 and closure["complete"] is True
    assert closure["new_ids_beyond_prior"] >= 2
    assert "hidden/deleted" in closure["scope"]
    raw = json.loads((RECEIPTS / "youtube-innertube-result.json").read_text(encoding="utf-8"))
    assert len(raw["comments"]) == 806
    assert all(row.get("id") for row in raw["comments"])



def test_youtube_media_actually_viewed():
    root = ROOT / "assets/live-receipts-1.6.325/youtube-media-read"
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == meta["sha256"]
    review = json.loads((root / "media-review.json").read_text(encoding="utf-8"))
    assert review["video_id"] == "LF9sd-2jCoY"
    assert len(review["frames"]) == 6
    assert len(review["model_viewed"]) == 7
    assert review["media"]["video"]["bytes"] > 0
    assert review["media"]["audio"]["bytes"] > 0
    assert "manifold" in " ".join(review["visual_observations"]).lower()
