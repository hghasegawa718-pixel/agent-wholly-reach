from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.243"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_nitter_timeline_union_is_hash_bound():
    u = load("nitter-timeline-union/nitter-timeline-union.json", "c6eac4c6fa925708cda2c7e1beabb65f51452c4f2a024bf1c38980c4cb9af041")
    assert u["base_status_count"] == 1695
    assert u["new_status_count"] == 100
    assert u["union_status_count"] == 1795
    assert len(u["timeline_receipts"]) == 20
    assert u["search_union"]["status_count"] == 1695
    assert u["network_used"] is False and u["cookies_read"] is False
    assert u["complete"] is False


def test_timeline_receipts_include_success_and_boundaries():
    reuters = load("nitter-timeline-reuters/result.json", "4ba0a19b57db36a03ba72972ae9edbcd95c684679a111e83299cece01d5c8469")
    ap = load("nitter-timeline-AP/result.json", "fb7bf15bf4ba6ae5927d5e332bbfb851ec40f15d534b608d8eee35faff5af13a")
    wired = load("nitter-timeline-Wired/result.json", "d115b726898115c35fa19de19c471d9741a666ef4d39fc722f3b1d39036a046b")
    assert [d["unique_status_ids"] for d in (reuters, ap, wired)] == [20, 20, 17]
    assert all(d["mode"] == "timeline" and d["format"] == "rss" for d in (reuters, ap, wired))
    assert all(d["proxy_used"] == "http://127.0.0.1:7890" for d in (reuters, ap, wired))
    limited = load("nitter-timeline-TheVerge/result.json", "89abe748ffbe7d2131312db681ab6509d55193c7e7305e20fcbd931d15f1ebe6")
    failed = load("nitter-timeline-apple/result.json", "aeb849a7ae14ee0fd7d9fb1612342cb2c65c00452f34323fcb193a3238929f88")
    assert limited["stop_reason"] == "RATE_LIMITED" and limited["unique_status_ids"] == 0
    assert failed["stop_reason"] == "HTTP_ERROR" and failed["unique_status_ids"] == 0
    assert all(d["complete"] is False for d in (reuters, ap, wired, limited, failed))


def test_readiness_and_union_adapter_are_hash_bound():
    r = load("nitter-readiness/result.json", "559e85bf6d4afca2cbff79879055a50a1cdf38225470694be43c564936c3be39")
    assert len(r["healthy_by_capability"]["timeline"]) == 6
    assert len(r["healthy_by_capability"]["search"]) == 3
    raw = (ROOT / "scripts/research_nitter_timeline_union_1643.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "98957b94e7562870a9031ce7b17bda0bf8d68dd77ff30b02dd7c9f2020ebefc2"
