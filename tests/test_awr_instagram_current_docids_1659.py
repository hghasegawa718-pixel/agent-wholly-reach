from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.259" / "instagram-current-docids-1659"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def test_instagram_current_docids_1659_result_is_hash_bound():
    raw = (B / "instagram-current-docids-result.json").read_bytes()
    assert sha(raw) == "f27b63f84818359513eb43bc9dd083d1655fc2187f2d74baa9630880082254a2"
    d = json.loads(raw)
    assert d["status"] == "ok" and d["complete"] is False
    assert d["authentication"] == "none" and d["cookies_read"] is False
    assert d["login_state_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["paid_calls"] == 0
    assert len(d["discovery"]["operations"]) >= 26
    by = {row["name"]: row for row in d["executions"] if row.get("executed")}
    root = by["PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery"]
    lox = by["PolarisLOXMobileCommentsSheetQuery"]
    assert root["doc_id"] == "29066632289630283" and root["ok"] is True and root["edges"] == 16
    assert lox["doc_id"] == "39412505921728124" and lox["ok"] is True and lox["edges"] == 16
    assert {name for name, row in by.items() if row.get("unauthorized_logged_out")} == {
        "PolarisFeedCommentsDialogQuery",
        "PolarisMobileAllCommentsPageQuery",
        "PolarisPostCommentsContainerQuery",
    }
    child = d["child_rest"]
    assert child["attempted"] is True and len(child["probes"]) == 3
    assert all(p["status"] == 302 and p["login_redirect"] for p in child["probes"])

def test_instagram_current_docids_1659_bundles_and_adapter():
    assert sha((B / "comment-bundle.js").read_bytes()) == "e5d27173909460965508b4a2bc25481459a6dcc24ef9b81346d52e7ccb2378c3"
    assert sha((B / "api-comments-bundle.js").read_bytes()) == "bcac43c6f1f0ec4b0a56f3d33da41da827e2ee7c2f5006f7ecdd91b742e2ca8f"
    text = (ROOT / "assets/instagram-loggedout-1.6.154/instagram_scraper.py").read_text(encoding="utf-8")
    assert 'DOC_COMMENTS = "29066632289630283"' in text
