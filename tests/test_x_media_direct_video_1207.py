from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
DISC = _paths.find_script(ROOT / "scripts", "research_media_discovery_enforce.py")
READ = _paths.find_script(ROOT / "scripts", "research_media_full_read.py")
FIRST = ROOT / "assets" / "live-receipts-1.6.207" / "media-discovery-x-1207" / "media-discovery-result.json"
SECOND = ROOT / "assets" / "live-receipts-1.6.207" / "media-discovery-x-1207b" / "media-discovery-result.json"
MP4 = ROOT / "assets" / "live-receipts-1.6.207" / "direct-mp4-1207b" / "media-full-read-result.json"


def test_adapters_have_direct_media_route():
    d = DISC.read_text(encoding="utf-8")
    r = READ.read_text(encoding="utf-8")
    assert 'priority = {"direct_media": 0, "declared_media": 1, "video_page": 2}' in d
    assert "DIRECT_VIDEO_RE" in r and '"status": "direct_download"' in r
    assert hashlib.sha256(DISC.read_bytes()).hexdigest() == "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"
    assert hashlib.sha256(READ.read_bytes()).hexdigest() == "07beccc3f6b1752e0a41545b942e59791533974da21d3a1c79c298e5d0c1ac4f"


def test_discovery_improves_and_direct_mp4_is_read():
    first = json.loads(FIRST.read_text(encoding="utf-8"))
    second = json.loads(SECOND.read_text(encoding="utf-8"))
    mp4 = json.loads(MP4.read_text(encoding="utf-8"))
    assert first["discovered_count"] == 1694 and first["processed_count"] == 6
    assert sum(1 for row in first["processed"] if row["media_acquired"]) == 4
    assert sum(1 for row in second["processed"] if row["media_acquired"]) == 6
    assert all(row["kind"] == "direct_media" for row in second["processed"])
    assert second["complete"] is False and second["cookies_read"] is False
    assert mp4["download_status"] == "direct_download"
    assert mp4["media_files"][0]["bytes"] == 241080
    assert mp4["media_files"][0]["sha256"] == "e723daed16bc10176b4b60c404f5e206466ed54d967b12fdf7d09f37aadf44e4"
    assert len(mp4["frames"]) == 2 and mp4["complete"] is False
    assert hashlib.sha256(FIRST.read_bytes()).hexdigest() == "355e76215e2236f3d1f3ed3adeeff4456eb82c8601a93047923afb7ffa16ff9f"
    assert hashlib.sha256(SECOND.read_bytes()).hexdigest() == "9981069f7fe8bed22251f6a9a091099aa8ab31d4a7630c0b378f44679897d933"
    assert hashlib.sha256(MP4.read_bytes()).hexdigest() == "75f927e41e02ddb278f0722a562d9cad3c15812397f952c24c16880a3c8e7700"
    text = (ROOT / "references" / "x-media-direct-video-1.6.207.md").read_text(encoding="utf-8")
    assert "direct_download" in text and "complete=false" in text
