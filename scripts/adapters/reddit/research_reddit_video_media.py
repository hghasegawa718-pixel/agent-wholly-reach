"""Read a public Reddit-hosted video anonymously and perform full media extraction.

Reddit's own JSON endpoints and yt-dlp now require an account, so this helper
uses the public Arctic Shift archive only to recover the post's public media
metadata. It then downloads the anonymous v.redd.it fallback MP4 and the audio
representation from the public DASH manifest, passes each file to the mandatory
media reader, and keeps frames, contact sheet, AAC audio, local ASR and hashes.

No login, user cookie, token, browser profile, challenge bypass or identity
rotation is used. Signed query values are redacted before any receipt is saved.
A single media item is a bounded sample, so results stay complete=false.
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
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

READER = _ROOT / "runtime" / "research_media_full_read.py"
SCHEMA = "research-reddit-video-media-v1"
ARCTIC_IDS = "https://arctic-shift.photon-reddit.com/api/posts/ids"
ARCTIC_SEARCH = "https://arctic-shift.photon-reddit.com/api/posts/search"
USER_AGENT = "deep-research-loop-anonymous/1.0"
MAX_METADATA_BYTES = 8 * 1024 * 1024
MAX_MANIFEST_BYTES = 2 * 1024 * 1024


class RedditVideoError(ValueError):
    pass


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_input(value: str) -> tuple[str, str]:
    value = (value or "").strip()
    if "://" in value:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.username or parsed.password:
            raise RedditVideoError("credential_free_https_url_required")
        host = (parsed.hostname or "").lower().rstrip(".")
        if host == "v.redd.it" or host.endswith(".v.redd.it"):
            media_id = parsed.path.strip("/").split("/")[0]
            if not re.fullmatch(r"[0-9A-Za-z]{5,20}", media_id):
                raise RedditVideoError("reddit_media_id_required")
            return "media_id", media_id
        if host == "redd.it" or host.endswith(".redd.it"):
            post_id = parsed.path.strip("/").split("/")[0]
            if not re.fullmatch(r"[0-9a-z]{4,12}", post_id):
                raise RedditVideoError("reddit_post_id_required")
            return "post_id", post_id
        if host == "reddit.com" or host.endswith(".reddit.com"):
            match = re.search(r"/comments/([0-9a-z]{4,12})", parsed.path)
            if not match:
                raise RedditVideoError("reddit_comment_path_required")
            return "post_id", match.group(1)
        raise RedditVideoError("reddit_or_v_reddit_url_required")
    if re.fullmatch(r"[0-9a-z]{4,12}", value):
        return "post_id", value
    raise RedditVideoError("reddit_post_id_or_video_url_required")


def sanitize_text(value):
    """Redact every query value, leaving media hosts and paths observable."""
    if isinstance(value, dict):
        return {key: sanitize_text(row) for key, row in value.items()}
    if isinstance(value, list):
        return [sanitize_text(row) for row in value]
    if not isinstance(value, str):
        return value
    parsed = urlsplit(value)
    if not parsed.query:
        return value
    pairs = [(key, "REDACTED") for key, _ in parse_qsl(parsed.query, keep_blank_values=True)]
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(pairs), ""))


def opener_for(proxy: str):
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    return build_opener(*handlers)


def fetch_bytes(url: str, proxy: str, timeout: int, cap: int, accept: str, referer: str) -> tuple[bytes, str]:
    request = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": accept,
        "Referer": referer,
    })
    with opener_for(proxy).open(request, timeout=timeout) as response:
        raw = response.read(cap + 1)
        content_type = response.headers.get("content-type", "")
    if len(raw) > cap:
        raise RedditVideoError("download_budget_exceeded")
    return raw, content_type


def fetch_json(url: str, proxy: str, timeout: int) -> tuple[dict, bytes]:
    raw, _ = fetch_bytes(url, proxy, timeout, MAX_METADATA_BYTES, "application/json", "https://www.reddit.com/")
    payload = json.loads(raw.decode("utf-8-sig", errors="replace"))
    if not isinstance(payload, dict):
        raise RedditVideoError("archive_payload_not_object")
    return payload, raw


def reddit_video_fields(post: dict) -> dict:
    for key in ("media", "secure_media"):
        block = post.get(key) or {}
        if not isinstance(block, dict):
            continue
        video = block.get("reddit_video") or {}
        if isinstance(video, dict) and video.get("fallback_url"):
            return video
    raise RedditVideoError("public_reddit_video_fields_absent")


def lookup_post(kind: str, value: str, proxy: str, timeout: int) -> tuple[dict, dict]:
    if kind == "post_id":
        api_url = ARCTIC_IDS + "?ids=" + quote(value)
        explanation = "posts_by_id"
    else:
        video_url = "https://v.redd.it/" + value
        api_url = ARCTIC_SEARCH + "?url=" + quote(video_url, safe="") + "&limit=10"
        explanation = "posts_search_by_video_url"
    payload, raw = fetch_json(api_url, proxy, timeout)
    rows = payload.get("data") or []
    if not isinstance(rows, list):
        raise RedditVideoError("archive_rows_unavailable")
    if kind == "post_id":
        matches = [row for row in rows if isinstance(row, dict) and row.get("id") == value]
    else:
        matches = [row for row in rows
                   if isinstance(row, dict)
                   and str(row.get("url") or "").split("?")[0] == "https://v.redd.it/" + value]
    usable = []
    for row in matches:
        try:
            reddit_video_fields(row)
        except RedditVideoError:
            continue
        usable.append(row)
    if not usable:
        raise RedditVideoError("no_archived_post_with_public_reddit_video")
    chosen = max(usable, key=lambda row: bool(row.get("is_video")))
    return chosen, {
        "lookup": explanation,
        "api_host": urlsplit(api_url).netloc,
        "api_path": urlsplit(api_url).path,
        "api_response_sha256": sha_bytes(raw),
        "candidate_count": len(rows),
        "matching_post_count": len(matches),
        "video_matching_post_count": len(usable),
    }


def audio_representations(manifest: bytes) -> list[dict]:
    root = ET.fromstring(manifest)
    found = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "Representation":
            continue
        if (element.get("width") or element.get("height")):
            continue
        base = None
        for child in element:
            if child.tag.rsplit("}", 1)[-1] == "BaseURL" and child.text:
                base = child.text.strip()
                break
        if not base:
            continue
        bandwidth = int(element.get("bandwidth") or 0)
        found.append({"bandwidth": bandwidth, "base_url": base,
                      "representation_id": element.get("id"),
                      "codecs": element.get("codecs")})
    return sorted(found, key=lambda row: row["bandwidth"], reverse=True)


def acquire_audio(dash_url: str, proxy: str, timeout: int) -> tuple[bytes, dict]:
    manifest, manifest_ct = fetch_bytes(dash_url, proxy, timeout, MAX_MANIFEST_BYTES,
                                        "application/dash+xml", "https://www.reddit.com/")
    reps = audio_representations(manifest)
    if not reps:
        raise RedditVideoError("dash_audio_representation_absent")
    chosen = reps[0]
    parsed_dash = urlsplit(dash_url)
    unsigned = urljoin(dash_url, chosen["base_url"])
    signed = unsigned + ("?" + parsed_dash.query if parsed_dash.query else "")
    attempts = []
    last_error = None
    for label, candidate in (("unsigned", unsigned), ("manifest_query", signed)):
        if candidate == unsigned and label == "manifest_query":
            continue
        try:
            raw, content_type = fetch_bytes(candidate, proxy, timeout,
                                            40 * 1024 * 1024, "video/mp4", "https://www.reddit.com/")
        except Exception as exc:
            last_error = type(exc).__name__
            attempts.append({"mode": label, "status": "error", "error": last_error})
            continue
        attempts.append({"mode": label, "status": "ok", "bytes": len(raw)})
        return raw, {
            "manifest_sha256": sha_bytes(manifest),
            "manifest_content_type": manifest_ct,
            "audio_representation_count": len(reps),
            "selected": {key: chosen[key] for key in ("bandwidth", "representation_id", "codecs")},
            "selected_base_path": urlsplit(unsigned).path,
            "attempts": attempts,
            "sha256": sha_bytes(raw),
            "content_type": content_type,
        }
    raise RedditVideoError("dash_audio_download_failed:" + str(last_error))


def run_reader(local_file: Path, output_dir: Path, proxy: str, frame_count: int,
               asr_seconds: int, label: str) -> dict:
    command = [
        sys.executable, str(READER),
        "--url", "https://local.invalid/" + label + ".mp4",
        "--local-file", str(local_file),
        "--output-dir", str(output_dir),
        "--proxy", proxy,
        "--frame-count", str(frame_count),
        "--asr-seconds", str(asr_seconds),
        "--max-duration-seconds", "180",
        "--timeout", "300",
    ]
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=420, env=env)
    (output_dir / "reader-stdout.txt").write_text(proc.stdout, encoding="utf-8", errors="replace")
    (output_dir / "reader-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    result_path = output_dir / "media-full-read-result.json"
    if proc.returncode != 0 or not result_path.is_file():
        raise RedditVideoError("media_reader_failed")
    return json.loads(result_path.read_text(encoding="utf-8"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Reddit post URL, v.redd.it URL, redd.it URL, or post id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--max-video-mb", type=int, default=120)
    parser.add_argument("--frame-count", type=int, default=9)
    parser.add_argument("--asr-seconds", type=int, default=60)
    args = parser.parse_args(argv)

    try:
        kind, value = parse_input(args.url)
    except RedditVideoError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2

    out = Path(args.output_dir).resolve()
    marker = out / "reddit-video-media-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=True)

    try:
        post, archive = lookup_post(kind, value, args.proxy, args.timeout)
        video = reddit_video_fields(post)
        (out / "arctic-post-redacted.json").write_text(
            json.dumps(sanitize_text(post), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        fallback = video["fallback_url"]
        video_raw, video_ct = fetch_bytes(fallback, args.proxy, args.timeout,
                                          args.max_video_mb * 1024 * 1024,
                                          "video/mp4", "https://www.reddit.com/")
        video_source = out / "video" / "source.mp4"
        video_source.parent.mkdir(parents=True, exist_ok=True)
        video_source.write_bytes(video_raw)
        video_read = run_reader(video_source, out / "video" / "read", args.proxy,
                                args.frame_count, 0, "reddit-video")

        audio = None
        if video.get("has_audio") and video.get("dash_url"):
            try:
                audio_raw, audio_meta = acquire_audio(video["dash_url"], args.proxy, args.timeout)
                audio_source = out / "audio" / "source.mp4"
                audio_source.parent.mkdir(parents=True, exist_ok=True)
                audio_source.write_bytes(audio_raw)
                audio_read = run_reader(audio_source, out / "audio" / "read", args.proxy,
                                        1, args.asr_seconds, "reddit-audio")
                audio = {
                    "source": {"file": str(audio_source.relative_to(out)).replace("\\", "/"),
                               "bytes": len(audio_raw), "sha256": sha_bytes(audio_raw)},
                    "acquisition": audio_meta,
                    "probe_streams": audio_read.get("probe", {}).get("streams", []),
                    "reader": {"file": "audio/read/media-full-read-result.json",
                               "sha256": sha_file(out / "audio" / "read" / "media-full-read-result.json")},
                    "audio": audio_read.get("audio"),
                }
            except RedditVideoError as exc:
                audio = {"status": "boundary", "error": str(exc)}
    except (RedditVideoError, OSError, ValueError, subprocess.SubprocessError, ET.ParseError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": type(exc).__name__ + ":" + str(exc)[:200]}, ensure_ascii=False))
        return 2

    visual_frame_rows = video_read.get("visual_review", {}).get("images", [])
    visual_frames = [{"file": row.get("file"), "sha256": row.get("sha256"),
                      "absolute_path": row.get("absolute_path"),
                      "markdown_image": row.get("markdown_image")}
                     for row in visual_frame_rows]
    result = {
        "schema": SCHEMA,
        "status": "acquired",
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "input_kind": kind,
        "input_value": value,
        "post": {key: post.get(key) for key in (
            "id", "title", "author", "subreddit", "subreddit_name_prefixed", "permalink",
            "created_utc", "score", "num_comments", "domain", "url", "post_hint")},
        "archive": archive,
        "media": {key: video.get(key) for key in (
            "duration", "width", "height", "has_audio", "bitrate_kbps", "transcoding_status")},
        "media_url_identity": {
            "fallback_host": urlsplit(fallback).netloc,
            "fallback_path": urlsplit(fallback).path,
            "fallback_url_sha256": sha_bytes(fallback.encode("utf-8")),
            "signed_values_stored": False,
        },
        "video": {
            "source": {"file": str(video_source.relative_to(out)).replace("\\", "/"),
                       "bytes": len(video_raw), "sha256": sha_bytes(video_raw),
                       "content_type": video_ct},
            "reader": {"file": "video/read/media-full-read-result.json",
                       "sha256": sha_file(out / "video" / "read" / "media-full-read-result.json")},
            "probe_streams": video_read.get("probe", {}).get("streams", []),
            "probe_format": video_read.get("probe", {}).get("format", {}),
            "frames": video_read.get("frames", []),
            "contact_sheet": video_read.get("contact_sheet"),
            "visual_review": visual_frames,
            "frame_ocr": video_read.get("frame_ocr", []),
        },
        "audio": audio,
        "semantic_review_required": True,
        "semantic_review_note": (
            "The model must view every visual_review image and read the audio transcript "
            "before stating what the video shows. OCR is supplementary only."
        ),
        "complete": False,
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "identity_rotated": False,
        "automatic_retries": False,
        "limitations": [
            "Arctic Shift is a public archive snapshot; its post metadata is not live Reddit state.",
            "One archived post and one media file are a bounded sample, never a full account or subreddit window.",
            "The fallback MP4 contains only the video stream; audio is acquired separately from the DASH manifest.",
            "Site-minted signed query values are redacted before any JSON receipt is written.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": "acquired", "post_id": post.get("id"),
        "video_bytes": len(video_raw), "video_sha256": sha_bytes(video_raw),
        "visual_review_images": len(visual_frames),
        "audio": (audio or {}).get("status", "acquired" if audio else "absent"),
        "complete": False,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

