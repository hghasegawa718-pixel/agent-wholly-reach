from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.260" / "reddit-shreddit-boundary-1660"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def test_reddit_shreddit_boundary_1660_result():
    raw = (B / "reddit-shreddit-boundary-result.json").read_bytes()
    assert sha(raw) == "dbb565d827aabf7c2af1d4274554aafbe17e350c3550a22c613af1cb23719383"
    d = json.loads(raw)
    assert d["status"] == "ok" and d["complete"] is False
    assert d["authentication"] == "none" and d["cookies_read"] is False
    assert d["login_state_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["paid_calls"] == 0
    assert len(d["direct"]) == 4 and len(d["jina"]) == 2
    assert all(row["status"] == 403 and row["shreddit_comment_tags"] == 0 for row in d["direct"])
    assert all(row["status"] == 200 and "Target URL returned error 403" in row["markers"] for row in d["jina"])

def test_reddit_shreddit_boundary_1660_raw_bodies():
    assert sha((B / "direct-0.body").read_bytes()) == "dc131f91303300301ab1b23a7e3b0a084b9e325b318b2722d00fc637247b8b7a"
    assert sha((B / "jina-0.body").read_bytes()) == "5db1755f0c46544273d20820590ad6be30297c03b96382bd8b3f8baff49c6eb3"
