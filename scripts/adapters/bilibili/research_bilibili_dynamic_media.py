"""Download and expose all public media inside a B站 dynamic for model review.

The dynamic detail endpoint is read anonymously. Images are saved verbatim as
retained originals; embedded videos are handed to the bundled yt-dlp route with
explicit size/duration bounds. Every original gets a SHA-256. Originals are
returned as model-ready visual_review paths so the research model inspects the
pixels/frames directly; OCR is supplementary and never a substitute. No login,
Cookie/token value, browser profile or captcha bypass is used. complete=false.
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


import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_media_full_read as mfr  # noqa: E402

SCHEMA = "research-bilibili-dynamic-media-v1"
DETAIL = "https://api.bilibili.com/x/polymer/web-dynamic/v1/detail"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def did(value: str) -> str:
    match = re.search(r"(?:opus/|dynamic/)(\d+)", value)
    return match.group(1) if match else (value.strip() if value.strip().isdigit() else "")


def image_name(url: str, fallback: str) -> str:
    path = urllib.parse.urlsplit(url).path
    name = Path(path).name or "image"
    stem = re.sub(r"[^0-9A-Za-z._-]", "_", name)[:80]
    return fallback + "-" + stem


def collect_images(major: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(url: str, source: str) -> None:
        if not isinstance(url, str) or not url.startswith(("http://", "https://")) or url in seen:
            return
        seen.add(url)
        out.append({"url": url, "source": source})

    draw = major.get("draw") or {}
    for item in draw.get("items") or []:
        for key in ("src", "live_src"):
            add(item.get(key) or "", "draw." + key)
    archive = major.get("archive") or {}
    add(archive.get("cover") or "", "archive.cover")
    pgc = major.get("pgc") or {}
    add(pgc.get("cover") or "", "pgc.cover")
    article = major.get("article") or {}
    for key in ("cover_url", "image_url", "cover"):
        add(article.get(key) or "", "article." + key)
    music = major.get("music") or {}
    for key in ("cover", "cover_url", "pic"):
        add(music.get(key) or "", "music." + key)
    common = major.get("common") or {}
    add(common.get("cover_url") or "", "common.cover_url")
    return out


def collect_videos(major: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    archive = major.get("archive") or {}
    bvid = archive.get("bvid")
    if bvid:
        out.append({"url": "https://www.bilibili.com/video/" + bvid,
                    "bvid": bvid, "source": "archive"})
    pgc = major.get("pgc") or {}
    url = pgc.get("jump_url") or ""
    if url.startswith("//"):
        out.append({"url": "https:" + url, "source": "pgc"})
    elif url.startswith(("http://", "https://")):
        out.append({"url": url, "source": "pgc"})
    return out


def download_image(url: str, target: Path, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers=mfr.http_headers(url))
    with opener.open(request, timeout=min(timeout, 60)) as response:
        raw = response.read(20_000_001)[:20_000_000]
    target.write_bytes(raw)
    return {"file": target.name, "absolute_path": str(target.resolve()),
            "bytes": len(raw), "sha256": sha(raw), "url": url}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "bilibili-dynamic-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    ident = did(args.dynamic_id)
    if not ident:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "invalid_dynamic_id"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    detail_url = DETAIL + "?" + urllib.parse.urlencode({"timezone_offset": -480, "id": ident})
    request = urllib.request.Request(detail_url, headers=HEADERS)
    raw_detail = urllib.request.urlopen(request, timeout=args.timeout).read()
    (out / "detail.json").write_bytes(raw_detail)
    detail = json.loads(raw_detail.decode("utf-8", "replace"))
    item = ((detail.get("data") or {}).get("item") or {})
    major = ((item.get("modules") or {}).get("module_dynamic") or {}).get("major") or {}
    images = collect_images(major)
    videos = collect_videos(major)
    image_rows: list[dict[str, Any]] = []
    video_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    image_dir = out / "images"
    video_dir = out / "videos"
    if images:
        image_dir.mkdir(exist_ok=True)
    for index, row in enumerate(images, 1):
        try:
            result = download_image(row["url"],
                                    image_dir / image_name(row["url"], f"media-{index:02d}"),
                                    args.proxy, args.timeout)
            result["source"] = row["source"]
            image_rows.append(result)
        except Exception as exc:
            errors.append({"source": row["source"], "url": row["url"],
                           "error": type(exc).__name__})
    if videos:
        video_dir.mkdir(exist_ok=True)
    for index, row in enumerate(videos, 1):
        target = video_dir / f"video-{index:02d}"
        command = [sys.executable, str(HERE / "research_video_ytdlp.py"),
                   "--output-dir", str(target), "--url", row["url"],
                   "--platform", "bilibili", "--mode", "video",
                   "--quality", args.quality, "--max-filesize",
                   str(args.max_filesize_mb * 1024 * 1024),
                   "--max-duration-seconds", str(args.max_duration_seconds),
                   "--timeout", str(args.timeout)]
        if args.proxy:
            command += ["--proxy", args.proxy]
        try:
            proc = subprocess.run(command, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=args.timeout + 120)
            result_file = next(iter(sorted(target.glob("*-result.json"))), None)
            payload = json.loads(result_file.read_text(encoding="utf-8")) if result_file else {}
            media = [{"file": p.name, "absolute_path": str(p.resolve()),
                      "bytes": p.stat().st_size, "sha256": mfr.sha(p)}
                     for p in sorted(target.iterdir())
                     if p.suffix.lower() in {".mp4", ".webm", ".m4a", ".mp3", ".mkv"}]
            video_rows.append({"source": row["source"], "url": row["url"],
                               "bvid": row.get("bvid"), "status": payload.get("status"),
                               "returncode": proc.returncode, "media": media,
                               "result_file": str(result_file.resolve()) if result_file else None})
        except Exception as exc:
            errors.append({"source": row["source"], "url": row["url"],
                           "error": type(exc).__name__})
    review_images = [Path(row["absolute_path"]) for row in image_rows]
    for row in video_rows:
        for media in row["media"]:
            if Path(media["absolute_path"]).suffix.lower() in IMAGE_EXT:
                review_images.append(Path(media["absolute_path"]))
    visual = mfr.visual_review(out, review_images)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "dynamic_id": ident,
        "detail_url": detail_url, "detail_sha256": sha(raw_detail),
        "major_type": major.get("type"), "dynamic_text":
            ((((item.get("modules") or {}).get("module_dynamic") or {}).get("desc") or {}).get("text")),
        "images": image_rows, "videos": video_rows, "errors": errors,
        "visual_review": visual, "semantic_review_required": True,
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "authentication": "none",
        "limitations": [
            "The model must call view_image on every visual_review image before drawing conclusions.",
            "Video media is a bounded anonymous download; frames and audio still need semantic review.",
            "Counts from the dynamic detail response are hints, not proof of complete media coverage.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "ok": True, "dynamic_id": ident,
                      "major_type": major.get("type"), "images": len(image_rows),
                      "videos": len(video_rows), "visual_review_images":
                      len(visual["images"]), "errors": len(errors), "complete": False},
                     ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dynamic-id", required=True,
                        help="B站 dynamic id or opus/dynamic URL")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--quality", default="360")
    parser.add_argument("--max-filesize-mb", type=int, default=100)
    parser.add_argument("--max-duration-seconds", type=int, default=1800)
    parser.add_argument("--timeout", type=int, default=600)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
