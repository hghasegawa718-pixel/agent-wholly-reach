from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.188" / "nitter-expand-gdm"
U = ROOT / "assets" / "live-receipts-1.6.188" / "nitter-rss-union-98" / "nitter-rss-union.json"


def test_google_deepmind_window():
    d = json.loads((R / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["ok"] is True and d["complete"] is False
    assert d["unique_status_count"] == 20
    assert [row["items_found"] for row in d["query_rows"]] == [20, 20, 0]
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((R / "nitter-search-rss-result.json").read_bytes()).hexdigest() == "89112010c0deb336101949e1b01e56bca62eae9a658e1205212c202d623fe341"
    for row in d["query_rows"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_union_reaches_ninety_eight():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 98
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 98
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "52b485e5378896b801811318741d3f1f1fa4531a76eb0185e97a6af2155967d8"
    text = (ROOT / "references" / "x-search-rss-98-1.6.188.md").read_text(encoding="utf-8")
    assert "complete=false" in text and "98" in text