from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / "assets" / "live-receipts-1.6.288" / "bilibili-danmaku-direct" / "bilibili-danmaku-direct-result.json"
SCRIPT = _paths.find_script(ROOT / "scripts", "research_bilibili_danmaku_direct_segments.py")
REF = ROOT / "references" / "bilibili-anonymous-ceiling-1.6.288.md"
SHA = "6163eda5cf892dbfcdaae2420dc287e25c5adf4d02639715dae7cbee3597780f"


def test_direct_segment_receipt():
    assert hashlib.sha256(RESULT.read_bytes()).hexdigest() == SHA
    d = json.loads(RESULT.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-danmaku-direct-segments-v1"
    assert d["oid"] == "28221639909"
    assert d["hint_danmaku"] == 12324 and d["hint_is_not_coverage"] is True
    assert d["segments_fetched"] == 16
    assert d["unique_messages"] == 4168 and d["unique_texts"] == 3653
    assert d["stopped_by_api_code"] == -352
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["browser_profile_read"] is False
    assert d["authentication"] == "none"


def test_script_records_risk_control_without_retry():
    s = SCRIPT.read_text(encoding="utf-8")
    assert "stopped_by_api_code" in s
    assert "error_body.get(\"code\")" in s
    assert "automatic_retries\": 0" in s
    assert "Request(url, headers=bc.API_HEADERS)" in s


def test_reference_separates_hint_from_coverage():
    t = REF.read_text(encoding="utf-8")
    assert SHA in t
    assert "complete=false" in t
    assert "1782" in t and "2125" in t
