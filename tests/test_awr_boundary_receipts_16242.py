from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.242"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_nitter_host_retry_receipt_is_hash_bound():
    d = load("nitter-retry-meowing-1642/nitter-search-rss-result.json", "46c7bf09a264f27ea30b6725351a6be5009009c6cf69a1a67f5610ed2e466113")
    assert d["ok"] is True and d["instance"] == "nitter.meowing.monster"
    assert d["unique_status_count"] == 20
    rows = {row["query"]: row for row in d["query_rows"]}
    assert rows["from:SAP"]["items_found"] == 20
    for query in ("from:Apple", "from:Baidu", "from:ByteDance", "from:Tencent"):
        assert rows[query]["classification"] == "HTTP_ERROR"
    assert d["challenge_solved"] is False and d["complete"] is False


def test_nitter_union_after_retry_is_hash_bound():
    u = load("nitter-union-1642/nitter-rss-union.json", "6597139cc31ac65bfa88e65a00afbccdd12133d63af72ec085e28e4e99dc07ed")
    assert u["union_status_count"] == 1695 and len(u["receipts"]) == 28
    assert u["receipts"][-1]["new_status_count"] == 20
    assert u["network_used"] is False and u["cookies_read"] is False
    assert u["complete"] is False
