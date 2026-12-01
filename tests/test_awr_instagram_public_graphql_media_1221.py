from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]

def _local_receipt(p):
    cand = Path(p)
    if cand.is_file():
        return cand
    s = str(p).replace("\\", "/")
    idx = s.find("assets/live-receipts-")
    if idx != -1:
        rebased = ROOT / s[idx:]
        if rebased.is_file():
            return rebased
    return cand

B = ROOT / "assets" / "live-receipts-1.6.221" / "instagram-public-graphql-media-1221" / "post-b"


def test_post_discovery_triggers_bounded_media_read():
    result = json.loads((B / "instagram-public-graphql-result.json").read_text(encoding="utf-8"))
    assert result["media_discovered"] == 17
    assert result["media_read_budget"] == 2
    assert len(result["media_reads"]) == 2
    assert all(row["ok"] for row in result["media_reads"])
    assert result["complete"] is False
    assert hashlib.sha256((B / "instagram-public-graphql-result.json").read_bytes()).hexdigest() == "dcc67c2a2a2f4e8c93ede195b62a1761d326a1bbbe2fb2b84edd49869b5f0acb"
    media = json.loads((B / "media-00" / "media-full-read-result.json").read_text(encoding="utf-8"))
    assert media["media_files"][0]["bytes"] == 4244858
    assert media["media_files"][0]["sha256"] == "7e43fe52a374494fceae5a6e76927e5c55148bd4464b428c35aff06c1dfc08d0"


def test_visual_observation_is_hash_bound_and_directly_viewed():
    p = B / "visual-observation-1221.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == "36b524f3c12a6e4578b957f7c92fb17bc469bba181267f830521c13c9ee75f3c"
    assert d["view_image_reviewed"] is True and len(d["view_image_paths"]) == 8
    assert all(_local_receipt(row["path"]).is_file() for row in d["view_image_paths"])
    assert all(hashlib.sha256(_local_receipt(row["path"]).read_bytes()).hexdigest() == row["sha256"]
               for row in d["view_image_paths"])
    assert d["complete"] is False
