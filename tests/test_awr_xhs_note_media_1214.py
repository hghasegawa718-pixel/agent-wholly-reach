from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_xhs_note_media as xm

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

BASE = ROOT / "assets" / "live-receipts-1.6.214"
P = BASE / "xhs-note-media-adapter-1214" / "xhs-note-media-result.json"
OBS = BASE / "xhs-visual-observation-1214.json"
ADAPTER = _paths.find_script(ROOT / "scripts", "research_xhs_note_media.py")
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    s = ADAPTER.read_text(encoding="utf-8")
    assert "research_xhs_browser" in s and "research_media_full_read" in s
    assert "browser_profile_read" in s and "identity_rotated" in s
    assert sha(ADAPTER) == "5169a55b5072a045da16b408c9bcf701769e76a8572e57a4b679aada68a8a601"

def test_live_video_and_image_receipt():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert sha(P) == "8694f7c53dd0dd32854abb4f42f93acd3c7480921a38fd5c3efcc04c2af1bf30"
    assert d["note_id"] == "6aa0baa4000000002502d87e" and d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert d["browser_profile_read"] is False and d["challenge_solved"] is False
    assert d["identity_rotated"] is False and d["automatic_retries"] == 0
    assert d["media_found"] == {"videos": 1, "images": 1, "subtitles": 3}
    items = {x["kind"]: x for x in d["items"]}
    v = items["video"]
    assert v["status"] == "ok" and v["bytes"] == 49644647
    assert v["sha256"] == "ebaaf9c4f9d0f759d15ed3500dd86328b8d093376088eeed27447e644a8a430c"
    assert v["frames"] == 6 and len(v["visual_review_paths"]) == 7
    assert v["audio_sha256"] == "b961283188e8cd85b02a0f064bc99760b4d0cd5fd70ad1a7186937df7fefafa9"
    assert v["transcript_sha256"] == "f1ba5bf82e6aff8ab115102c07af62d4f74b73ebe701b449445a993990495a2b"
    subs = [x for x in d["items"] if x["kind"] == "subtitle"]
    assert len(subs) == 2 and {x["language"] for x in subs} == {"en-US", "source"}
    assert {x["sha256"] for x in subs} == {"a053a50eec9dac9a92eca80bb659252fed035b6b80e8d06812c867579a8f24df",
                                          "6db72c5ef7c6dd9602a2b0f98c42f3bfdc882504f5600a3fa6651f7361f74ff7"}
    i = items["image"]
    assert i["status"] == "ok" and i["bytes"] == 70176
    assert i["sha256"] == "882e02a90089289fcc30b8de34675144323c79efebaa4843b48a7a658a5b77f5"
    assert "sign=" not in P.read_text(encoding="utf-8") and "csig=" not in P.read_text(encoding="utf-8")
    for row in d["items"]:
        for path in row.get("visual_review_paths") or []:
            assert _local_receipt(path).is_file()

def test_all_visual_paths_were_observed():
    d = json.loads(OBS.read_text(encoding="utf-8"))
    assert sha(OBS) == "52df6bf6011643da2beb0bad757a24ae9fe79b4a26fc633dffa654d98690bef6"
    assert d["viewed_count"] == 8 and len(d["observed"]) == 8
    result = json.loads(P.read_text(encoding="utf-8"))
    expected = {Path(p).name for row in result["items"] for p in row.get("visual_review_paths") or []}
    assert {Path(x["file"]).name for x in d["observed"]} == expected
    for row in d["observed"]:
        path = Path(BASE / "xhs-note-media-adapter-1214" / row["file"])
        assert path.is_file() and sha(path) == row["sha256"]

def test_collect_media_handles_stream_dict():
    note = {"video": {"media": {"stream": {"h264": [{"masterUrl": "http://cdn.invalid/a.mp4?sign=x", "width": 720}]}},
                      "mediaV2": "{\"subtitles\":{\"source\":[{\"url\":\"http://cdn.invalid/a.srt?sign=y\"}]}}"},
            "imageList": [{"urlDefault": "http://cdn.invalid/a.jpg"}]}
    got = xm.collect_media(note)
    assert got["videos"][0]["url"] == "http://cdn.invalid/a.mp4"
    assert got["subtitles"][0]["language"] == "source"
    assert got["images"][0]["url"] == "http://cdn.invalid/a.jpg"
