from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_discovery_enforce.py")
P = ROOT / "assets" / "live-receipts-1.6.208" / "media-discovery-x-1208" / "media-discovery-result.json"
ROOTDIR = P.parent


def test_default_budget_is_twenty_four():
    source = SCRIPT.read_text(encoding="utf-8")
    assert 'default=24' in source
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"


def test_twenty_four_direct_media_items_acquired():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["discovered_count"] == 1694 and d["processed_count"] == 24
    assert sum(1 for row in d["processed"] if row["media_acquired"]) == 24
    assert all(row["kind"] == "direct_media" for row in d["processed"])
    assert d["cookies_read"] is False and d["tokens_read"] is False and d["complete"] is False
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "0a24e408c70b6cd03cbf4c73c4f8362c5784a463c87ac997735db56fa2d61ae4"
    rows = [json.loads(q.read_text(encoding="utf-8")) for q in sorted(ROOTDIR.glob("media-*/media-full-read-result.json"))]
    assert len(rows) == 24
    assert sum(1 for row in rows if row.get("media_type") == "image") == 22
    assert sum(1 for row in rows if row.get("media_type") == "video") == 2
    videos = [row for row in rows if row.get("download_status") == "direct_download"]
    assert len(videos) == 2
    assert {row["media_files"][0]["bytes"] for row in videos} == {241080, 284369}
    assert "a41f81465da39bbd827685326dfd96e3446abc21225a2be82430dba7ed27bf0a" in {row["media_files"][0]["sha256"] for row in videos}
    assert sum(len(row.get("frames") or []) for row in rows) == 4
    text = (ROOT / "references" / "x-media-budget-24-1.6.208.md").read_text(encoding="utf-8")
    assert "complete=false" in text and "24" in text
