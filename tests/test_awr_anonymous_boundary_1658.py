from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.258" / "anonymous-boundary-1658"


def load(name, digest):
    raw = (B / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_anonymous_boundary_1658_result_is_hash_bound():
    d = load("anonymous-boundary-result.json", "420f410cf15f8ce60727b84793b3535705521365d20182ac263600f43d6a328b")
    assert d["status"] == "ok" and d["complete"] is False
    assert d["authentication"] == "none" and d["cookies_read"] is False
    assert d["login_state_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["paid_calls"] == 0
    by = {p["name"]: p for p in d["probes"]}
    assert set(by) == {
        "instagram_embed", "instagram_rest_comments", "facebook_plugin_comments",
        "dianping_shop_page", "dianping_all_review", "reddit_api_json", "reddit_old_json",
    }
    assert by["instagram_embed"]["http_status"] == 200
    assert by["instagram_embed"]["markers"]["comments"] == 0
    assert by["instagram_rest_comments"]["http_status"] == 200
    assert by["instagram_rest_comments"]["markers"]["status_code"] == 1
    assert by["facebook_plugin_comments"]["http_status"] == 400
    assert by["facebook_plugin_comments"]["markers"]["comment_content"] == 0
    assert by["dianping_shop_page"]["http_status"] == 200
    assert "verify.meituan.com" in by["dianping_shop_page"]["final_url"]
    assert by["dianping_shop_page"]["markers"]["shopuuidencrypt"] == 0
    assert by["dianping_all_review"]["http_status"] == 404
    assert by["dianping_all_review"]["markers"]["reviewList"] == 0
    assert by["reddit_api_json"]["http_status"] == 403
    assert by["reddit_api_json"]["markers"]["\"kind\""] == 0
    assert by["reddit_old_json"]["http_status"] == 403
    assert by["reddit_old_json"]["markers"]["\"kind\""] == 0
    for name, p in by.items():
        raw = (B / f"{name}.body").read_bytes()
        assert len(raw) == p["bytes"]
        assert hashlib.sha256(raw).hexdigest() == p["body_sha256"]
