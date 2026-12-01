from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.200" / "nitter-expand-mie-1200"
U = ROOT / "assets" / "live-receipts-1.6.200" / "nitter-rss-union-1200" / "nitter-rss-union.json"
B = ROOT / "assets" / "live-receipts-1.6.200" / "nitter-instance-probe-1200" / "nitter-instance-probe-result.json"


def test_new_instance_window():
    d = json.loads((R / "nitter-search-rss-result.json").read_text(encoding="utf-8"))
    assert d["ok"] is True and d["complete"] is False
    assert d["instance"] == "nitter.mie.foundation"
    assert d["queries"] == ["from:YouTube", "from:Tesla", "from:Spotify", "from:Netflix",
                            "from:AMD", "from:Intel", "from:Disney", "from:PlayStation"]
    assert d["unique_status_count"] == 170
    assert all(row["http_status"] == 200 and row["items_found"] >= 20 for row in d["query_rows"])
    assert d["cookies_read"] is False and d["identity_rotated"] is False
    assert hashlib.sha256((R / "nitter-search-rss-result.json").read_bytes()).hexdigest() == "7f50a03c00d6d1fab3cbac4c991afbebe50c9c5bfe3ec437e62dd8e23e4c7494"


def test_union_reaches_three_eighty_six():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 386
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20, 170]
    assert u["complete"] is False
    assert len({row["id"] for row in u["statuses"]}) == 386
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "e1004e09dec2800b20b7675147831b52e61eb6ebfc6d1dc5817d60bbe5fdf375"
    text = (ROOT / "references" / "x-search-rss-386-1.6.200.md").read_text(encoding="utf-8")
    assert "386" in text and "complete=false" in text


def test_instance_probe_records_boundaries():
    b = json.loads(B.read_text(encoding="utf-8"))
    assert len(b["hosts"]) == 7
    assert set(b["usable_hosts"]) == {"nitter.mie.foundation", "nitter.mizuki.st"}
    assert all(row["raw_body_saved"] is False for row in b["hosts"])
    assert b["complete"] is False and b["identity_rotated"] is False
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "21089d68b5a1f9fdfd3805e6833031174e26b6921384373de64ff52fba4357c6"