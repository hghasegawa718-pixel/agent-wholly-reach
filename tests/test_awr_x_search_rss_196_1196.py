from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.196" / "nitter-expand-orgs"
U = ROOT / "assets" / "live-receipts-1.6.196" / "nitter-rss-union-196" / "nitter-rss-union.json"


def test_org_handles_window():
    d = json.loads((R / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["ok"] is True and d["complete"] is False
    assert d["unique_status_count"] == 60
    assert [row["items_found"] for row in d["query_rows"]] == [20, 20, 20]
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((R / "nitter-search-rss-result.json").read_bytes()).hexdigest() == "51f5ce4744530bd0255177921cc1f784b76e7c43fbea5fd1afebdf736ee6e6ea"


def test_union_reaches_one_ninety_six():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 196
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 196
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "d783455d2e70e8617e2356a8993ecfdd6a75bec646c6991d95c8bb6841e83f31"
    text = (ROOT / "references" / "x-search-rss-196-1.6.196.md").read_text(encoding="utf-8")
    assert "complete=false" in text and "196" in text