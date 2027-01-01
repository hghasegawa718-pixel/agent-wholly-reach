"""Force full media acquisition and information extraction for research.

Downloads a public video with the resolved yt-dlp runtime under explicit size
and duration bounds, then uses available ffprobe/ffmpeg to extract stream
metadata, representative frames, a contact sheet and audio. Original images,
frames and contact sheets are emitted as model-ready visual_review paths so the
model can inspect them directly with view_image. OCR text is supplementary only.
Subtitle files are read as text. No login, cookie, token, browser profile or captcha bypass is
used. The result stays complete=false: semantic review of frames and audio is
performed by the research agent, not claimed by this adapter.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths
if str(_SKILL_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt


import argparse
import datetime
import hashlib
import math
import json
import re
import urllib.parse
import urllib.request
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_video_ytdlp as vy  # noqa: E402

SCHEMA = "research-media-full-read-v1"
IMAGE_RE = re.compile(r"\.(?:jpe?g|png|webp|gif|bmp)(?:\?|$)", re.I)

def is_image_url(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    if IMAGE_RE.search(parts.path):
        return True
    host = (parts.hostname or "").lower().rstrip(".")
    if host == "qpic.cn" or host.endswith(".qpic.cn"):
        return any(
            key.lower() == "wx_fmt"
            for key, _ in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        )
    return False


DIRECT_VIDEO_RE = re.compile(r"\.(?:mp4|webm|m4v|mov|avi|mkv|mp3|m4a|wav|ogg)(?:\?|$)", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def http_headers(url: str) -> dict[str, str]:
    """Public, credential-free request headers for anonymous media CDNs."""
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    referer = "https://" + host + "/"
    for suffix, origin in (
        ("doubanio.com", "https://www.douban.com/"),
        ("zhimg.com", "https://www.zhihu.com/"),
        ("sinaimg.cn", "https://weibo.com/"),
        ("xhscdn.com", "https://www.xiaohongshu.com/"),
        ("qpic.cn", "https://www.qq.com/"),
        ("gtimg.cn", "https://www.qq.com/"),
        ("360buyimg.com", "https://item.jd.com/"),
        ("c-ctrip.com", "https://www.ctrip.com/"),
        ("mafengwo.net", "https://www.mafengwo.cn/"),
        ("meituan.net", "https://www.dianping.com/"),
        ("alicdn.com", "https://www.taobao.com/"),
        ("twimg.com", "https://x.com/"),
        ("fbcdn.net", "https://www.facebook.com/"),
        ("tiktokcdn.com", "https://www.tiktok.com/"),
        ("byteimg.com", "https://www.douyin.com/"),
    ):
        if host == suffix or host.endswith("." + suffix):
            referer = origin
            break
    return {"User-Agent": "Mozilla/5.0", "Referer": referer}




def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def run_json(command: list[str], timeout: int) -> dict[str, Any]:
    if rt.restricted():
        raise RuntimeError("runtime_restricted")
    proc = subprocess.run(command, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"command_failed:{proc.returncode}:{proc.stderr[:300]}")
    return json.loads(proc.stdout)


def run_ocr(path: Path, languages: str, psm: int, timeout: int) -> dict[str, Any]:
    """Only use OCR when every requested language is available locally."""
    source, command = rt.resolve("tesseract", _SKILL_ROOT)
    data = rt.tessdata_dir(_SKILL_ROOT, languages) if command else None
    engine = "bundled_tesseract_5.5.3" if source == "bundled" else "tesseract"
    info = {"engine": engine, "source": source, "languages": languages, "psm": psm}
    if timeout <= 0 or not command or data is None:
        reason = "disabled" if timeout <= 0 else ("tesseract" if not command else "tessdata")
        return {**info, "status": "runtime_unavailable", "reason": reason}
    command = [*command, str(path), "stdout", "--tessdata-dir", str(data),
               "-l", languages, "--psm", str(psm)]
    env = os.environ.copy()
    env["TESSDATA_PREFIX"] = str(data)
    try:
        proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {**info, "status": "failed", "error": type(exc).__name__}
    # Tesseract can exit zero after silently falling back to just one language.
    if proc.returncode or "Failed loading language" in proc.stderr or "Error opening data file" in proc.stderr:
        return {**info, "status": "failed", "error": "ocr_failed"}
    text = proc.stdout[:12000]
    return {**info, "status": "ok",
            "bytes": len(proc.stdout.encode("utf-8", errors="replace")),
            "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "text": text}


def run_asr(audio_path: Path, ffmpeg: list[str], seconds: int, timeout: int) -> dict[str, Any]:
    """Return optional fields only; missing/failed ASR never replaces pending review."""
    if seconds <= 0 or timeout <= 0:
        return {"asr_status": "disabled"}
    source, command = rt.resolve("whisper-cli", _SKILL_ROOT)
    model = rt.whisper_model(_SKILL_ROOT) if command else None
    if not command or not model or not ffmpeg:
        reason = "whisper-cli" if not command else ("whisper_model" if not model else "ffmpeg")
        return {"asr_status": "runtime_unavailable", "asr_reason": reason}
    out = audio_path.parent
    wav = out / "audio-asr.wav"
    text_path = out / "transcript.txt"
    if wav.exists() or wav.is_symlink() or text_path.exists() or text_path.is_symlink():
        return {"asr_status": "failed", "asr_reason": "existing_output"}
    try:
        subprocess.run([*ffmpeg, "-n", "-v", "error", "-t", str(seconds), "-i", str(audio_path),
                        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)],
                       capture_output=True, check=True, timeout=timeout)
        if not wav.is_file() or wav.stat().st_size <= 44:
            return {"asr_status": "failed", "asr_reason": "empty_audio"}
        subprocess.run([*command, "-m", str(model), "-f", str(wav), "-l", "zh", "-otxt", "-of",
                        str(text_path.with_suffix(""))], capture_output=True, check=True, timeout=timeout)
        with text_path.open(encoding="utf-8", errors="replace") as stream:
            text = stream.read(12000)
        if not text.strip():
            return {"asr_status": "failed", "asr_reason": "empty_transcript"}
        return {"asr_status": "ok", "asr_source": source, "asr_model": model.name,
                "asr_seconds": seconds, "transcription": text, "transcript_file": text_path.name,
                "transcript_sha256": sha(text_path)}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"asr_status": "failed", "asr_reason": type(exc).__name__}


def visual_review(out: Path, images: list[Path], videos: list[Path] | None = None,
                  audio: Path | None = None) -> dict[str, Any]:
    """Return model-ready media paths; the model must inspect these directly."""
    video_rows = []
    for path in videos or []:
        if path.is_file():
            video_rows.append({"file": str(path.relative_to(out)), "absolute_path": str(path.resolve()),
                               "bytes": path.stat().st_size, "sha256": sha(path)})
    audio_rows = []
    if audio is not None and audio.is_file():
        audio_rows.append({"file": str(audio.relative_to(out)), "absolute_path": str(audio.resolve()),
                           "bytes": audio.stat().st_size, "sha256": sha(audio)})
    image_rows = []
    for path in images:
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
            head = path.read_bytes()[:16]
            if head.startswith(b"\x89PNG"):
                suffix = ".png"
            elif head.startswith(b"\xff\xd8"):
                suffix = ".jpg"
            elif head.startswith(b"GIF8"):
                suffix = ".gif"
            elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                suffix = ".webp"
            else:
                suffix = ".bin"
            view = path.with_name("image-view" + suffix)
            view.write_bytes(path.read_bytes())
            path = view
        image_rows.append({"file": str(path.relative_to(out)), "absolute_path": str(path.resolve()),
                           "markdown_image": "![" + path.name + "](" + str(path.resolve()).replace("\\", "/") + ")",
                           "bytes": path.stat().st_size, "sha256": sha(path)})
    return {"required": True, "images": image_rows, "videos": video_rows, "audio": audio_rows,
            "instruction": "Call view_image on every image path before drawing conclusions. Frames and contact sheets are the visual record of a video; audio must be transcribed or reviewed. OCR text is supplementary evidence only.",
            "ocr_is_supplementary": True}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--max-filesize-mb", type=int, default=100)
    parser.add_argument("--max-duration-seconds", type=int, default=600)
    parser.add_argument("--frame-count", type=int, default=6)
    parser.add_argument("--asr-seconds", type=int, default=60)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--local-file", default=None, help="Re-read bytes already retained by an earlier receipt")
    parser.add_argument("--ocr-languages", default="eng+chi_sim")
    parser.add_argument("--ocr-timeout", type=int, default=120)
    args = parser.parse_args(argv)
    if not 1 <= args.frame_count <= 20 or args.max_filesize_mb <= 0 or args.max_duration_seconds <= 0:
        raise ValueError("invalid_media_bounds")
    out = Path(args.output_dir).resolve()
    marker = out / "media-full-read-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    if is_image_url(args.url):
        if args.local_file:
            raw = Path(args.local_file).read_bytes()[:20_000_000]
            acquisition = "retained_local_bytes"
        else:
            handlers = [urllib.request.ProxyHandler({"http": args.proxy, "https": args.proxy})] if args.proxy else []
            opener = urllib.request.build_opener(*handlers)
            request = urllib.request.Request(args.url, headers=http_headers(args.url))
            with opener.open(request, timeout=min(args.timeout, 60)) as response:
                raw = response.read(20_000_001)[:20_000_000]
            acquisition = "network_download"
        image_path = out / "image.bin"
        image_path.write_bytes(raw)
        visual = visual_review(out, [image_path])
        ocr = run_ocr(Path(visual["images"][0]["absolute_path"]), args.ocr_languages, 6, args.ocr_timeout)
        if ocr.get("status") == "ok":
            ocr_file = out / "ocr-image.txt"
            ocr_file.write_text(ocr["text"], encoding="utf-8")
            ocr["file"] = ocr_file.name
        result = {
            "schema": SCHEMA, "retrieved_at": utc_now(), "url": args.url,
            "acquisition": acquisition, "media_type": "image", "image": {"file": image_path.name, "bytes": len(raw),
                                             "sha256": hashlib.sha256(raw).hexdigest()},
            "ocr": ocr, "visual_review": visual,
            "semantic_review_required": True, "complete": False,
            "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
            "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
            "limitations": ["The model must call view_image on every visual_review image before drawing conclusions; OCR text is supplementary only.", "complete=false: media is a bounded sample and direct visual review still requires semantic judgment."],
        }
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "ok": True, "media_type": "image",
                          "bytes": len(raw), "ocr_status": ocr.get("status"),
                          "visual_review_images": len(visual["images"]), "complete": False}, ensure_ascii=False))
        return 0
    video_dir = out / "downloaded"
    video_dir.mkdir(exist_ok=True)
    direct_media_path = None
    if args.local_file and not Path(args.local_file).is_file():
        print(json.dumps({"schema": SCHEMA, "ok": False, "error": "local_file_missing"}))
        return 2
    local_direct = bool(args.local_file)
    direct_url = bool(DIRECT_VIDEO_RE.search(urllib.parse.urlsplit(args.url).path))
    if local_direct or direct_url:
        if local_direct:
            source = Path(args.local_file)
            suffix = source.suffix.lstrip(".").lower()
            acquisition = "retained_local_bytes"
        else:
            source = None
            suffix = urllib.parse.urlsplit(args.url).path.rsplit(".", 1)[-1].lower()
            acquisition = "network_download"
        suffix = "".join(ch for ch in suffix if ch.isalnum())[:8] or "bin"
        limit = args.max_filesize_mb * 1024 * 1024
        if source is not None:
            raw = source.read_bytes()[:limit + 1]
        else:
            handlers = [urllib.request.ProxyHandler({"http": args.proxy, "https": args.proxy})] if args.proxy else []
            opener = urllib.request.build_opener(*handlers)
            request = urllib.request.Request(args.url, headers=http_headers(args.url))
            with opener.open(request, timeout=min(args.timeout, 60)) as response:
                raw = response.read(limit + 1)
        if len(raw) > limit:
            print(json.dumps({"schema": SCHEMA, "ok": False,
                              "error": "direct_media_size_limit"}, ensure_ascii=True))
            return 2
        direct_media_path = video_dir / ("direct-media." + suffix)
        direct_media_path.write_bytes(raw)
    if direct_media_path is not None:
        download = {"status": "direct_download", "acquisition": acquisition}
        result_files = []
        media_files = [{"relative_path": str(direct_media_path.relative_to(out)),
                        "path": str(direct_media_path), "bytes": direct_media_path.stat().st_size,
                        "sha256": sha(direct_media_path), "kind": "media"}]
    else:
        if rt.restricted():
            print(json.dumps({"schema": SCHEMA, "ok": False, "error": "runtime_restricted"}, ensure_ascii=True))
            return 2
        yt_command = [
            sys.executable, "-I", str(HERE / "research_video_ytdlp.py"),
            "--mode", "video", "--url", args.url, "--output-dir", str(video_dir),
            "--proxy", args.proxy, "--max-filesize", str(args.max_filesize_mb * 1024 * 1024),
            "--max-duration-seconds", str(args.max_duration_seconds),
            "--timeout", str(args.timeout), "--socket-timeout", "30",
        ]
        download_proc = subprocess.run(yt_command, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", timeout=args.timeout + 60)
        result_files = sorted(video_dir.glob("*-result.json"))
        if not result_files:
            print(json.dumps({"schema": SCHEMA, "ok": False,
                              "error": "yt_dlp_result_missing",
                              "stderr": download_proc.stderr[:500]}, ensure_ascii=True))
            return 2
        download = json.loads(result_files[0].read_text(encoding="utf-8"))
        media_files = [row for row in download.get("files", [])
                       if Path(row["path"]).suffix.lower() in vy.MEDIA_EXTENSIONS]
    ffmpeg = [] if rt.restricted() else rt.resolve("ffmpeg", _SKILL_ROOT)[1]
    ffprobe = [] if rt.restricted() else rt.resolve("ffprobe", _SKILL_ROOT)[1]
    probe: dict[str, Any] = {}
    frames: list[dict[str, Any]] = []
    audio: dict[str, Any] | None = None
    contact: dict[str, Any] | None = None
    if media_files:
        media = Path(media_files[0]["path"])
        if ffprobe:
            probe = run_json([*ffprobe, "-v", "error", "-print_format", "json",
                              "-show_format", "-show_streams", str(media)], args.timeout)
        if ffmpeg:
            frame_dir = out / "frames"
            frame_dir.mkdir(exist_ok=True)
            duration = float((probe.get("format") or {}).get("duration") or 0)
            if duration > 0:
                interval = max(duration / args.frame_count, 0.1)
                run_json_command = [*ffmpeg, "-y", "-v", "error", "-i", str(media),
                                    "-vf", f"fps=1/{interval:.4f},scale=480:-2",
                                    "-frames:v", str(args.frame_count),
                                    str(frame_dir / "frame-%02d.jpg")]
                subprocess.run(run_json_command, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=args.timeout)
            for frame in sorted(frame_dir.glob("frame-*.jpg")):
                frames.append({"file": str(frame.relative_to(out)), "bytes": frame.stat().st_size,
                               "sha256": sha(frame)})
            if frames:
                sheet = out / "contact-sheet.jpg"
                cols = min(3, args.frame_count)
                rows = math.ceil(len(frames) / cols)
                command = [*ffmpeg, "-y", "-v", "error",
                           "-i", str(frame_dir / "frame-%02d.jpg"),
                           "-vf", f"tile={cols}x{rows}", "-frames:v", "1", str(sheet)]
                proc = subprocess.run(command, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=args.timeout)
                if proc.returncode == 0 and sheet.is_file():
                    contact = {"file": str(sheet.relative_to(out)), "bytes": sheet.stat().st_size,
                               "sha256": sha(sheet)}
            has_audio = any(stream.get("codec_type") == "audio" for stream in probe.get("streams", []))
            if has_audio:
                audio_path = out / "audio.m4a"
                proc = subprocess.run([*ffmpeg, "-y", "-v", "error", "-i", str(media),
                                       "-vn", "-c:a", "aac", "-b:a", "128k", str(audio_path)],
                                      capture_output=True, text=True, encoding="utf-8",
                                      errors="replace", timeout=args.timeout)
                if proc.returncode == 0 and audio_path.is_file():
                    audio = {"file": str(audio_path.relative_to(out)), "bytes": audio_path.stat().st_size,
                             "sha256": sha(audio_path), "transcription": "pending_agent_review",
                             "extraction": "aac_reencode"}
                    audio.update(run_asr(audio_path, ffmpeg, args.asr_seconds, args.timeout))
    frame_ocr: list[dict[str, Any]] = []
    for index, frame in enumerate(frames, 1):
        row = run_ocr(out / frame["file"], args.ocr_languages, 11, args.ocr_timeout)
        row["frame"] = frame["file"]
        if row.get("status") == "ok":
            ocr_file = out / "frames" / f"ocr-{index:02d}.txt"
            ocr_file.write_text(row["text"], encoding="utf-8")
            row["file"] = str(ocr_file.relative_to(out))
        frame_ocr.append(row)
    visual_images = []
    if contact is not None:
        visual_images.append(out / contact["file"])
    for frame in frames:
        visual_images.append(out / frame["file"])
    visual = visual_review(out, visual_images,
                           [Path(row["path"]) for row in media_files],
                           out / "audio.m4a" if audio else None)
    subtitles: list[dict[str, Any]] = []
    for path in sorted(video_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".vtt", ".srt", ".ttml", ".json3", ".ass"}:
            subtitles.append({"file": str(path.relative_to(out)), "bytes": path.stat().st_size,
                              "sha256": sha(path), "text_sample": path.read_text(
                                  encoding="utf-8", errors="replace")[:4000]})
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "url": args.url, "media_type": "video",
        "download_status": download.get("status"), "acquisition": download.get("acquisition"),
        "download_result_file": result_files[0].name if result_files else None,
        "media_files": media_files, "probe": probe, "frames": frames,
        "contact_sheet": contact, "audio": audio, "subtitles": subtitles,
        "frame_ocr": frame_ocr, "visual_review": visual,
        "unavailable_extraction_tools": [name for name, tool in
                                         (("ffmpeg", ffmpeg), ("ffprobe", ffprobe)) if not tool],
        "semantic_review_required": True, "complete": False,
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Media is bounded by explicit size/duration; a failed public download is a boundary, not a full-tree claim.",
            "Frames, audio and subtitles are raw evidence; the research agent must review them semantically.",
            "The model must call view_image on every visual_review frame and contact sheet; frame OCR is supplementary and never a full transcript.",
            "No cookie, token, login state or browser profile is read; no captcha is solved.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "ok": bool(media_files), "download_status": download.get("status"),
                      "media_files": len(media_files), "frames": len(frames),
                      "audio": bool(audio), "subtitles": len(subtitles),
                      "frame_ocr_ok": sum(1 for row in frame_ocr if row.get("status") == "ok"),
                      "visual_review_images": len(visual["images"]), "complete": False}, ensure_ascii=False))
    return 0 if media_files else 2


if __name__ == "__main__":
    raise SystemExit(main())