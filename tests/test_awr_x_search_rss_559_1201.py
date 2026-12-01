from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "live-receipts-1.6.201" / "nitter-expand-mizuki-1201a" / "nitter-search-rss-result.json"
B = ROOT / "assets" / "live-receipts-1.6.201" / "nitter-expand-mizuki-1201b" / "nitter-search-rss-result.json"
U = ROOT / "assets" / "live-receipts-1.6.201" / "nitter-rss-union-1201" / "nitter-rss-union.json"


def test_mizuki_windows():
    a = json.loads(A.read_text(encoding="utf-8"))
    b = json.loads(B.read_text(encoding="utf-8"))
    assert a["instance"] == b["instance"] == "nitter.mizuki.st"
    assert a["unique_status_count"] == 146 and b["unique_status_count"] == 27
    assert a["complete"] is False and b["complete"] is False
    assert hashlib.sha256(A.read_bytes()).hexdigest() == "6bf47c66271abd80263ef81d715f039611fc1374a5d56491fc88dedc27050b36"
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "d10226d8bc399891a14b74c5e8ff2f04c9377310c1026d305a1c39456cec20a3"


def test_union_reaches_five_fifty_nine():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 559
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20, 170, 146, 27]
    assert u["complete"] is False
    assert len({row["id"] for row in u["statuses"]}) == 559
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "6a318a3342190ff2ae5b4d1f07e3e692b7f69f848af1e024ba205ecac04a8195"
    text = (ROOT / "references" / "x-search-rss-559-1.6.201.md").read_text(encoding="utf-8")
    assert "559" in text and "complete=false" in text