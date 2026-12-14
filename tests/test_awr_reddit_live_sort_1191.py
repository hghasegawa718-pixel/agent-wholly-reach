from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_reddit_gql.py")
R = ROOT / "assets" / "live-receipts-1.6.191" / "reddit-live-window" / "reddit-gql-result.json"


def test_live_sort_is_supported_and_bounded():
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"OLD", "LIVE")' in source
    assert "OLD/LIVE" in source
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-reddit-gql-v1"
    assert d["sort"] == "LIVE"
    assert d["comment_count_hint"] == 9164
    assert d["unique_comments"] == 2278
    assert d["cursors_pending"] == 6
    assert d["complete"] is False
    assert d["cookies_read"] is False
    assert hashlib.sha256(R.read_bytes()).hexdigest() == "4bdd0f532c466bca497ec878e84d804cab3ddb165b0aac1f94d7570fa22d0ec8"


def test_reference_keeps_no_new_coverage():
    text = (ROOT / "references" / "reddit-live-sort-1.6.191.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "2278" in text
    assert "新增 0" in text