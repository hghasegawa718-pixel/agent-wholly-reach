from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
S = _paths.find_script(ROOT / "scripts", "research_bilibili_danmaku_wbi_app.py")
R = ROOT / "assets/live-receipts-1.6.292/bilibili-danmaku-wbi-app/bilibili-danmaku-wbi-app-result.json"


def test_wbi_app_receipt():
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-danmaku-wbi-app-v1"
    assert d["oid"] == "28221639909" and d["bvid"] == "BV12VNceDE4R"
    assert d["duration_seconds"] == 8138
    assert d["expected_segments_from_duration"] == 23
    assert d["segments_with_messages"] == 23 and d["last_successful_segment"] == 23
    assert d["unique_messages"] == 5337 and d["unique_texts"] == 4591
    assert d["hinted_danmaku_count"] == 12324 and d["hint_is_not_coverage"] is True
    assert d["complete"] is False and d["automatic_retries"] == 0
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    fallbacks = [row for row in d["segments"]
                 if any(i.get("api_code") == -352 for i in row["attempts"])]
    assert fallbacks
    assert any(i["endpoint"] == "app" and i.get("messages") for row in d["segments"]
               for i in row["attempts"])
    last = d["segments"][-1]
    assert last["segment_index"] == 24 and last["accepted_endpoint"] is None
    assert [i["endpoint"] for i in last["attempts"]] == ["wbi", "app", "plain"]


def test_script_contract():
    s = S.read_text(encoding="utf-8")
    assert "ENDPOINTS" in s and "wbi_sign" in s and "-352" in s
    assert "automatic_retries\": 0" in s and "complete\": False" in s
    assert "Api_HEADERS" not in s and "API_HEADERS" in s
