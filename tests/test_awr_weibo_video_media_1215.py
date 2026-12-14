from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_weibo_video_media as wm

def _local_receipt(p):
    cand = Path(p)
    if cand.is_file():
        return cand
    s = str(p).replace("\\", "/")
    idx = s.find("assets/live-receipts-")
    if idx != -1:
        rebased = Path(__file__).resolve().parents[1] / s[idx:]
        if rebased.is_file():
            return rebased
    return cand

BASE = ROOT / "assets" / "live-receipts-1.6.215" / "weibo-video-media-adapter-1215"
P = BASE / "weibo-video-media-result.json"
OBS = BASE / "weibo-visual-observation-1215.json"
ADAPTER = _paths.find_script(ROOT / "scripts", "research_weibo_video_media.py")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s = ADAPTER.read_text(encoding="utf-8")
    assert "research_xhs_browser" in s and "research_media_full_read" in s
    assert "cookies_read" in s and "browser_profile_read" in s
    assert "challenge_solved" in s and "identity_rotated" in s
    assert sha(ADAPTER) == "fb1ff0463c182d245b432c43fd6512c4ee8e9c7ce441a22c402a966cca429a2e"

def test_live_video_receipt():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert sha(P) == "1f67ad2c4070c5630e4f7884632146fc2d336ec9ea2a0034ee7817edff5d49b1"
    assert d["status_id"] == "5352434046339577" and d["complete"] is False
    assert d["authentication"] == "none" and d["cookies_read"] is False
    assert d["tokens_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["automatic_retries"] == 0 and d["media"]["selection"] == "playback_list"
    v = d["items"][0]
    assert v["status"] == "ok" and v["label"] == "mp4_1080p"
    assert v["bytes"] == 82036559
    assert v["sha256"] == "60d7d49de2c27830d9129dd8fd69375112c90685d1c6e6c2b4d18ea3e7b9ccd2"
    assert v["frames"] == 6 and len(v["visual_review_paths"]) == 7
    assert "Expires=" not in P.read_text(encoding="utf-8")
    assert "ssig=" not in P.read_text(encoding="utf-8")
    for path in v["visual_review_paths"]:
        assert _local_receipt(path).is_file()

def test_all_visual_paths_were_observed():
    d = json.loads(OBS.read_text(encoding="utf-8"))
    assert sha(OBS) == "f1a8a1d94cba157528788a5fb4250866d0fd1a2607e7a7a1863583923726f392"
    assert d["direct_model_view"] is True and d["frames_viewed"] == 7
    result = json.loads(P.read_text(encoding="utf-8"))
    expected = {Path(p).name for row in result["items"] for p in row.get("visual_review_paths") or []}
    assert {Path(x["path"]).name for x in d["observations"]} == expected

def test_choose_video_obeys_budget():
    mi = {"playback_list": [
        {"play_info": {"url": "http://cdn.invalid/a.mp4", "size": 100, "mime": "video/mp4", "width": 100}},
        {"play_info": {"url": "http://cdn.invalid/b.mp4", "size": 50, "mime": "video/mp4", "width": 200}}]}
    got, how = wm.choose_video(mi, 75)
    assert how == "playback_list" and got["width"] == 200
    got, how = wm.choose_video(mi, 10)
    assert got is None and how == "budget_limited"

def test_status_id_extraction():
    assert wm.extract_id("https://m.weibo.cn/detail/5352434046339577") == "5352434046339577"
    assert wm.extract_id("https://weibo.com/tv/show/1034:5352434046339577") == "5352434046339577"
