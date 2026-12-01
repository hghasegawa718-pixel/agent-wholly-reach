from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "live-receipts-1.6.205" / "nitter-expand-batch-a" / "nitter-search-rss-result.json"
B = ROOT / "assets" / "live-receipts-1.6.205" / "nitter-expand-batch-b" / "nitter-search-rss-result.json"
C = ROOT / "assets" / "live-receipts-1.6.205" / "nitter-expand-batch-c" / "nitter-search-rss-result.json"
U = ROOT / "assets" / "live-receipts-1.6.205" / "union-1205" / "nitter-rss-union.json"


def test_mie_foundation_batches():
    a = json.loads(A.read_text(encoding="utf-8"))
    b = json.loads(B.read_text(encoding="utf-8"))
    c = json.loads(C.read_text(encoding="utf-8"))
    assert a["instance"] == b["instance"] == c["instance"] == "nitter.mie.foundation"
    assert (a["unique_status_count"], b["unique_status_count"], c["unique_status_count"]) == (174, 169, 20)
    assert a["complete"] is False and b["complete"] is False and c["complete"] is False
    assert hashlib.sha256(A.read_bytes()).hexdigest() == "50a23e81d03e8169c9f91f862a6de3c3d3b206c498809eea082c8dd4f340189b"
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "c72587dcf257199fd45590e9b63be7593cf02fac7514251176eda1bd70730f6a"
    assert hashlib.sha256(C.read_bytes()).hexdigest() == "02231fe1728babf782d8476a79226041c617d9b9f23b6b40cb18037691788de4"


def test_union_reaches_one_four_two_four():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 1424
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20, 170, 146, 27, 106, 49, 175, 173, 174, 169, 19]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 1424
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "27431054df96b5fdc1e43453bdb83cd400d460f62a21ef4575787ddf23b77607"
    text = (ROOT / "references" / "x-search-rss-1424-1.6.205.md").read_text(encoding="utf-8")
    assert "1424" in text and "complete=false" in text
