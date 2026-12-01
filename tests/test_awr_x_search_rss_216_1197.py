from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.197" / "nitter-expand-meta"
U = ROOT / "assets" / "live-receipts-1.6.197" / "nitter-rss-union-216" / "nitter-rss-union.json"


def test_meta_window():
    d = json.loads((R / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["ok"] is True and d["complete"] is False
    assert d["queries"] == ["from:Meta"]
    assert d["unique_status_count"] == 20
    assert d["query_rows"][0]["http_status"] == 200
    assert d["query_rows"][0]["items_found"] == 20
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((R / "nitter-search-rss-result.json").read_bytes()).hexdigest() == "7de6181b31a90a8eee0924bc2881ad6d3038459e6933c7daf42f5b53afcaabe3"


def test_union_reaches_two_sixteen():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 216
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 216
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "76674ec69171db60e267da4090dbf3b120c13e3c414fe6b5174d10e309c69569"
    text = (ROOT / "references" / "x-search-rss-216-1.6.197.md").read_text(encoding="utf-8")
    assert "complete=false" in text and "216" in text