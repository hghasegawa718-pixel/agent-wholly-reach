from pathlib import Path
import json,re

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.279/weibo-visitor-boundary-1123"
RECEIPT = BASE / "weibo-visitor-boundary-result.json"


def test_weibo_visitor_boundary_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-weibo-visitor-boundary-v1"
    assert data["status"] == "ok"
    assert data["anonymous_visitor_boundary_confirmed"] is True
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read_from_user"] is False
    assert data["cookie_values_persisted"] is False
    assert data["browser_profile_read"] is False
    assert data["identity_rotated"] is False
    assert data["automatic_retries"] == 0
    assert "SUB" in data["visitor"]["cookie_names"]
    assert data["first_page"]["rows"] == 20
    assert data["first_page"]["max_id_present"] is True
    assert len(data["continuations"]) == 3
    assert all(row["rows"] == 0 for row in data["continuations"])


def test_weibo_visitor_receipts_have_no_cookie_values():
    patterns = [re.compile(r"SUB=[^;\s]+"), re.compile(r"SUBP=[^;\s]+"),
                re.compile(r"SVB=[^;\s]+")]
    for path in BASE.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in patterns:
            assert not pattern.search(text), path
