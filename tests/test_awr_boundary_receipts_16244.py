from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.244"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_html_timeline_union_is_hash_bound():
    u = load("nitter-html-union-1644/nitter-timeline-union.json", "2d5cb43744323de6250218d32cc67974ff24a2c83ec2b08674f84a5a555db22f")
    assert u["base_status_count"] == 1795
    assert u["new_status_count"] == 1623
    assert u["union_status_count"] == 3418
    assert len(u["timeline_receipts"]) == 13
    assert u["network_used"] is False and u["cookies_read"] is False
    assert u["complete"] is False


def test_html_timeline_success_receipts_are_hash_bound():
    reuters = load("nitter-timeline-html-reuters-deep/result.json", "f89e77880bf794b39336072729e6f9ec71b8a5193eee28022d591d1c715ae279")
    ap = load("nitter-timeline-html-AP/result.json", "6aac891062d61c2cdb2e0e8f81f3114116cad177745299ae17735a0cdf9abd2b")
    nasa = load("nitter-timeline-html-NASA/result.json", "e2e92e9bff8882ac93d7d7fe5eb281db79673f0aca116340d91448b414d2ca65")
    assert [d["unique_status_ids"] for d in (reuters, ap, nasa)] == [300, 198, 186]
    assert [d["pages_read"] for d in (reuters, ap, nasa)] == [15, 10, 10]
    assert all(d["format"] == "html" and d["mode"] == "timeline" for d in (reuters, ap, nasa))
    assert all(d["stop_reason"] == "PAGE_LIMIT" for d in (reuters, ap, nasa))
    assert all(d["complete"] is False for d in (reuters, ap, nasa))


def test_html_timeline_boundaries_and_adapter_are_hash_bound():
    mizuki = load("nitter-timeline-html-reuters/result.json", "f1608620da742247e1ed49a562efbd589cc041de5dd7c4e03e5da880b4f3118d")
    shitter = load("nitter-timeline-html-shitterthepixoracom/result.json", "a6c7c148426621cb87220bf73b8626faf69d5a39a59fcd598f6f8b4347d72fb4")
    kareem = load("nitter-timeline-html-nitterkareemone/result.json", "4c4a9992fd13a1c37779563e02517e107a42534304c4575e6a8ad3ff2141ec60")
    assert mizuki["stop_reason"] == "BOT_CHECK"
    assert shitter["stop_reason"] == "NO_PUBLIC_ITEMS"
    assert kareem["stop_reason"] == "BOT_CHECK"
    assert all(d["unique_status_ids"] == 0 and d["complete"] is False for d in (mizuki, shitter, kareem))
    raw = (ROOT / "scripts/research_nitter_timeline_union_1644.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "e0dce7ec44f7340cd0dc8193f7fa55156ebe0801be760c504b74891ce4678a63"
    raw_old = (ROOT / "scripts/research_nitter_timeline_union_1643.py").read_bytes()
    assert hashlib.sha256(raw_old).hexdigest() == "98957b94e7562870a9031ce7b17bda0bf8d68dd77ff30b02dd7c9f2020ebefc2"
