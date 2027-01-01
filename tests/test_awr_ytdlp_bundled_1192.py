from pathlib import Path
import hashlib, json

import pytest
from agent_wholly_reach import portable_runtime as rt

ROOT = Path(__file__).resolve().parents[1]
exe = ROOT / "assets" / "runtime-tools" / "yt-dlp.exe"
sums = ROOT / "assets" / "runtime-tools" / "SHA2-256SUMS"
lic = ROOT / "assets" / "runtime-tools" / "yt-dlp-LICENSE.txt"
R = ROOT / "assets" / "live-receipts-1.6.192" / "ytdlp-bundled"


def test_bundled_ytdlp_matches_official_sums():
    assert exe.is_file() and sums.is_file() and lic.is_file()
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    assert digest == "f5389d3698ecde4ef06f4e6b1ce0294fe9ac1396228c8990b8d3416d6d177a7d"
    assert any(line.startswith(digest) and line.endswith("yt-dlp.exe") for line in sums.read_text(encoding="utf-8").splitlines())
    assert "public domain" in lic.read_text(encoding="utf-8").lower()


def test_default_executable_prefers_windows_bundle(monkeypatch, tmp_path):
    monkeypatch.setattr(rt, 'host', lambda: ('windows', 'x64'))
    monkeypatch.setattr(rt, 'runtime_home', lambda: tmp_path)
    monkeypatch.syspath_prepend(str(ROOT / 'scripts'))
    import research_video_ytdlp as module
    assert Path(module.default_ytdlp_executable()).resolve() == exe.resolve()


def test_live_metadata_receipt():
    result = json.loads((R / "video-result.json").read_text(encoding="utf-8")) if (R / "video-result.json").exists() else None
    if result is None:
        candidates = [p for p in R.glob("*.json") if p.name.endswith("-result.json")]
        if not candidates:
            pytest.skip('historical metadata receipt not included in this checkout')
        result = json.loads(candidates[0].read_text(encoding="utf-8"))
    assert result["schema"] == "research-video-ytdlp-v1"
    assert result["status"] == "metadata_only"
    assert result["platform"] == "youtube"
    assert result["commands"][0]["returncode"] == 0
    assert "assets" not in result["video_url"]
    text = (ROOT / "references" / "ytdlp-bundled-runtime-1.6.192.md").read_text(encoding="utf-8")
    assert "complete=false" in text