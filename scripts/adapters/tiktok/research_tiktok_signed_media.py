"""Anonymous TikTok signed video/metadata/caption reader with mandatory media review.

The vendored MIT scraper signs TikTok's public web API with one fixed proxy.
The selected MP4 is actually downloaded, then research_media_full_read.py
extracts frames, contact sheet, AAC audio, local ASR and visual_review paths.
No login, user cookie, token, browser profile, CAPTCHA bypass, identity or
proxy rotation. Signed play URLs stay in memory and are never written out.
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

import os

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_tiktok_signed_comments as signed

SCHEMA = "research-tiktok-signed-media-v1"
FULL_READ = _ROOT / "runtime" / "research_media_full_read.py"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def project_metadata(media: dict[str, Any]) -> dict[str, Any]:
    video = media.get("video") or {}
    author = media.get("author") or {}
    music = media.get("music") or {}
    qualities = []
    for row in video.get("qualities") or []:
        qualities.append({
            "quality": row.get("quality"), "codec": row.get("codec"),
            "format": row.get("format"), "width": row.get("width"),
            "height": row.get("height"), "bitrate": row.get("bitrate"),
            "fps": row.get("fps"), "size_bytes": row.get("size_bytes"),
        })
    return {
        "id": str(media.get("id") or ""),
        "type": media.get("type"),
        "description": media.get("description") or "",
        "author": {
            "id": str(author.get("id") or ""),
            "username": author.get("username") or "",
            "nickname": author.get("nickname") or "",
            "is_verified": author.get("is_verified"),
            "is_private": author.get("is_private"),
        },
        "video": {
            "duration_seconds": video.get("duration_seconds"),
            "width": video.get("width"), "height": video.get("height"),
            "quality": video.get("quality"), "format": video.get("format"),
            "codec": video.get("codec"), "bitrate": video.get("bitrate"),
            "size_bytes": video.get("size_bytes"), "qualities": qualities,
        },
        "images": len(media.get("images") or []),
        "music": {
            "id": str(music.get("id") or ""), "title": music.get("title") or "",
            "author_name": music.get("author_name") or "",
            "duration_seconds": music.get("duration_seconds"),
            "is_original_sound": music.get("is_original_sound"),
        },
        "signed_urls_written": False,
    }


def choose_quality(media: dict[str, Any], limit: int) -> dict[str, Any]:
    rows = [row for row in (media.get("video") or {}).get("qualities") or []
            if row.get("play_link")]
    if not rows:
        raise RuntimeError("no_play_link")
    fitting = [row for row in rows if 0 < int(row.get("size_bytes") or 0) <= limit]
    pool = fitting or rows
    return sorted(pool, key=lambda row: int(row.get("size_bytes") or 0))[0]


def run(args: argparse.Namespace) -> int:
    if args.proxy and not signed.PROXY_RE.fullmatch(args.proxy):
        print(json.dumps({"status": "failed", "error": "bad_proxy"}, ensure_ascii=True))
        return 2
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "result.json"
    if marker.exists():
        print(json.dumps({"status": "failed", "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    signed.bootstrap_curl()
    videos = signed.import_scraper(args.proxy)
    from curl_cffi import requests as cffi
    ref = signed.video_ref(args.video, videos)
    video_id = str(videos.video_id(ref, country=args.country))
    media = videos.get_media(ref, country=args.country)
    meta = project_metadata(media)
    limit = args.max_mb * 1024 * 1024
    pick = choose_quality(media, limit)
    session = cffi.Session(impersonate="chrome")
    session.proxies = {"http": args.proxy, "https": args.proxy}
    response = session.get(pick["play_link"], headers={
        "Referer": "https://www.tiktok.com/",
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    }, timeout=args.timeout)
    raw = response.content
    if response.status_code != 200 or not raw or len(raw) > limit + 1:
        raise RuntimeError(f"media_download_failed:{response.status_code}:{len(raw)}")
    download_dir = out / "downloaded"
    download_dir.mkdir(exist_ok=True)
    media_path = download_dir / "signed-video.mp4"
    media_path.write_bytes(raw)
    metadata_path = out / "signed-metadata.json"
    metadata_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    caption_status = "ok"
    caption_error = None
    try:
        tracks = videos.get_transcript(ref, country=args.country)
        caption = {
            "video_id": str(tracks.get("video_id") or video_id),
            "language": tracks.get("language"),
            "is_auto_generated": tracks.get("is_auto_generated"),
            "is_translation": tracks.get("is_translation"),
            "available_languages": tracks.get("available_languages") or [],
            "segment_count": tracks.get("segment_count"),
            "text": tracks.get("text") or "",
            "segments": tracks.get("segments") or [],
        }
    except Exception as exc:
        caption_status = "unavailable"
        caption_error = f"{type(exc).__name__}: {exc}"
        caption = {"video_id": video_id, "segment_count": 0, "text": "", "segments": []}
    caption_path = out / "signed-captions.json"
    caption_path.write_text(json.dumps(caption, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    read_dir = out / "media-read"
    descriptor = f"https://www.tiktok.com/local-media/{video_id}/direct-media.mp4"
    command = [
        sys.executable, str(FULL_READ), "--url", descriptor,
        "--output-dir", str(read_dir), "--local-file", str(media_path),
        "--proxy", args.proxy, "--max-filesize-mb", str(args.max_mb),
        "--frame-count", str(args.frame_count), "--asr-seconds", str(args.asr_seconds),
        "--timeout", str(args.timeout), "--ocr-languages", args.ocr_languages,
        "--ocr-timeout", str(args.ocr_timeout),
    ]
    proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=args.timeout + 120)
    read_result_path = read_dir / "media-full-read-result.json"
    if proc.returncode != 0 or not read_result_path.is_file():
        raise RuntimeError(f"media_full_read_failed:{proc.returncode}:{proc.stderr[:300]}")
    read_result = json.loads(read_result_path.read_text(encoding="utf-8"))
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "video_id": video_id,
        "route": "vendored-omkar-tiktok-scraper-signed-web-api",
        "proxy_used": bool(args.proxy),
        "authentication": "anonymous",
        "cookie_file_read": False,
        "token_read": False,
        "browser_profile_read": False,
        "captcha_solved": False,
        "identity_rotation": False,
        "proxy_rotation": False,
        "automatic_retries": 0,
        "metadata": {
            "file": metadata_path.name,
            "sha256": sha_bytes(metadata_path.read_bytes()),
            "duration_seconds": meta["video"]["duration_seconds"],
            "width": meta["video"]["width"],
            "height": meta["video"]["height"],
            "codec": meta["video"]["codec"],
        },
        "selected_quality": {
            "quality": pick.get("quality"), "codec": pick.get("codec"),
            "width": pick.get("width"), "height": pick.get("height"),
            "size_bytes": int(pick.get("size_bytes") or 0),
        },
        "media_file": {
            "file": str(media_path.relative_to(out)).replace("\\", "/"),
            "absolute_path": str(media_path.resolve()),
            "bytes": len(raw), "sha256": sha_bytes(raw),
        },
        "captions": {
            "status": caption_status, "error": caption_error,
            "file": caption_path.name, "sha256": sha_bytes(caption_path.read_bytes()),
            "language": caption.get("language"),
            "segment_count": caption.get("segment_count"),
        },
        "media_full_read": {
            "file": "media-read/media-full-read-result.json",
            "sha256": sha_bytes(read_result_path.read_bytes()),
            "frames": len(read_result.get("frames") or []),
            "audio": bool(read_result.get("audio")),
            "contact_sheet": (read_result.get("contact_sheet") or {}).get("file"),
            "visual_review": read_result.get("visual_review") or {},
            "local_descriptor": descriptor,
            "acquisition": read_result.get("acquisition"),
        },
        "semantic_review_required": True,
        "complete": False,
        "limitations": [
            "The local descriptor is not a network fetch URL; retained signed-play bytes were read by media_full_read.",
            "Signed play links and site-issued session values stay in memory and are not written to receipts.",
            "Frames and captions are evidence for the research agent's semantic review; this adapter does not claim model observation.",
            "One bounded public rendition is downloaded; other renditions and live streams remain unknown.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema": "research-tiktok-signed-media-manifest-v1",
        "adapter_sha256": sha_bytes(HERE.joinpath(Path(__file__).name).read_bytes()),
        "comments_adapter_sha256": sha_bytes(HERE.joinpath("research_tiktok_signed_comments.py").read_bytes()),
        "vendored_scraper_sha256": signed_sha(),
        "result": {"file": "result.json", "sha256": sha_bytes(marker.read_bytes())},
        "metadata": {"file": "signed-metadata.json", "sha256": sha_bytes(metadata_path.read_bytes())},
        "captions": {"file": "signed-captions.json", "sha256": sha_bytes(caption_path.read_bytes())},
        "media": {"file": str(media_path.relative_to(out)).replace("\\", "/"), "sha256": sha_bytes(raw)},
        "media_full_read": {"file": "media-read/media-full-read-result.json",
                            "sha256": sha_bytes(read_result_path.read_bytes())},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("video_id", "selected_quality", "captions")} | {
        "media_bytes": len(raw), "frames": result["media_full_read"]["frames"],
        "audio": result["media_full_read"]["audio"], "result_sha256": manifest["result"]["sha256"],
    }, ensure_ascii=False))
    return 0


def signed_sha() -> str:
    vendor = signed.VENDOR
    files = [p for p in vendor.rglob("*") if p.is_file()
             and "__pycache__" not in p.parts and p.suffix != ".pyc"]
    return sha_bytes(b"".join(sorted(p.read_bytes() for p in files)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--country", default="us")
    parser.add_argument("--max-mb", type=int, default=80)
    parser.add_argument("--frame-count", type=int, default=6)
    parser.add_argument("--asr-seconds", type=int, default=60)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--ocr-languages", default="eng")
    parser.add_argument("--ocr-timeout", type=int, default=60)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
