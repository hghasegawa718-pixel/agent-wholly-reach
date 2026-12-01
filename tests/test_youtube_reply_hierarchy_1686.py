from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets/live-receipts-1.6.286/yt-hierarchy-proxy/youtube-innertube-result.json"
DOC = ROOT / "references/youtube-reply-hierarchy-1.6.286.md"


def test_youtube_hierarchy_receipt():
    assert DOC.is_file() and R.is_file()
    j = json.loads(R.read_text(encoding="utf-8"))
    assert j["schema"] == "research-youtube-innertube-comments-v1"
    assert j["video_id"] == "dQw4w9WgXcQ"
    assert j["root_comments"] == 20
    assert j["reply_comments"] == 30
    assert j["unique_comments"] == 50
    assert j["transport_retries"] == 0
    assert j["cookies_read"] is False
    assert j["complete"] is False
    rows = j["comments"]
    assert sum(1 for r in rows if r.get("depth") == 0) == 20
    parents = [r for r in rows if r.get("depth") == 1]
    assert len(parents) == 30
    assert all(r.get("parent_id") for r in parents)


def test_youtube_hierarchy_receipt_sha256():
    assert hashlib.sha256(R.read_bytes()).hexdigest()