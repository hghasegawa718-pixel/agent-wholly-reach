from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_anonymous_boundary_refresh_1213 as probe
BASE = ROOT / "assets" / "live-receipts-1.6.213" / "anonymous-boundary-refresh-1213"
P = BASE / "anonymous-boundary-refresh-1213-result.json"
ADAPTER = _paths.find_script(ROOT / "scripts", "research_anonymous_boundary_refresh_1213.py")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s = ADAPTER.read_text(encoding="utf-8")
    assert "api.bugpk.com/extend/ajaxApi.php?act=batch_home" in s
    assert "rate.taobao.com/feedRateList.htm" in s
    assert "club.jd.com/comment/productPageComments.action" in s
    assert "complete\": False" in s
    assert sha(ADAPTER) == "4999f68772dc1299886b6a803ac6cc2531ae51b954a1edbea19c7b0fb9a39cca"

def test_live_result_is_an_interface_boundary():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["all_expected"] is True and d["complete"] is False
    rows = {r["key"]: r for r in d["receipts"]}
    assert rows["bugpk_api_directory"]["classification"] == "NO_COMMENT_ENDPOINT"
    assert rows["bugpk_api_directory"]["has_wxsph_parser"] is True
    assert rows["bugpk_wxsph_doc"]["classification"] == "VIDEO_PARSER_ONLY"
    assert rows["bugpk_wxsph_doc"]["comment_list_endpoint_documented"] is False
    for key in ("taobao_feed_legacy", "taobao_detail_legacy"):
        assert rows[key]["classification"] == "ANTI_AUTOMATION_SHELL"
    assert rows["jd_comment_classic"]["http_status"] == 444
    assert rows["jd_comment_mobile"]["classification"] == "HTTP_200_MARKER"
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["browser_profile_read"] is False and d["challenge_solved"] is False
    assert d["identity_rotated"] is False and d["automatic_retries"] == 0
    assert sha(P) == "838ce4d369d7de3840a4f527e599b4cba40cbde61fd29f8eb09ea48a0b6f58d6"
    for row in d["receipts"]:
        assert sha(BASE / row["raw_file"]) == row["raw_sha256"]

def test_classifiers_are_deterministic_on_saved_raw():
    rows = {r["key"]: r for r in json.loads(P.read_text(encoding="utf-8"))["receipts"]}
    d = probe.classify_directory((BASE / "bugpk_api_directory.bin").read_bytes())
    assert d == probe.classify_directory((BASE / "bugpk_api_directory.bin").read_bytes())
    assert d["classification"] == rows["bugpk_api_directory"]["classification"]
    assert d["endpoint_count"] == rows["bugpk_api_directory"]["endpoint_count"]
    doc = probe.classify_wxsph_doc((BASE / "bugpk_wxsph_doc.bin").read_bytes())
    assert doc["documented_api_paths"] == ["https://api.bugpk.com/api/wxsph"]
    t = probe.classify_taobao((BASE / "taobao_feed_legacy.bin").read_bytes())
    assert t["matched_expected"] is True
