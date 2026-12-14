"""Offline integrity checks for the XHS anonymous DOM-full adapter and its live receipts."""
from pathlib import Path
import hashlib, json, ast

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_xhs_dom_full.py")
BASE = ROOT / "assets" / "live-receipts-1.6.317"
MANIFEST = BASE / "receipt-manifest.json"


def test_dom_full_script_parses_and_declares_schema():
    raw = SCRIPT.read_text(encoding="utf-8")
    ast.parse(raw)
    assert "research-xhs-dom-full-v1" in raw
    assert "persist" in raw and "False" in raw
    assert "comment-pic" in raw and "reply_to" in raw
    assert "xsec_token=[A-Za-z0-9_-]{20,}" in raw


def test_receipt_manifest_hashes_and_no_live_token():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest, "empty manifest"
    for rel, digest in manifest.items():
        raw = (BASE / rel).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest, rel
        assert b"xsec_token=<redacted>" in raw or b"xsec_token" not in raw, rel
        assert b"xsec_token=AB" not in raw, rel


def test_dom_deep_receipt_bounded_and_carries_media():
    data = json.loads((BASE / "xhs-dom-deep/xhs-dom-full-result.json").read_text(encoding="utf-8"))
    assert data["schema"] == "research-xhs-dom-full-v1"
    assert data["status"] == "ok"
    assert data["authentication"] == "none" and data["cookies_read"] is False
    assert data["profile_reused"] is False and data["login_cookie_used"] is False
    assert data["complete"] is False
    assert data["root_count"] == 10 and data["reply_count"] == 10
    assert data["image_count"] >= 2
    assert data["totalHint"] == "488"
    assert any(r.get("is_reply") and r.get("reply_to") for r in data["rows"])
    assert any(r.get("images") for r in data["rows"])


def test_api_receipt_confirms_root_window_exhaustion():
    data = json.loads((BASE / "xhs-api/xhs-rednote-comments-result.json").read_text(encoding="utf-8"))
    assert data["status"] == "ok" and data["complete"] is False
    assert data["counts"]["roots"] == 10
    assert data["counts"]["sub_comments"] == 49
    roots = [row for row in data["page_log"] if row.get("kind") == "roots"]
    assert roots and roots[-1]["raw"] == 0 and roots[-1]["has_more"] is False


def test_baseline_receipt_shows_login_wall_and_smaller_window():
    data = json.loads((BASE / "xhs-dom-baseline/xhs-browser-result.json").read_text(encoding="utf-8"))
    assert data["status"] == "ok"
    assert data["root_count"] == 10
    assert data["login_wall_visible"] is True
    assert data["total_hint"] == "1317"
