from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "live-receipts-1.6.203" / "nitter-expand-batch-a" / "nitter-search-rss-result.json"
B = ROOT / "assets" / "live-receipts-1.6.203" / "nitter-expand-batch-b" / "nitter-search-rss-result.json"
U = ROOT / "assets" / "live-receipts-1.6.203" / "union-1203" / "nitter-rss-union.json"


def test_mie_foundation_batches():
    a = json.loads(A.read_text(encoding="utf-8"))
    b = json.loads(B.read_text(encoding="utf-8"))
    assert a["instance"] == b["instance"] == "nitter.mie.foundation"
    assert a["unique_status_count"] == 175 and b["unique_status_count"] == 173
    assert a["complete"] is False and b["complete"] is False
    assert hashlib.sha256(A.read_bytes()).hexdigest() == "5c1eb32362094571c556c405f9558c5f5d8470c4d87b9cf9d607683afa551fb3"
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "00e1d90977259d41f35f0680373d86d4f203312413072dc50526e4f0bdf66814"


def test_union_reaches_one_zero_six_two():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 1062
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20, 170, 146, 27, 106, 49, 175, 173]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 1062
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "793a10c78fa03196ebd1ca4c095cd4acf8522dfc0a3ca2f3e2867aee1b3e5350"
    text = (ROOT / "references" / "x-search-rss-1062-1.6.203.md").read_text(encoding="utf-8")
    assert "1062" in text and "complete=false" in text
