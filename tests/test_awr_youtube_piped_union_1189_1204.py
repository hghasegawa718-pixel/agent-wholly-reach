from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "assets" / "live-receipts-1.6.204" / "youtube-piped-privatecoffee-1204" / "youtube-piped-tree-result.json"
U = ROOT / "assets" / "live-receipts-1.6.204" / "youtube-union-1204" / "youtube-invidious-union-result.json"


def test_private_coffee_tree():
    d = json.loads(T.read_text(encoding="utf-8"))
    assert d["instance"] == "api.piped.private.coffee"
    assert d["root_pages_fetched"] == 31 and d["reply_pages_fetched"] == 47
    assert d["unique_ids"] == 1184 and d["parent_child_edges"] == 1153
    assert d["complete"] is False and d["cookies_read"] is False
    assert hashlib.sha256(T.read_bytes()).hexdigest() == "2e282bcfe63941e214b38e4ad26180df31763dd75208dadbe888260acdeb7c57"


def test_union_reaches_one_one_eight_nine():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["baseline_nodes"] == 1015
    assert u["unique_nodes"] == 1189 and u["added_nodes"] == 174
    assert u["complete"] is False
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "bc12530b5fcdbc2b50175762f96e1c6b427e755a3ac73ebdf3345b7a82770aa3"
    text = (ROOT / "references" / "youtube-piped-union-1189-1.6.204.md").read_text(encoding="utf-8")
    assert "1189" in text and "complete=false" in text
