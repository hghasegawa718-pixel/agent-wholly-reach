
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
from pathlib import Path
import argparse, datetime, hashlib, json, subprocess, sys, urllib.parse, urllib.request
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
SCHEMA = "research-wechat-channels-video-media-v1"
READER = _ROOT / "runtime" / "research_media_full_read.py"
PARSER_API = "https://api.bugpk.com/api/wxsph"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fetch_parser(short_uri, proxy, timeout):
    link = "https://weixin.qq.com/sph/" + short_uri
    url = PARSER_API + "?url=" + urllib.parse.quote(link, safe="")
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with opener.open(req, timeout=timeout) as r:
        return r.read(2_000_001)[:2_000_000]


def download(media_url, path, proxy, timeout, limit):
    handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(media_url, headers={"User-Agent": "Mozilla/5.0"})
    with opener.open(req, timeout=timeout) as r, path.open("wb") as f:
        total = 0
        while True:
            block = r.read(1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > limit:
                raise RuntimeError("media_size_limit_exceeded")
            f.write(block)
    return total


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--short-uri")
    p.add_argument("--parser-result")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    p.add_argument("--timeout", type=int, default=90)
    p.add_argument("--max-filesize-mb", type=int, default=100)
    p.add_argument("--frame-count", type=int, default=6)
    p.add_argument("--asr-seconds", type=int, default=30)
    a = p.parse_args(argv)
    out = Path(a.output_dir).resolve()
    marker = out / "wechat-channels-video-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    receipts = []
    if a.parser_result:
        src = Path(a.parser_result).resolve()
        raw = src.read_bytes()
        receipts.append({"kind": "parser_result", "file": src.name, "sha256": sha(src)})
    else:
        if not a.short_uri:
            raise SystemExit("short_uri_or_parser_result_required")
        raw = fetch_parser(a.short_uri, a.proxy, a.timeout)
        src = out / "parser-result.json"
        src.write_bytes(raw)
        receipts.append({"kind": "parser_result", "file": src.name, "sha256": sha(src)})
    d = json.loads(raw.decode("utf-8"))
    if d.get("code") != 200 or not isinstance(d.get("data"), dict):
        raise SystemExit("parser_no_media:" + str(d.get("msg"))[:80])
    data = d["data"]
    media_url = data.get("url")
    if not isinstance(media_url, str) or not media_url.startswith("http"):
        raise SystemExit("parser_no_media_url")
    short_uri = a.short_uri or d.get("short_uri")
    mp4 = out / "video.mp4"
    size = download(media_url, mp4, a.proxy, min(a.timeout, 90), a.max_filesize_mb * 1024 * 1024)
    receipts.append({"kind": "media", "file": mp4.name, "sha256": sha(mp4)})
    media_dir = out / "media"
    cmd = [sys.executable, str(READER), "--url", "https://local.invalid/wechat-channels.mp4",
           "--local-file", str(mp4), "--output-dir", str(media_dir), "--proxy", a.proxy,
           "--max-filesize-mb", str(a.max_filesize_mb), "--frame-count", str(a.frame_count),
           "--asr-seconds", str(a.asr_seconds), "--timeout", str(max(180, a.timeout * 3))]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=max(600, a.timeout * 10))
    if proc.returncode != 0:
        raise SystemExit("media_read_failed:" + proc.stderr[-300:])
    rpath = media_dir / "media-full-read-result.json"
    r = json.loads(rpath.read_text(encoding="utf-8"))
    receipts.append({"kind": "media_full_read", "file": str(rpath.relative_to(out)), "sha256": sha(rpath)})
    audio = r.get("audio") or {}
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "platform": "WeChat Channels", "short_uri": short_uri,
        "source_url": "https://weixin.qq.com/sph/" + short_uri,
        "parser_api": {"host": urllib.parse.urlsplit(PARSER_API).netloc, "code": d.get("code"), "msg": d.get("msg"),
                       "cache_status": d.get("cache_status")},
        "metadata": {"title": data.get("title"), "description": data.get("desc"),
                     "author": (data.get("author") or {}).get("name"), "quality": data.get("quality"),
                     "declared_size": data.get("size"), "publish_time": data.get("publish_time"),
                     "create_time": data.get("create_time"), "duration": data.get("duration"),
                     "has_cover": bool(data.get("cover")), "images": len(data.get("images") or []),
                     "live_photo": len(data.get("live_photo") or []), "music": bool(data.get("music")),
                     "video_backup": len(data.get("video_backup") or [])},
        "source_receipts": receipts,
        "selected_media": {"host": urllib.parse.urlsplit(media_url).netloc,
                           "url_sha256": hashlib.sha256(media_url.encode("utf-8")).hexdigest(),
                           "bytes": size, "sha256": sha(mp4), "download_status": r.get("download_status")},
        "probe_streams": [(s.get("codec_type"), s.get("codec_name")) for s in (r.get("probe") or {}).get("streams", [])],
        "frames": len(r.get("frames", [])), "frame_ocr_ok": sum(1 for x in r.get("frame_ocr", []) if x.get("status") == "ok"),
        "visual_review_images": len((r.get("visual_review") or {}).get("images", [])),
        "audio": {"file": audio.get("file"), "bytes": audio.get("bytes"), "sha256": audio.get("sha256"),
                  "asr_model": audio.get("asr_model"), "asr_seconds": audio.get("asr_seconds"),
                  "transcript_sha256": audio.get("transcript_sha256")},
        "subtitles": len(r.get("subtitles", [])),
        "complete": False, "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "limitations": ["The parser's signed media URL can expire; only its host and SHA-256 are retained.",
                        "Frames and ASR are bounded samples; the model must inspect visual_review paths directly.",
                        "Comments still have no anonymous list endpoint in the first-party preview API.",
                        "No user login, cookie, token, browser profile or CAPTCHA bypass is used."]}
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "bytes": size, "frames": result["frames"],
                      "visual_review_images": result["visual_review_images"], "complete": False}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
