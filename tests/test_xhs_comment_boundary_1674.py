from pathlib import Path
import json,re

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.274/xhs-comment-boundary-1123"
RECEIPT = BASE / "xhs-comment-boundary-result.json"


def test_xhs_comment_boundary_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-xhs-comment-boundary-v1"
    assert data["status"] == "ok"
    assert data["anonymous_boundary_confirmed"] is True
    assert data["complete"] is False
    assert data["authentication"] == "none"
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["identity_rotated"] is False

    checks = data["checks"]
    assert checks["api_roots"] == 10
    assert checks["api_sub_comments"] == 29
    assert checks["api_window_exhausted"] is True
    assert checks["browser_roots"] == 10
    assert checks["browser_replies"] == 8
    assert checks["browser_login_wall_visible"] is True


def test_xhs_boundary_receipts_have_no_live_token():
    pattern = re.compile(r"xsec_token=[A-Za-z0-9_-]{20,}")
    for path in BASE.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        assert not pattern.search(text), path
