from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets" / "live-receipts-1.6.203" / "nitter-instance-probe-1203b" / "nitter-instance-probe-result.json"


def test_instance_boundary_receipt():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert len(d["hosts"]) == 22
    assert d["usable_hosts"] == []
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["browser_profile_read"] is False and d["challenge_solved"] is False
    assert all(row["raw_body_saved"] is False for row in d["hosts"])
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "8af259eee67fa0bd8bb678c1a6c55f25ccb346e96e411b730563e9659585a9e7"
    text = (ROOT / "references" / "nitter-instance-boundary-1.6.203.md").read_text(encoding="utf-8")
    assert "raw_body_saved=false" in text and "complete=false" in text
