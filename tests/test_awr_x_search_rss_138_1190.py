from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.190" / "nitter-expand-github"
U = ROOT / "assets" / "live-receipts-1.6.190" / "nitter-rss-union-118" / "nitter-rss-union.json"


def test_github_nasa_window():
    d = json.loads((R / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["ok"] is True and d["complete"] is False
    assert d["unique_status_count"] == 40
    assert [row["items_found"] for row in d["query_rows"]] == [20, 20]
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((R / "nitter-search-rss-result.json").read_bytes()).hexdigest() == "d2ba3a1c3d0b7cd2a04be6c68bc721c6198c69cd86dcc4880077548f79e66aea"
    for row in d["query_rows"]:
        raw = (R / row["raw_file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["raw_sha256"]


def test_union_reaches_one_thirty_eight():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 138
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 138
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "cbcfbde69156abf94b03b3e50beb4e16e9f5e455bfd9c46a5a9769511ffcabae"
    text = (ROOT / "references" / "x-search-rss-138-1.6.190.md").read_text(encoding="utf-8")
    assert "complete=false" in text and "138" in text