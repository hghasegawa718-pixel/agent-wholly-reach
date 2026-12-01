from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "assets" / "live-receipts-1.6.187" / "bilibili-dynamic-mode1-boundary" / "dynamic-offset-window-result.json"
BASE = ROOT / "assets" / "live-receipts-1.6.184" / "bilibili-dynamic-offset-window" / "dynamic-offset-window-result.json"


def test_mode1_cursor_boundary():
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-offset-window-v1"
    assert d["mode"] == 1
    assert d["pages_read"] == 107 and d["stop_reason"] == "no_next_offset"
    assert d["unique_root_count"] == 1782 and d["hinted_root_count"] == 2125
    assert d["complete"] is False and d["cookies_read"] is False
    assert hashlib.sha256(R.read_bytes()).hexdigest() == "cbf7df21fe1e3a0c10ed0600327cff2e2eb7fd7bdb846f17fd9e8113591fd2fd"
    base = json.loads(BASE.read_text(encoding="utf-8"))
    assert {r["rpid"] for r in base["roots"]} == {r["rpid"] for r in d["roots"]}


def test_reference_keeps_boundary_scope():
    text = (ROOT / "references" / "bilibili-dynamic-mode1-boundary-1.6.187.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "cbf7df21fe1e3a0c10ed0600327cff2e2eb7fd7bdb846f17fd9e8113591fd2fd" in text