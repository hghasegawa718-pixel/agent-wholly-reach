from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "scripts" / "research_bilibili_dynamic_window_recheck.py"
R = ROOT / "assets/live-receipts-1.6.291/bilibili-dynamic-window-recheck/dynamic-window-recheck-result.json"
SHA = "88e0ee4f8b646676c9b42c274c6dd0d3884b45c173465aa99b140f51aa8aa9a2"


def test_window_recheck_receipt():
    assert hashlib.sha256(R.read_bytes()).hexdigest() == SHA
    d = json.loads(R.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-dynamic-window-recheck-v1"
    assert d["plain"]["pages_read"] == 71 and d["plain"]["unique_ids"] == 1783
    assert d["plain"]["hinted_all_count"] == 2125
    assert d["visitor"]["pages_read"] == 1 and d["visitor"]["unique_ids"] == 4
    assert d["visitor_is_narrower"] is True
    assert d["visitor_cookie_names"] == ["b_nut", "buvid3"]
    assert d["complete"] is False and d["automatic_retries"] == 0
    assert d["cookies_read"] is False and d["browser_profile_read"] is False


def test_script_contract():
    s = S.read_text(encoding="utf-8")
    assert "non_json_response" in s and "plain = urllib.request.build_opener()" in s
    assert "HTTPCookieProcessor(jar)" in s and "visitor_is_narrower" in s
    assert "cookies_read\": False" in s and "complete\": False" in s
