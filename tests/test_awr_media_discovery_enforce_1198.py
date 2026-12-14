from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_media_discovery_enforce as md
P = ROOT / "assets" / "live-receipts-1.6.198" / "media-discovery-smoke" / "media-discovery-result.json"
V = ROOT / "assets" / "live-receipts-1.6.198" / "media-discovery-smoke" / "media-00" / "media-full-read-result.json"
I = ROOT / "assets" / "live-receipts-1.6.198" / "media-discovery-smoke" / "media-01" / "media-full-read-result.json"
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_discovery_enforce.py")


def test_url_classification_and_redaction():
    assert md.clean_url("https://www.bilibili.com/video/BV1GJ411x7h7")[1] == "video_page"
    assert md.clean_url("https://example.com/a.png")[1] == "direct_media"
    assert md.clean_url("https://example.com/a.mp4?token=abcdefghijklmnopqrstuvwxyz")[1] == "signed_url_skipped"
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"


def test_discovery_receipt_and_no_token_persistence():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["scan"]["files_scanned"] == 1
    assert d["scan"]["signed_skipped"] == 1
    assert d["discovered_count"] == 2 and d["processed_count"] == 2
    assert all(row["media_acquired"] for row in d["processed"])
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["semantic_review_required"] is True
    assert "abcdefghijklmnopqrstuvwxyz" not in P.read_text(encoding="utf-8")
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "6f14316ceb651dc402d3ca3d62429b71e2d7c4d20d18e37e391d6edf32b49a5f"


def test_video_and_image_are_actually_read():
    v = json.loads(V.read_text(encoding="utf-8"))
    assert v["download_status"] == "downloaded"
    assert v["media_files"] and v["frames"] and v["contact_sheet"] and v["audio"]
    assert v["semantic_review_required"] is True and v["complete"] is False
    assert hashlib.sha256(V.read_bytes()).hexdigest() == "e6ccdf919d7bea6d3a38c644053a772cec0f725c0bbc5aa410342fcc1ae87017"
    i = json.loads(I.read_text(encoding="utf-8"))
    assert i["media_type"] == "image" and i["image"]["bytes"] == 224566
    assert i["image"]["sha256"] == "c4e870d358d64ce677e958c156d0e3fba466993d8e915fc81c5dc64937a9b696"
    assert i["complete"] is False
    assert hashlib.sha256(I.read_bytes()).hexdigest() == "32ec39400e7df75761dbcf79564b556320739a3fd777ab6b8de59eb27175f889"