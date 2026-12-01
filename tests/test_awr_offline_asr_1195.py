from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
ASR = ROOT / "assets" / "runtime-tools" / "asr"
R = ROOT / "assets" / "live-receipts-1.6.195" / "media-full-read-asr"


def test_asr_runtime_bundled():
    assert (ASR / "ASR-SOURCES.md").is_file()
    assert (ASR / "ggml-tiny.bin").is_file() and (ASR / "ggml-base.bin").is_file()
    assert (ASR / "whisper" / "Release" / "whisper-cli.exe").is_file()
    text = (ASR / "ASR-SOURCES.md").read_text(encoding="utf-8")
    assert "be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21" in text
    assert "60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe" in text


def test_live_transcription_is_readable():
    d = json.loads((R / "media-full-read-result.json").read_text(encoding="utf-8"))
    audio = d["audio"]
    assert audio["asr_model"] == "ggml-base.bin"
    assert audio["asr_seconds"] == 30
    assert "There are no strangers to love" in audio["transcription"]
    assert audio["transcript_sha256"] == "5168335906b2888d63d3b6e12c93a53b4365a7979baa1edb181d54509aaf081c"
    assert hashlib.sha256((R / "media-full-read-result.json").read_bytes()).hexdigest() == "5cb622b6c0904e75341a2bc42313139fd00201f94ea3c3d8d0d384c0ca999ed9"
    assert d["complete"] is False and d["cookies_read"] is False


def test_reference_keeps_bounded_scope():
    text = (ROOT / "references" / "offline-asr-1.6.195.md").read_text(encoding="utf-8")
    assert "complete=false" in text
    assert "30 秒" in text