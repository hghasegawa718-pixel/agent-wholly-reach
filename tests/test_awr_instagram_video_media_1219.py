from pathlib import Path
import hashlib, json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_instagram_video_media as iv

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

BASE=ROOT/"assets/live-receipts-1.6.219"
ADAPTER=_paths.find_script(ROOT, "scripts/research_instagram_video_media.py")
P=BASE/"instagram-video-media-adapter-1219b/instagram-video-media-result.json"
OBS=BASE/"instagram-video-media-adapter-1219b/instagram-video-visual-observation-1219.json"
UA_BOUNDARY=BASE/"instagram-video-media-adapter-1219/instagram-embed-captioned.html"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s=ADAPTER.read_text(encoding="utf-8")
    assert "research_media_full_read" in s and "video_url" in s
    assert "cookies_read" in s and "identity_rotated" in s
    assert sha(ADAPTER)=="ab7175ef33901e3b0e1d94564f2a875b3ac0d61c854c22e328896d16ea380c33"

def test_live_instagram_video_receipt():
    d=json.loads(P.read_text(encoding="utf-8"))
    assert sha(P)=="d5e3ba04f7113566f545055542e9dc8c354dec38cc48f82eeddfabbd4c68953a"
    assert d["status"]=="ok" and d["shortcode"]=="DfajF1zvsbl" and d["complete"] is False
    assert d["authentication"]=="none" and d["cookies_read"] is False
    assert d["tokens_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["selected_media"]["content_type"]=="video/mp4"
    assert d["selected_media"]["bytes"]==4244858
    assert d["selected_media"]["retained_sha256"]=="7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0"
    assert d["media_read"]["frames"]==6 and len(d["media_read"]["visual_review_paths"])==7
    assert d["media_read"]["audio_sha256"] and d["media_read"]["transcript_sha256"]
    text=P.read_text(encoding="utf-8")
    assert "_nc_ohc" not in text and "?_nc_" not in text and '"video_url":' not in text
    for p in d["media_read"]["visual_review_paths"]:
        assert _local_receipt(p).is_file()

def test_direct_visual_observation():
    d=json.loads(OBS.read_text(encoding="utf-8"))
    assert sha(OBS)=="e0062246a77dcdaefadb0ddac0e0c7e799bb49d25ee343bd2294a751c4c2fc3b"
    assert d["view_image_reviewed"] is True and len(d["view_image_paths"])==7
    result=json.loads(P.read_text(encoding="utf-8"))
    assert {Path(x["path"]).name for x in d["view_image_paths"]}=={
        Path(x).name for x in result["media_read"]["visual_review_paths"]}
    assert d["audio_findings"]["asr_text"]=="[Music]"

def test_user_agent_variant_boundary():
    raw=UA_BOUNDARY.read_text(encoding="utf-8")
    assert sha(UA_BOUNDARY)=="c934daca5e18853abb3f010c32aa6b11203d31847750899267f255cae67de9d3"
    assert "video_url" not in raw

def test_url_parsing_and_extraction():
    assert iv.parse_post("https://www.instagram.com/reel/DfajF1zvsbl/")=="DfajF1zvsbl"
    assert iv.extract_video_url("<div>no video here</div>") is None
    frag=("video_url"+chr(92)*2+'":'+chr(92)*2+'"https:'
          +(chr(92)*3+'/')*2+"cdn.invalid/v.mp4?x=1"+chr(92)+'"')
    assert iv.extract_video_url(frag)=="https://cdn.invalid/v.mp4?x=1"
