"""Read a public Instagram Reel/post video anonymously from its embed page.

The first-party public embed HTML exposes a signed CDN video URL in its relay
data. This adapter resolves that URL, downloads the mp4 through the normal
anonymous proxy, retains the original bytes and runs the mandatory media reader
for frames, contact sheet, AAC audio, local ASR and stream metadata. Signed URL
values are never stored: only host, path and SHA-256 are kept in the result.
No login, cookie, token, browser profile, captcha bypass or identity rotation.
complete=false; semantic review of the visual record remains the agent's work.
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
import argparse, datetime, hashlib, html, json, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
READER = _ROOT / "runtime" / "research_media_full_read.py"
SCHEMA = "research-instagram-video-media-v1"
SHORTCODE = re.compile(r"^[A-Za-z0-9_-]{5,}$")
UA = "Mozilla/5.0"
VIDEO_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def parse_post(value):
    parsed = urlsplit(str(value or "").strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("credential_free_https_instagram_url_required")
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in {"instagram.com", "www.instagram.com", "instagr.am", "www.instagr.am"}:
        raise ValueError("instagram_host_required")
    parts = [x for x in parsed.path.split("/") if x]
    if len(parts) < 2 or parts[0] not in {"p", "reel", "tv"}:
        raise ValueError("instagram_post_path_required")
    if not SHORTCODE.fullmatch(parts[1]):
        raise ValueError("instagram_shortcode_required")
    return parts[1]


def fetch(url, proxy, timeout, referer=None, ua=UA):
    headers = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,video/mp4,*/*"}
    if referer:
        headers["Referer"] = referer
    handlers = [ProxyHandler({"http": proxy, "https": proxy})] if proxy else []
    request = Request(url, headers=headers)
    with build_opener(*handlers).open(request, timeout=min(timeout, 90)) as response:
        return response.read(60_000_001), response.status, response.headers.get("content-type", "")


def decode_escaped(raw):
    url = raw
    for _ in range(8):
        url = url.replace("\\/", "/")
    url = url.replace("\\u0025", "%").replace("\\u0026", "&")
    return html.unescape(url)


def extract_video_url(text):
    index = text.find("video_url")
    if index < 0:
        return None
    start = text.find("https:", index)
    if start < 0 or start - index > 120:
        return None
    end = text.find('\\"', start)
    if end < 0:
        return None
    url = decode_escaped(text[start:end])
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.path.lower().endswith(".mp4"):
        return None
    return url


def embed_meta(text):
    match = re.search(r'<div class="Embed"([^>]*)>', text, re.S)
    attrs = match.group(1) if match else ""
    def attr(name):
        found = re.search(rf'{name}="([^"]*)"', attrs)
        return html.unescape(found.group(1)) if found else None
    owner = None
    m = re.search(r'<a class="Avatar" href="https://www\.instagram\.com/([A-Za-z0-9._]+)/', text)
    if not m:
        m = re.search(r"Instagram post shared by @([A-Za-z0-9._]+)", text)
    if m:
        owner = m.group(1)
    return {"media_id": attr("data-media-id"), "owner_id": attr("data-owner-id"),
            "owner_username": owner, "media_type": attr("data-media-type"),
            "permalink": (urlsplit(html.unescape(attr("data-permalink") or "")).path.rstrip("/") or None)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--max-filesize-mb", type=int, default=100)
    ap.add_argument("--frame-count", type=int, default=6)
    ap.add_argument("--asr-seconds", type=int, default=45)
    a = ap.parse_args(argv)
    shortcode = parse_post(a.url)
    out = Path(a.output_dir).resolve()
    marker = out / "instagram-video-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    embed_url = f"https://www.instagram.com/p/{shortcode}/embed/captioned/"
    raw, status, content_type = fetch(embed_url, a.proxy, a.timeout)
    (out / "instagram-embed-captioned.html").write_bytes(raw)
    text = raw.decode("utf-8", "replace")
    video_url = extract_video_url(text)
    if not video_url:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "no_public_video_in_embed",
                          "embed_http_status": status, "embed_sha256": sha(out / "instagram-embed-captioned.html")}, ensure_ascii=True))
        return 2
    parsed = urlsplit(video_url)
    unsigned = f"https://{parsed.netloc}{parsed.path}"
    video_bytes, video_status, video_ct = fetch(video_url, a.proxy, a.timeout,
                                                 referer="https://www.instagram.com/", ua=VIDEO_UA)
    limit = a.max_filesize_mb * 1024 * 1024
    if video_status != 200 or len(video_bytes) > limit or "video" not in video_ct:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "video_download_invalid",
                          "http_status": video_status, "content_type": video_ct, "bytes": len(video_bytes)}, ensure_ascii=True))
        return 2
    retained = out / "retained-video.mp4"
    retained.write_bytes(video_bytes)
    cmd = [sys.executable, str(READER), "--url", unsigned, "--local-file", str(retained),
           "--output-dir", str(out / "video-read"), "--proxy", a.proxy,
           "--timeout", str(a.timeout), "--frame-count", str(a.frame_count),
           "--asr-seconds", str(a.asr_seconds), "--max-filesize-mb", str(a.max_filesize_mb)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=a.timeout + 300)
    rpath = out / "video-read/media-full-read-result.json"
    if not rpath.is_file():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "media_read_failed",
                          "stderr": proc.stderr[-300:]}, ensure_ascii=True))
        return 2
    rd = json.loads(rpath.read_text(encoding="utf-8"))
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok", "shortcode": shortcode,
        "source_url_sha256": hashlib.sha256(a.url.encode()).hexdigest(),
        "embed": {"url": embed_url, "http_status": status, "sha256": sha(out / "instagram-embed-captioned.html"),
                  "meta": embed_meta(text), "video_url_discovered": True},
        "selected_media": {"host": parsed.netloc, "path": parsed.path,
                           "signed_url_sha256": hashlib.sha256(video_url.encode()).hexdigest(),
                           "http_status": video_status, "content_type": video_ct,
                           "bytes": len(video_bytes), "retained_sha256": sha(retained)},
        "media_read": {"receipt": "video-read/media-full-read-result.json", "receipt_sha256": sha(rpath),
                       "frames": len(rd.get("frames") or []),
                       "visual_review_paths": [x.get("absolute_path") for x in (rd.get("visual_review") or {}).get("images", [])],
                       "audio_sha256": (rd.get("audio") or {}).get("sha256"),
                       "transcript_sha256": (rd.get("audio") or {}).get("transcript_sha256"),
                       "media_files": rd.get("media_files")},
        "complete": False, "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "limitations": [
            "Public embed HTML is a bounded first-party surface; the signed CDN URL is transient and not stored.",
            "One public video variant is downloaded; original upload quality and non-public media are not inferred.",
            "The model must call view_image on every visual_review path before drawing conclusions.",
            "Comments and complete reply trees are outside this adapter; use the bounded embed/yt-dlp comment routes.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": "ok", "shortcode": shortcode,
                      "bytes": len(video_bytes), "frames": len(rd.get("frames") or []),
                      "visual_review_paths": len(result["media_read"]["visual_review_paths"]),
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
