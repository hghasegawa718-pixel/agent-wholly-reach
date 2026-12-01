from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets" / "live-receipts-1.6.197" / "boundary-refresh-1197" / "boundary-refresh-1197-result.json"


def test_boundaries_are_interface_states():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["all_expected"] is True and d["complete"] is False
    rows = {row["key"]: row for row in d["receipts"]}
    assert rows["x_meta"]["http_status"] == 200
    assert rows["x_meta"]["classification"] == "RSS_OK"
    for key in ("x_google", "x_apple", "x_qwen"):
        assert rows[key]["http_status"] == 429
        assert rows[key]["classification"] == "RATE_LIMITED"
    assert rows["bilibili_reverse_cursor"]["api_error"]["upstream_code"] == -400
    assert rows["tiktok_ytdlp_comments"]["comment_count"] == 0
    assert d["cookies_read"] is False and d["challenge_solved"] is False
    assert d["identity_rotated"] is False and d["automatic_retries"] == 0
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "fa44a31525ac48611ed16629ec9ffaf9036751a6943ec02b3d476ba304cf3b9c"