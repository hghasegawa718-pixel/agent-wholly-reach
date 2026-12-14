from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_nitter_rss_union.py")
R = ROOT / "assets" / "live-receipts-1.6.186" / "nitter-rss-union"
U = ROOT / "assets" / "live-receipts-1.6.180" / "nitter-search-rss" / "nitter-search-rss-result.json"
V = ROOT / "assets" / "live-receipts-1.6.185" / "nitter-expand-1185" / "nitter-search-rss-result.json"


def test_deterministic_union_receipts():
    assert SCRIPT.is_file()
    source = SCRIPT.read_text(encoding="utf-8")
    assert "network_used\": False" in source
    assert "cookies_read\": False" in source
    d = json.loads((R / "nitter-rss-union.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-nitter-rss-union-v1"
    assert d["union_status_count"] == 78
    assert [row["new_status_count"] for row in d["receipts"]] == [58, 20]
    assert d["complete"] is False
    assert d["network_used"] is False and d["cookies_read"] is False
    assert d["browser_profile_read"] is False and d["identity_rotated"] is False
    assert len(d["statuses"]) == 78
    assert len({row["id"] for row in d["statuses"]}) == 78
    expected = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (U, V)]
    assert [row["sha256"] for row in d["receipts"]] == expected


def test_reference_describes_offline_scope():
    text = (ROOT / "references" / "nitter-rss-union-1.6.186.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "78" in text
    assert "不联网" in text