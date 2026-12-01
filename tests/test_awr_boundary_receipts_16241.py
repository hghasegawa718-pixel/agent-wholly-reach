from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.241"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_nitter_handle_batches_are_hash_bound():
    a = load("nitter-handles-a-1641/nitter-search-rss-result.json", "f6e1e6a7426d691b8279b77d598b03ed397aa33f78bfa7604c6c6a3ea45c0125")
    b = load("nitter-handles-b-1641/nitter-search-rss-result.json", "2171e7c9e76d07c8fbbd5fa735d8b450e33b46d1d711f7b17f1132bdda596174")
    assert a["ok"] is True and a["instance"] == "nitter.mizuki.st"
    assert a["unique_status_count"] == 97 and b["unique_status_count"] == 21
    assert a["proxy"] == "http://127.0.0.1:7890"
    rows = {row["query"]: row for row in a["query_rows"]}
    assert rows["from:Microsoft"]["items_found"] == 20
    assert rows["from:Apple"]["classification"] == "HTTP_ERROR"
    b_rows = {row["query"]: row for row in b["query_rows"]}
    assert b_rows["from:Qualcomm"]["items_found"] == 21
    assert b_rows["from:SAP"]["classification"] == "RATE_LIMITED"
    assert a["challenge_solved"] is False
    assert all(x["complete"] is False for x in (a, b))


def test_nitter_union_is_hash_bound_and_incremental():
    u = load("nitter-union-1641/nitter-rss-union.json", "dd874ec0c2669718d5cc78a9bcfa5ab2c27b7b78e80e301baa096a86e0026f24")
    assert u["union_status_count"] == 1675 and len(u["receipts"]) == 25
    assert [row["new_status_count"] for row in u["receipts"][-2:]] == [59, 21]
    assert u["complete"] is False and u["network_used"] is False
    assert u["cookies_read"] is False and u["identity_rotated"] is False


def test_reddit_rss_boundary_is_hash_bound():
    d = load("reddit-rss-boundary-1641/result.json", "f1278f82b178e0997629c38d35925fa1f978d02b2847b8902cfa003f28ad859c")
    assert len(d["rows"]) == 3
    assert "404" in d["rows"][0]["error"]
    assert d["rows"][1]["http_status"] == 200
    assert "reason=lor2" in d["rows"][1]["final_url"]
    assert d["rows"][1]["bytes"] == 341897
    assert "429" in d["rows"][2]["error"]
    assert d["complete"] is False
    raw = (B / "reddit-rss-boundary-1641/rss-2.bin").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "237f6e56b9c9a17688881b9c7aa7c36d28405079a587ae30d14dcddd6d0b9f61"
