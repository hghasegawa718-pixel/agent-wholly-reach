from pathlib import Path
import hashlib, json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_x_video_media as xv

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

BASE=ROOT/"assets/live-receipts-1.6.218"
ADAPTER=_paths.find_script(ROOT, "scripts/research_x_video_media.py")
P=BASE/"x-video-media-adapter-1218/x-video-media-result.json"
OBS=BASE/"x-video-media-adapter-1218/x-video-visual-observation-1218.json"
WECHAT=BASE/"wechat-comment-browser-raw.json"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s=ADAPTER.read_text(encoding="utf-8")
    assert "research_media_full_read" in s and "api.fxtwitter.com" in s
    assert "cookies_read" in s and "identity_rotated" in s
    assert sha(ADAPTER)=="2c1ad1b4e030c413d369919b2c232ff3b4f00310696e713a186acc553be7c7b0"

def test_live_x_video_receipt():
    d=json.loads(P.read_text(encoding="utf-8"))
    assert sha(P)=="1fb13f79dd2356c1a792fa2f9b12a6bb05acb27eae383feaa5e62795d195cd9d"
    assert d["status_id"]=="2111180963661435219" and d["complete"] is False
    assert d["authentication"]=="none" and d["cookies_read"] is False
    assert d["tokens_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["selected_media"]["width"]==1080 and d["selected_media"]["height"]==1920
    assert d["media_read"]["frames"]==6 and len(d["media_read"]["visual_review_paths"])==7
    assert d["media_read"]["audio_sha256"] and d["media_read"]["transcript_sha256"]
    assert "video.twimg.com/" not in P.read_text(encoding="utf-8")
    for p in d["media_read"]["visual_review_paths"]:
        assert _local_receipt(p).is_file()

def test_direct_visual_observation():
    d=json.loads(OBS.read_text(encoding="utf-8"))
    assert sha(OBS)=="21072288ce8d8d2566ee7c13b548c5258267e61a4e51e3fd32f418cdf65d5eee"
    assert d["direct_model_view"] is True and d["frames_viewed"]==7
    result=json.loads(P.read_text(encoding="utf-8"))
    expected={Path(x).name for x in result["media_read"]["visual_review_paths"]}
    assert {Path(x["path"]).name for x in d["observations"]}==expected

def test_wechat_comment_boundary():
    raw=WECHAT.read_text(encoding="utf-8")
    assert sha(WECHAT)=="5c033fef76aea21713301121e3cdbfca68a59917e0bc3b74d1eed97fa13415d8"
    assert "appmsg_token" in raw and "comment_id" in raw
    assert "status" in raw and "200" in raw

def test_status_id_and_choice():
    assert xv.status_id("https://x.com/NASA/status/2111180963661435219")=="2111180963661435219"
    cs=[{"url":"https://v.invalid/a.mp4","width":480,"height":270,"bitrate":100},
        {"url":"https://v.invalid/b.mp4","width":1280,"height":720,"bitrate":200},
        {"url":"https://v.invalid/c.mp4","width":1920,"height":1080,"bitrate":300}]
    got=xv.choose(cs,1280); assert got["width"]==1280
