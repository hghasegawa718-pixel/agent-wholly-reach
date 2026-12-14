from pathlib import Path
import hashlib, json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import research_tumblr_post_media as tm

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

BASE=ROOT/"assets/live-receipts-1.6.217"
ADAPTER=_paths.find_script(ROOT, "scripts/research_tumblr_post_media.py")
P=BASE/"tumblr-post-media-adapter-1217b/tumblr-post-media-result.json"
OBS=BASE/"tumblr-post-media-adapter-1217b/tumblr-visual-observation-1217.json"
REDDIT=BASE/"reddit-json-browser-raw.json"
BARE=BASE/"tumblr-bare-browser-raw.json"
CANON=BASE/"tumblr-canonical-browser-raw.json"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s=ADAPTER.read_text(encoding="utf-8")
    assert "research_media_full_read" in s and "browser_profile_read" in s
    assert "cookies_read" in s and "identity_rotated" in s
    assert sha(ADAPTER)=="5891594424559dd258fd9026a41bcd9f40ddef553126ae14c9adcc896861a42c"

def test_live_tumblr_media_receipt():
    d=json.loads(P.read_text(encoding="utf-8"))
    assert sha(P)=="b7ed06416abfd59660915b86a0531a225d5bf05ed4892ce63b85c2cd6bac4d08"
    assert d["post_id"]=="682571098666205184" and d["complete"] is False
    assert d["authentication"]=="none" and d["cookies_read"] is False
    assert d["tokens_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["media_found"]["images"]==2 and d["media_found"]["videos"]==0
    items=d["items"]; assert len(items)==2 and all(x["status"]=="ok" for x in items)
    assert [x["bytes"] for x in items]==[25433,20080]
    assert [x["sha256"] for x in items]==[
      "cdfa615b5744ac9fde8856342f2b6b5f70a960cfb940c8995aeeab1cd099b2f8",
      "c9b0325b09ed221e8b2d113cc0c0c1b900f1ffad28b014cc2ee4f8759d6f873a"]
    for x in items:
        assert len(x["visual_review_paths"])==1
        assert _local_receipt(x["visual_review_paths"][0]).is_file()
    assert "64.media.tumblr.com/" not in P.read_text(encoding="utf-8")

def test_direct_visual_observation():
    d=json.loads(OBS.read_text(encoding="utf-8"))
    assert sha(OBS)=="9af9442032c2645784b13a232d1e527e7557796ec54f259d5d05f305457cff05"
    assert d["direct_model_view"] is True and d["images_viewed"]==2
    result=json.loads(P.read_text(encoding="utf-8"))
    expected={Path(x).name for row in result["items"] for x in row["visual_review_paths"]}
    assert {Path(x["path"]).name for x in d["observations"]}==expected

def test_boundaries_retained():
    assert sha(REDDIT)=="8111c96b20f622eae7dfdd3f5eb0b61d4d2dde0d71efc54201715c91afb7ef2d"
    assert "403" in REDDIT.read_text(encoding="utf-8")
    assert sha(BARE)=="755b7e728d649d7375a2fbae84a39f66bab2b274d2f2bbd6923416dd1eb0d9ff"
    assert "explore/trending" in BARE.read_text(encoding="utf-8")
    assert sha(CANON)=="6cc06dd0f4fc49d5235ae2be2fc8305545de3153eb02da9481b0c97fab2a4a64"

def test_post_id_and_variants():
    assert tm.post_id("https://www.tumblr.com/x/682571098666205184/slug")=="682571098666205184"
    src="https://64.media.tumblr.com/a/b/s250x400/c.pnj"
    assert tm.variants(src)[0].endswith("/s2048x2048/c.pnj")
    assert tm.variants(src)[-1]==src
