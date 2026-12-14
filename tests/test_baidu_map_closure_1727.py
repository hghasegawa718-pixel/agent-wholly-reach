from pathlib import Path
import hashlib, importlib.util, json

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = _paths.find_script(ROOT, "scripts/research_baidu_map_comments.py")
RECEIPTS = ROOT / "assets/live-receipts-1.6.326/baidu-map-closure"


def test_baidu_map_closure_logic():
    text = ADAPTER.read_text(encoding="utf-8")
    assert "anonymous tabbed public comments reach or exceed the site totalNum hint" in text
    assert "clean_receipts" in text and "complete_basis" in text


def test_baidu_map_live_receipt():
    manifest = json.loads((RECEIPTS / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((RECEIPTS / name).read_bytes()).hexdigest() == meta["sha256"]
    closure = json.loads((RECEIPTS / "closure.json").read_text(encoding="utf-8"))
    assert closure["uid"] == "6b3f478ebf5dd0723310af64"
    assert closure["public_hint"] == 28 == closure["unique_comments"]
    assert closure["clean_receipts"] == 30
    assert closure["complete"] is True
    assert "reply trees" in closure["scope"]
    raw = json.loads((RECEIPTS / "baidu-map-comments-result.json").read_text(encoding="utf-8"))
    assert all(r["http_status"] == 200 and not r["error"] for r in raw["receipts"])
