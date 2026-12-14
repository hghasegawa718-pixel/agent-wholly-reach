from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_full_read.py")
MANIFEST = ROOT / "assets" / "runtime-tools" / "ocr" / "ocr-runtime-manifest.json"
BASE = ROOT / "assets" / "live-receipts-1.6.209"
IMAGE = BASE / "media-visual-image-1209" / "media-full-read-result.json"
VIDEO = BASE / "media-visual-video-1209" / "media-full-read-result.json"
OBS = BASE / "visual-review-observation-1209.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_direct_visual_review_is_mandatory():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "def visual_review" in source and "view_image on every image path" in source
    assert "--local-file" in source
    assert sha(SCRIPT) == "07beccc3f6b1752e0a41545b942e59791533974da21d3a1c79c298e5d0c1ac4f"
    assert sha(MANIFEST) == "6a80e385c904b530242a7275fef342526d226878876bc68adcde06fd5360997e"
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["engine"].startswith("Tesseract 5.5.3")
    assert "tesseract/tesseract.exe" in manifest["files"]
    assert "tesseract/tessdata/eng.traineddata" in manifest["files"]
    assert "tesseract/tessdata/chi_sim.traineddata" in manifest["files"]


def test_image_and_video_emit_model_ready_paths_and_ocr_is_secondary():
    image = json.loads(IMAGE.read_text(encoding="utf-8"))
    video = json.loads(VIDEO.read_text(encoding="utf-8"))
    assert sha(IMAGE) == "3eacb7215c9ed073f756e18e467e4f42d06e9d8422b401270d3b790764a21914"
    assert sha(VIDEO) == "c86d79808c9ad139dacfce39bdda35d55c7112a9dc93c491d9d27e769b419810"
    assert image["acquisition"] == "retained_local_bytes"
    assert video["acquisition"] == "retained_local_bytes"
    assert image["visual_review"]["required"] is True and image["visual_review"]["ocr_is_supplementary"] is True
    assert len(image["visual_review"]["images"]) == 1
    row = image["visual_review"]["images"][0]
    assert row["absolute_path"].startswith("C:") and row["markdown_image"].startswith("![")
    assert (IMAGE.parent / row["file"]).is_file()
    assert image["ocr"]["status"] == "ok" and "new jobs economy" in image["ocr"]["text"]
    assert video["download_status"] == "direct_download" and len(video["frames"]) == 2
    assert len(video["visual_review"]["images"]) == 3 and len(video["visual_review"]["videos"]) == 1
    assert all((VIDEO.parent / r["file"]).is_file() for r in video["visual_review"]["images"])
    assert all(r["status"] == "ok" for r in video["frame_ocr"])
    assert image["complete"] is False and video["complete"] is False
    assert image["cookies_read"] is False and video["tokens_read"] is False


def test_actual_visual_observation_preserved():
    assert sha(OBS) == "43098fc08bdcd985a0191dc80a4fc13e5a2bb1455701b2ad8bf53c383b099366"
    d = json.loads(OBS.read_text(encoding="utf-8"))
    assert d["tool"].startswith("view_image") and d["complete"] is False
    assert len(d["views"]) == 3 and all("observation" in row for row in d["views"])
    assert any("19,032" in row["observation"] for row in d["views"])
    text = (ROOT / "references" / "media-ocr-1.6.209.md").read_text(encoding="utf-8")
    assert "view_image" in text and "complete=false" in text
