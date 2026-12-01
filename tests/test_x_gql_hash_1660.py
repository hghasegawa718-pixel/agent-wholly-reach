from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.260" / "x-gql-hash-1660"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def test_x_gql_hash_1660_result():
    raw = (B / "x-gql-hash-result.json").read_bytes()
    assert sha(raw) == "aff46974046da3ac7f40fc7bf8ad870d20b1675bc17b50db677bb8c9ffc7c3bb"
    d = json.loads(raw)
    assert d["status"] == "ok" and d["complete"] is False
    assert d["user_cookie_read"] is False and d["login_state_read"] is False
    assert d["browser_profile_read"] is False and d["challenge_solved"] is False
    assert d["identity_rotated"] is False and d["paid_calls"] == 0
    assert d["guest_control"]["activated"] is True and d["guest_control"]["control_ok"] is True
    assert d["operation_hashes"]["SearchByRawQuery"] == ["EkTR3ftd0adGvSZ_2VhNqg"]
    assert d["operation_hashes"]["UserTweets"] == ["10PqHbl2P-QREF1pM0pC2g"]
    assert d["operation_hashes"]["TweetResultByRestId"] == ["hcKzZWb3T5ai1L3EO4x0lw"]
    assert d["operation_hashes"]["UserByScreenName"] == ["yAP0MwKnZSmyAhr_sYbtYg"]
    assert len(d["search_probes"]) == 2
    assert all(p["product"] in ("Top", "Latest") and "404" in p["error"] for p in d["search_probes"])

def test_x_gql_hash_1660_raw_bundles():
    assert sha((B / "entry.js").read_bytes()) == "34d7691ed5bdf83a1983e302678d8ad820622a36a980bfaf1a37f0451fbf1b9e"
    assert sha((B / "search-query-bundle.js").read_bytes()) == "e867ecca717938882621117bd211fa25bf35eb8472d97533bf55c80fcf042c2b"
