from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "live-receipts-1.6.181" / "nitter-search-rss-shape-boundary"
B = ROOT / "assets" / "live-receipts-1.6.181" / "nitter-search-rss-rate-limit"


def load(path):
    return json.loads((path / "nitter-search-rss-result.json").read_text(encoding="utf-8"))


def test_shape_boundary_receipts():
    d = load(A)
    assert d["ok"] is True and d["complete"] is False
    assert [r["http_status"] for r in d["query_rows"][:2]] == [404, 404]
    assert [r["http_status"] for r in d["query_rows"]] == [404, 404, 200, 404, 200]
    assert [r["items_found"] for r in d["query_rows"]] == [0, 0, 20, 0, 20]
    assert d["unique_status_count"] == 40
    for r in d["query_rows"]:
        raw = (A / r["raw_file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == r["raw_sha256"]


def test_rate_limit_receipts():
    d = load(B)
    assert d["ok"] is False and d["complete"] is False
    assert all(r["classification"] == "RATE_LIMITED" for r in d["query_rows"])
    assert d["unique_status_count"] == 0
    assert d["cookies_read"] is False and d["identity_rotated"] is False


def test_reference_does_not_claim_more_coverage():
    text = (ROOT / "references" / "nitter-search-rss-boundary-1.6.181.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "b3aa9b3a7ce4e81354e547295d41ca333c15994c53c2fb413d76b44fc3eb8f81" in text
    assert "70a281d7d8ad80032fd3b6b31949b80064bd939eadb3ede38148a5db1b4cd189" in text
