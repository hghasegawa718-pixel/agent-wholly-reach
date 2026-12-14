from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_full_read.py")
FIRST = ROOT / "assets" / "live-receipts-1.6.206" / "media-full-read-youtube-1206" / "media-full-read-result.json"
SECOND = ROOT / "assets" / "live-receipts-1.6.206" / "media-full-read-youtube-1206b" / "media-full-read-result.json"


def test_aac_reencode_fix_present():
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"-c:a", "aac"' in source
    assert '"aac_reencode"' in source
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "07beccc3f6b1752e0a41545b942e59791533974da21d3a1c79c298e5d0c1ac4f"


def test_first_run_boundary_and_second_run_full_read():
    first = json.loads(FIRST.read_text(encoding="utf-8"))
    second = json.loads(SECOND.read_text(encoding="utf-8"))
    assert first["download_status"] == "downloaded" and first["audio"] is None
    assert hashlib.sha256(FIRST.read_bytes()).hexdigest() == "39acae81aca508a4ed95f85e61ebe818158433d0e78b5b598a89ccc0f16ca0f5"
    assert second["download_status"] == "downloaded"
    assert len(second["media_files"]) == 1 and second["media_files"][0]["bytes"] == 9100498
    assert second["media_files"][0]["sha256"] == "52a8f92ec1aa120704df30dec4b1cbd6c702e60bdb8a6fc758079b7ee62c63ce"
    assert len(second["frames"]) == 4 and len(second["subtitles"]) == 3
    audio = second["audio"]
    assert audio["bytes"] == 3481964 and audio["extraction"] == "aac_reencode"
    assert audio["sha256"] == "7158179e097033abf3cf074575cf6374b0811bf4aec542833b817ea4c4254c08"
    assert audio["asr_model"] == "ggml-base.bin" and audio["asr_seconds"] == 30
    assert audio["transcript_sha256"] == "9b9f42c26bd710fff8c42a2f499758f9ca210a3671e28e383e4ea48e54a6bb72"
    assert second["complete"] is False and second["cookies_read"] is False
    assert hashlib.sha256(SECOND.read_bytes()).hexdigest() == "8b53606d13f504ef8ca5e883d357dd84825464d5b661d9606fa46f21d8f102a5"
    text = (ROOT / "references" / "mandatory-video-audio-asr-1.6.206.md").read_text(encoding="utf-8")
    assert "aac" in text.lower() and "complete=false" in text
