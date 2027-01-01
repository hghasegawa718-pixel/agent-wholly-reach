"""Search or download YouTube/Bilibili videos and read public TikTok/Instagram/Douyin
post metadata with yt-dlp as a bounded fallback. Public Facebook video,
reel and watch URLs are accepted as a bounded media-read route.

This helper performs public retrieval only. It never installs yt-dlp, never follows
a playlist, and never reads browser cookies unless the caller explicitly selects
that option. Raw media, subtitles, info JSON and a digest report stay in one output
directory for later research review.
"""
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
if str(_SKILL_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt
import _paths



import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit


SCHEMA = "research-video-ytdlp-v1"
SCRIPT_DIR = Path(__file__).resolve().parent
MEDIA_EXTENSIONS = {
    ".mp4", ".mkv", ".webm", ".flv", ".mov", ".m4a", ".mp3", ".opus",
    ".aac", ".wav",
}
SUBTITLE_EXTENSIONS = {".vtt", ".srt", ".ttml", ".json3", ".ass"}
ALLOWED_HOSTS = {
    "youtube": {"youtube.com", "youtu.be", "youtube-nocookie.com"},
    "bilibili": {"bilibili.com", "b23.tv", "bili2233.cn"},
    "tiktok": {"tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
    "douyin": {"douyin.com", "iesdouyin.com", "v.douyin.com"},
    "instagram": {"instagram.com", "instagr.am"},
    "facebook": {"facebook.com", "fb.watch"},
}
PROXY_SCHEMES = {"http", "https", "socks4", "socks4a", "socks5", "socks5h"}
URL_PATTERN = re.compile(r"https?://[^\s'\"<>]+")
SENSITIVE_INFO_KEYS = {
    "access_token", "authorization", "cookie", "cookies", "signature",
    "token",
}


class VideoFallbackError(ValueError):
    pass


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def bounded_text(value, limit=24000):
    value = value or ""
    return value if len(value) <= limit else value[:limit] + "\n[truncated]"


def sanitize_url_text(value):
    """Remove credentials, query strings and fragments from logged URLs."""
    if not isinstance(value, str):
        return value

    def replace(match):
        raw = match.group(0)
        trailing = ""
        while raw and raw[-1] in ".,;:)]}":
            trailing = raw[-1] + trailing
            raw = raw[:-1]
        try:
            parsed = urlsplit(raw)
            port = parsed.port
        except ValueError:
            return match.group(0)
        hostname = parsed.hostname
        if not hostname:
            return match.group(0)
        host = f"[{hostname}]" if ":" in hostname else hostname
        netloc = host + (f":{port}" if port is not None else "")
        safe_query_keys = set()
        if hostname in ALLOWED_HOSTS["youtube"] or any(
                hostname.endswith("." + allowed)
                for allowed in ALLOWED_HOSTS["youtube"]):
            safe_query_keys = {"v", "t"}
        elif hostname in ALLOWED_HOSTS["bilibili"] or any(
                hostname.endswith("." + allowed)
                for allowed in ALLOWED_HOSTS["bilibili"]):
            safe_query_keys = {"p"}
        query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
        safe_pairs = [row for row in query_pairs if row[0] in safe_query_keys]
        query = (
            urlencode(safe_pairs)
            if safe_pairs and len(safe_pairs) == len(query_pairs)
            else ("[redacted]" if parsed.query else "")
        )
        clean = urlunsplit((
            parsed.scheme.lower(),
            netloc,
            parsed.path,
            query,
            "[redacted]" if parsed.fragment else "",
        ))
        return clean + trailing

    return URL_PATTERN.sub(replace, value)


def sanitize_info_value(value, key=None):
    if key is not None and str(key).casefold() in SENSITIVE_INFO_KEYS:
        return "[redacted]"
    if isinstance(value, str):
        return sanitize_url_text(value)
    if isinstance(value, list):
        return [sanitize_info_value(row) for row in value]
    if isinstance(value, dict):
        return {
            item_key: sanitize_info_value(item_value, item_key)
            for item_key, item_value in value.items()
        }
    return value


def sanitize_info_file(path):
    try:
        info = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return False
    sanitized = sanitize_info_value(info)
    if sanitized == info:
        return False
    path.write_text(
        json.dumps(sanitized, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return True


def canonical_video_url(value):
    value = value.strip()
    if re.fullmatch(r"BV[0-9A-Za-z]{10}", value):
        return "https://www.bilibili.com/video/" + value
    if "://" not in value:
        raise VideoFallbackError("video_url_requires_https")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise VideoFallbackError("credential_free_https_video_url_required")
    host = (parsed.hostname or "").lower().rstrip(".")
    platform = next((
        name for name, hosts in ALLOWED_HOSTS.items()
        if any(host == value or host.endswith("." + value) for value in hosts)
    ), None)
    if platform is None:
        raise VideoFallbackError("supported_video_platform_url_required")
    if platform == "youtube":
        video_id = None
        if host == "youtu.be":
            video_id = parsed.path.strip("/").split("/")[0]
        elif parsed.path in ("/watch", "/watch/"):
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith(("/shorts/", "/live/")):
            video_id = parsed.path.split("/")[2]
        if not video_id or not re.fullmatch(r"[0-9A-Za-z_-]{6,20}", video_id):
            raise VideoFallbackError("canonical_youtube_video_id_required")
        return "https://www.youtube.com/watch?v=" + video_id
    if platform == "bilibili" and host in {"b23.tv", "bili2233.cn"}:
        if not parsed.path.strip("/"):
            raise VideoFallbackError("bilibili_short_link_missing_path")
        return urlunsplit(("https", host, parsed.path, "", ""))
    if platform == "bilibili":
        match = re.search(r"/video/(BV[0-9A-Za-z]{10}|av[0-9]+)", parsed.path)
        if not match:
            raise VideoFallbackError("canonical_bilibili_video_path_required")
        return "https://www.bilibili.com/video/" + match.group(1)
    if platform == "tiktok":
        if host in {"vm.tiktok.com", "vt.tiktok.com"}:
            if not parsed.path.strip("/"):
                raise VideoFallbackError("tiktok_short_link_missing_path")
            return urlunsplit(("https", host, parsed.path, "", ""))
        match = re.fullmatch(r"/@([^/]+)/video/([0-9]{8,})/?", parsed.path)
        if not match:
            raise VideoFallbackError("canonical_tiktok_video_path_required")
        return f"https://www.tiktok.com/@{match.group(1)}/video/{match.group(2)}"
    if platform == "instagram":
        match = re.fullmatch(r"/(p|reel|tv)/([A-Za-z0-9_-]{5,})/?", parsed.path)
        if not match:
            raise VideoFallbackError("canonical_instagram_post_path_required")
        return f"https://www.instagram.com/{match.group(1)}/{match.group(2)}/"
    if platform == "facebook":
        match = re.fullmatch(r"/reel/([0-9]{6,})/?", parsed.path)
        if match:
            return "https://www.facebook.com/reel/" + match.group(1) + "/"
        if parsed.path in ("/watch", "/watch/"):
            video_id = parse_qs(parsed.query).get("v", [None])[0]
            if video_id and re.fullmatch(r"[0-9]{6,}", video_id):
                return "https://www.facebook.com/watch/?v=" + video_id
            raise VideoFallbackError("canonical_facebook_video_id_required")
        if host == "fb.watch":
            if not parsed.path.strip("/"):
                raise VideoFallbackError("facebook_short_link_missing_path")
            return urlunsplit(("https", host, parsed.path, "", ""))
        match = re.fullmatch(r"/[^/]+/(?:posts|videos)/(?:[^/]+/)*([0-9]{6,})/?", parsed.path)
        if match:
            return urlunsplit(("https", "www.facebook.com", parsed.path, "", ""))
        raise VideoFallbackError("canonical_facebook_video_path_required")
    if host in {"v.douyin.com", "iesdouyin.com"}:
        if not parsed.path.strip("/"):
            raise VideoFallbackError("douyin_short_link_missing_path")
        return urlunsplit(("https", host, parsed.path, "", ""))
    match = re.search(r"/video/([0-9]{8,})", parsed.path)
    if not match:
        raise VideoFallbackError("canonical_douyin_video_path_required")
    return "https://www.douyin.com/video/" + match.group(1)


def platform_for_video_url(value):
    host = (urlsplit(value).hostname or "").lower().rstrip(".")
    return next((
        name for name, hosts in ALLOWED_HOSTS.items()
        if any(host == candidate or host.endswith("." + candidate)
               for candidate in hosts)
    ), None)


def canonical_search_candidate_url(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if value.startswith("BV") or value.startswith("av"):
        value = "https://www.bilibili.com/video/" + value
    elif value.startswith("//"):
        value = "https:" + value
    elif value.startswith("http://"):
        value = "https://" + value[len("http://"):]
    try:
        return canonical_video_url(value)
    except VideoFallbackError:
        return sanitize_url_text(value)


def canonical_proxy_url(value):
    if not value:
        return None
    value = value.strip()
    parsed = urlsplit(value)
    scheme = parsed.scheme.lower()
    if scheme not in PROXY_SCHEMES:
        raise VideoFallbackError("proxy_scheme_must_be_http_https_or_socks")
    if not parsed.hostname or parsed.username or parsed.password:
        raise VideoFallbackError("credential_free_proxy_url_required")
    if parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise VideoFallbackError("proxy_url_must_not_include_path_query_or_fragment")
    try:
        parsed.port
    except ValueError as exc:
        raise VideoFallbackError("invalid_proxy_port") from exc
    return urlunsplit((scheme, parsed.netloc, "", "", ""))


def executable_path(value):
    if not value:
        raise VideoFallbackError("yt_dlp_executable_not_found")
    candidate = Path(value).expanduser()
    found = candidate if candidate.is_file() else shutil.which(str(candidate))
    if not found or not Path(found).is_file() or Path(found).suffix.lower() in {".cmd", ".bat"}:
        raise VideoFallbackError("yt_dlp_executable_not_found")
    return str(Path(found).resolve())


def default_ytdlp_executable():
    """Return a verified standalone path for legacy callers, or empty when unavailable."""
    argv = runtime_tool_command("yt-dlp")
    if len(argv) == 1:
        return argv[0]
    return ""


def runtime_environment():
    try:
        from research_agent_reach_setup import runtime_environment as build_env

        return build_env()
    except (ImportError, OSError, ValueError):
        return dict(os.environ)


def executable_command(value):
    # Explicit user paths remain supported, including .py scripts.
    path = executable_path(value)
    return [sys.executable, path] if path.lower().endswith('.py') else [path]


def runtime_tool_command(name, explicit=None):
    if rt.restricted():
        return []
    if explicit and explicit != name:
        try:
            command = executable_command(explicit)
        except VideoFallbackError:
            if name == "ffprobe":
                return []
            raise
        # An explicit alias must not bypass manifest checks for a managed asset.
        if Path(command[-1]).parent == (_SKILL_ROOT / "assets/runtime-tools").resolve():
            argv = rt.resolve(name, _SKILL_ROOT)[1]
            if not argv or Path(argv[-1]).resolve() != Path(command[-1]):
                return []
            return argv
        return command
    return rt.resolve(name, _SKILL_ROOT)[1]


def bounded_command(executable, arguments, timeout):
    started = time.monotonic()
    if rt.restricted():
        raise VideoFallbackError("runtime_restricted")
    if not executable:
        raise VideoFallbackError("yt_dlp_runtime_unavailable")
    executable = list(executable) if isinstance(executable, (list, tuple)) else [executable]
    try:
        result = subprocess.run(
            [*executable, *arguments],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=runtime_environment(),
        )
        return {
            "returncode": result.returncode,
            "stdout": bounded_text(sanitize_url_text(result.stdout)),
            "stderr": bounded_text(sanitize_url_text(result.stderr)),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "returncode": None,
            "timeout": True,
            "stdout": bounded_text(
                sanitize_url_text(
                    exc.stdout.decode("utf-8", "replace")
                    if isinstance(exc.stdout, bytes) else exc.stdout
                )
            ),
            "stderr": bounded_text(
                sanitize_url_text(
                    exc.stderr.decode("utf-8", "replace")
                    if isinstance(exc.stderr, bytes) else exc.stderr
                )
            ),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }


def common_args(cookies_browser, socket_timeout, proxy=None, no_playlist=True):
    arguments = [
        "--ignore-config",
        "--no-cache-dir",
        "--no-warnings",
        "--no-progress",
        "--newline",
        "--socket-timeout", str(socket_timeout),
        "--retries", "2",
        "--fragment-retries", "2",
    ]
    if no_playlist:
        arguments.append("--no-playlist")
    if proxy:
        arguments += ["--proxy", proxy]
    if cookies_browser:
        arguments += ["--cookies-from-browser", cookies_browser]
    return arguments


def failure_category(command):
    text = ((command.get("stderr") or "") + "\n" + (command.get("stdout") or "")).lower()
    if command.get("timeout"):
        return "timeout"
    if "proxyerror" in text or "unable to connect to proxy" in text:
        return "proxy_connection_failed"
    if any(token in text for token in (
        "timed out", "timeout", "temporary failure in name resolution",
        "name or service not known", "nodename nor servname provided",
        "connection refused", "network is unreachable",
        "connection reset by peer",
    )):
        return "network_unreachable_or_timeout"
    if "429" in text or ("rate" in text and "limit" in text):
        return "rate_limited"
    if "http error 412" in text or "precondition failed" in text:
        return "access_challenge_or_anti_bot"
    if "unexpected response from webpage request" in text:
        return "access_challenge_or_anti_bot"
    if any(token in text for token in (
        "sign in", "login required", "private video", "members-only",
        "authentication required", "this video is private",
        "fresh cookies", "cookies are needed", "cookies (not necessarily logged in)",
    )):
        return "login_or_access_required"
    if any(token in text for token in (
        "http error 401", "http error 403", "access denied",
        "not available in your country", "geo restricted",
    )):
        return "access_denied_or_region_limited"
    if "unsupported url" in text:
        return "unsupported_url"
    if command.get("returncode") == 0:
        return None
    return "ytdlp_failed"


def info_summary(info):
    if not isinstance(info, dict):
        return None
    fields = (
        "id", "title", "description", "uploader", "channel", "upload_date",
        "release_date", "timestamp", "duration", "webpage_url", "extractor",
        "extractor_key", "view_count", "like_count", "comment_count",
        "live_status", "availability", "age_limit",
    )
    summary = {key: info.get(key) for key in fields if key in info}
    if isinstance(summary.get("description"), str):
        summary["description"] = bounded_text(summary["description"], 6000)
    chapters = info.get("chapters")
    if isinstance(chapters, list):
        summary["chapters"] = [
            {key: row.get(key) for key in ("start_time", "end_time", "title")}
            for row in chapters[:200] if isinstance(row, dict)
        ]
    comments = info.get("comments")
    if isinstance(comments, list):
        summary["comments"] = [
            {
                key: row.get(key)
                for key in (
                    "id", "parent", "text", "like_count", "author", "author_id",
                    "author_is_uploader", "timestamp", "_time_text", "is_pinned",
                )
                if key in row
            }
            for row in comments[:1000] if isinstance(row, dict)
        ]
    return summary


def load_info_files(directory):
    results = []
    for path in sorted(directory.glob("*.info.json")):
        sanitize_info_file(path)
        try:
            info = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        results.append({
            "path": str(path),
            "sha256": sha256_file(path),
            "summary": info_summary(info),
        })
    return results


def probe_media(ffprobe, path):
    if not ffprobe:
        return {"available": False, "reason": "ffprobe_not_found"}
    command = bounded_command(
        ffprobe,
        [
            "-v", "error",
            "-show_entries",
            "format=duration,size,format_name:stream=index,codec_type,codec_name,width,height,r_frame_rate",
            "-of", "json",
            str(path),
        ],
        timeout=60,
    )
    if command.get("returncode") != 0:
        return {"available": False, "command": command}
    try:
        value = json.loads(command["stdout"])
    except json.JSONDecodeError:
        return {"available": False, "reason": "ffprobe_invalid_json", "command": command}
    return {"available": True, **value}


def file_inventory(directory):
    rows = []
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.name == "ytdlp-result.json":
            continue
        relative = path.relative_to(directory).as_posix()
        rows.append({
            "relative_path": relative,
            "path": str(path),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "kind": (
                "metadata" if path.name.endswith(".info.json") else
                "subtitle" if path.suffix.lower() in SUBTITLE_EXTENSIONS else
                "media" if path.suffix.lower() in MEDIA_EXTENSIONS else
                "auxiliary"
            ),
        })
    return rows


def search_candidates(executable, platform, query, limit, cookies_browser,
                      socket_timeout, timeout, proxy=None):
    selector = (
        f"ytsearch{limit}:{query}" if platform == "youtube"
        else f"bilisearch{limit}:{query}"
    )
    command = bounded_command(
        executable,
        [
            *common_args(cookies_browser, socket_timeout, proxy=proxy,
                         no_playlist=False),
            "--flat-playlist",
            "--skip-download",
            "--dump-single-json",
            selector,
        ],
        timeout,
    )
    payload = None
    if command.get("stdout"):
        try:
            payload = json.loads(command["stdout"])
        except json.JSONDecodeError:
            pass
    entries = payload.get("entries", []) if isinstance(payload, dict) else []
    candidates = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        url = entry.get("webpage_url") or entry.get("url")
        if isinstance(url, str) and url.startswith(("BV", "av")):
            url = "https://www.bilibili.com/video/" + url
        candidates.append({
            "id": entry.get("id"),
            "title": entry.get("title"),
            "uploader": entry.get("uploader") or entry.get("channel"),
            "duration": entry.get("duration"),
            "url": canonical_search_candidate_url(url),
        })
    return candidates, command


def video_format_selector(quality, has_ffmpeg=True):
    if quality == "best":
        return "bv*+ba/b" if has_ffmpeg else "b"
    bound = int(quality)
    if has_ffmpeg:
        return (
            f"bv*[height<={bound}][width<={bound}]+ba/"
            f"b[height<={bound}][width<={bound}]/"
            f"bv*[width<={bound}]+ba/b[width<={bound}]/"
            f"bv*[height<={bound}]+ba/b[height<={bound}]/b"
        )
    return f"b[height<={bound}][width<={bound}]/b[width<={bound}]/b[height<={bound}]/b"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--url")
    parser.add_argument("--search-query")
    parser.add_argument("--platform",
                        choices=("youtube", "bilibili", "tiktok", "instagram", "douyin", "facebook"))
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--mode",
                        choices=("auto", "video", "audio", "metadata", "comments"),
                        default="auto")
    parser.add_argument("--comment-limit", type=int, default=50,
                        help="Total comment cap; with reply options it is the tuple's first value")
    parser.add_argument("--comment-parent-limit", type=int, default=0,
                        help="Maximum top-level comments (yt-dlp max_comments tuple)")
    parser.add_argument("--comment-reply-limit", type=int, default=0,
                        help="Maximum replies across all threads")
    parser.add_argument("--comment-replies-per-thread", type=int, default=0,
                        help="Maximum replies kept per top-level comment")
    parser.add_argument("--comment-reply-depth", type=int, default=0,
                        help="Maximum nested reply depth (yt-dlp max_comment_depth)")
    parser.add_argument("--quality", choices=("360", "480", "720", "1080", "best"),
                        default="720")
    parser.add_argument("--max-filesize", default="500M")
    parser.add_argument("--max-duration-seconds", type=int, default=14400)
    parser.add_argument("--section-start")
    parser.add_argument("--section-end")
    parser.add_argument("--cookies-browser",
                        help="Explicit yt-dlp browser source; never enabled by default")
    parser.add_argument(
        "--proxy",
        help="Explicit credential-free HTTP(S)/SOCKS proxy URL; never inferred from the host",
    )
    parser.add_argument("--yt-dlp", default=None)
    parser.add_argument("--ffprobe", default=None)
    parser.add_argument("--socket-timeout", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)

    try:
        if bool(args.url) == bool(args.search_query):
            raise VideoFallbackError("exactly_one_of_url_or_search_query_required")
        if args.search_query and not args.platform:
            raise VideoFallbackError("search_platform_required")
        if args.search_query and args.platform not in ("youtube", "bilibili"):
            raise VideoFallbackError(
                "search_supported_only_for_youtube_and_bilibili")
        if not 1 <= args.limit <= 10:
            raise VideoFallbackError("search_limit_must_be_1_to_10")
        if args.max_duration_seconds <= 0 or args.timeout <= 0:
            raise VideoFallbackError("positive_duration_and_timeout_required")
        if not re.fullmatch(r"[1-9][0-9]*[KMG]?", args.max_filesize):
            raise VideoFallbackError("max_filesize_requires_positive_size")
        if not 1 <= args.comment_limit <= 10000:
            raise VideoFallbackError("comment_limit_must_be_1_to_10000")
        if args.mode == "comments" and args.search_query:
            raise VideoFallbackError("comments_mode_requires_one_video_url")
        reply_options = (
            args.comment_parent_limit, args.comment_reply_limit,
            args.comment_replies_per_thread, args.comment_reply_depth,
        )
        if any(value < 0 or value > 1000 for value in reply_options):
            raise VideoFallbackError("comment_reply_limits_must_be_0_to_1000")
        if any(reply_options) and not args.comment_parent_limit:
            raise VideoFallbackError("comment_parent_limit_required_for_reply_limits")
        if args.comment_reply_depth > 10:
            raise VideoFallbackError("comment_reply_depth_must_be_0_to_10")
        output = Path(args.output_dir).resolve()
        if output.is_symlink() or (output.exists() and not output.is_dir()):
            raise VideoFallbackError("unsafe_output_directory")
        marker = output / "ytdlp-result.json"
        if marker.exists() and not args.reuse_existing:
            raise VideoFallbackError("output_directory_already_consumed")
        output.mkdir(parents=True, exist_ok=True)
        if rt.restricted():
            raise VideoFallbackError("runtime_restricted")
        executable = runtime_tool_command("yt-dlp", args.yt_dlp)
        if not executable:
            raise VideoFallbackError("yt_dlp_runtime_unavailable")
        proxy = canonical_proxy_url(args.proxy)
        ffprobe = runtime_tool_command("ffprobe", args.ffprobe)
        ffmpeg = runtime_tool_command("ffmpeg")
        common = common_args(args.cookies_browser, args.socket_timeout, proxy=proxy)
        command_rows = []
        candidates = []
        video_url = None

        if args.search_query:
            candidates, command = search_candidates(
                executable, args.platform, args.search_query, args.limit,
                args.cookies_browser, args.socket_timeout, args.timeout,
                proxy=proxy,
            )
            command_rows.append({"stage": "search", **command})
            status = "searched" if command.get("returncode") == 0 else "search_failed"
        else:
            video_url = canonical_video_url(args.url)
            # Carousel posts (Instagram/XHS) expose the full body in the top-level
            # playlist entry and children may have no video/duration. Keep playlist
            # structure and metafiles for metadata reads so the body info is saved.
            metadata_read = args.mode in {"metadata", "comments"}
            download_common = common_args(
                args.cookies_browser, args.socket_timeout, proxy=proxy,
                no_playlist=not metadata_read,
            )
            if ffmpeg and not metadata_read:
                # The managed FFmpeg directory need not be on the inherited PATH.
                download_common += ["--ffmpeg-location", ffmpeg[0]]
            download_args = [
                *download_common,
                "--ignore-errors",
                "--write-info-json",
                *([] if metadata_read else ["--no-write-playlist-metafiles"]),
                "--no-mtime",
                "--max-filesize", args.max_filesize,
                # Duration filtering is for downloads; metadata/comments reads
                # must keep carousel children that have no duration field.
                *([] if args.mode in {"metadata", "comments"} else
                  ["--match-filter", f"duration <= {args.max_duration_seconds}"]),
                "--paths", str(output),
                "--output", "%(id)s.%(ext)s",
            ]
            if args.mode not in {"metadata", "comments"}:
                download_args += [
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs", "zh-Hans.*,zh-CN,zh,en.*",
                    "--sub-format", "vtt/srt/best",
                ]
            if args.section_start or args.section_end:
                if not (args.section_start and args.section_end):
                    raise VideoFallbackError("both_section_start_and_end_required")
                if not ffmpeg:
                    raise VideoFallbackError("ffmpeg_required_for_bounded_section")
                download_args += [
                    "--download-sections",
                    f"*{args.section_start}-{args.section_end}",
                ]
            if args.mode in {"metadata", "comments"}:
                download_args.append("--skip-download")
            else:
                if args.mode == "audio":
                    format_selector = "bestaudio/best"
                else:
                    format_selector = video_format_selector(
                        args.quality, has_ffmpeg=bool(ffmpeg)
                    )
                download_args += ["--format", format_selector]
            if args.mode == "comments":
                comment_platform = platform_for_video_url(video_url)
                if comment_platform not in ("youtube", "instagram"):
                    raise VideoFallbackError(
                        "comments_mode_supports_youtube_and_instagram_only"
                    )
                if comment_platform == "instagram":
                    # yt-dlp's Instagram extractor only accepts the `app_id`
                    # extractor argument; `instagram:comments=N` is a YouTube
                    # argument and has no effect here. The public extractor
                    # returns a bounded comment sample from embedded page data
                    # (typically 12) and does not expose a nested reply tree.
                    # Instagram's own GraphQL answers logged-out comment queries
                    # with code 1675002 Unauthorized logged out query.
                    download_args += [
                        "--write-comments",
                        "--no-warnings",
                    ]
                    download_args.append(video_url)
                    command = bounded_command(executable, download_args, args.timeout)
                    command_rows.append({"stage": "download", **command})
                    ig_info = load_info_files(output)
                    ig_comments = sum(
                        len(row["summary"].get("comments") or [])
                        for row in ig_info if row.get("summary")
                    )
                    files = file_inventory(output)
                    media = [f for f in files if f["kind"] == "media"]
                    status = "comments" if ig_comments else "failed"
                    terminal = command_rows[-1] if command_rows else {}
                    category = None if ig_comments else "no_comments_returned"
                    result = {
                        "schema": SCHEMA,
                        "retrieved_at_epoch": __import__("time").time(),
                        "operation": "download",
                        "platform": "instagram",
                        "video_url": video_url,
                        "mode": "comments",
                        "status": status,
                        "failure_category": category,
                        "candidates": [],
                        "info": ig_info,
                        "files": files,
                        "media_probes": {},
                        "commands": command_rows,
                        "comment_plan": {"total": args.comment_limit, "bounded_tree": False},
                        "cookie_browser": args.cookies_browser,
                        "proxy": proxy,
                        "info_json_sanitized": True,
                        "automatic_retries": {"network": 2},
                        "limitations": [
                            "Instagram comments are a bounded public sample from embedded page data; a nested reply tree is not exposed. The site GraphQL rejects logged-out comment queries with code 1675002.",
                            "No cookies, tokens or browser profile are read.",
                        ],
                    }
                    (output / "ytdlp-result.json").write_text(
                        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    print(json.dumps(result, ensure_ascii=True))
                    return 0 if ig_comments else 2
                comment_args = "youtube:comment_sort=top;"
                if any(reply_options):
                    comment_args += (
                        f"max_comments={args.comment_limit},"
                        f"{args.comment_parent_limit},"
                        f"{args.comment_reply_limit or 0},"
                        f"{args.comment_replies_per_thread or 0}"
                    )
                    if args.comment_reply_depth:
                        comment_args += (
                            f";max_comment_depth={args.comment_reply_depth}"
                        )
                else:
                    comment_args += f"max_comments={args.comment_limit}"
                download_args += [
                    "--write-comments",
                    "--no-warnings",
                    "--extractor-args",
                    comment_args,
                ]
            download_args.append(video_url)
            command = bounded_command(executable, download_args, args.timeout)
            command_rows.append({"stage": "download", **command})
            progressive_used = False
            if not args.section_start and args.mode not in {"metadata", "comments"} and command.get("returncode") != 0:
                if not any(p.suffix.lower() in MEDIA_EXTENSIONS for p in output.iterdir()
                           if p.is_file()):
                    progressive = [
                        *common,
                        "--write-info-json",
                        "--no-write-playlist-metafiles",
                        "--no-mtime",
                        "--max-filesize", args.max_filesize,
                        "--paths", str(output),
                        "--output", "%(id)s.%(ext)s",
                        "--format", video_format_selector(
                            args.quality, has_ffmpeg=False
                        ),
                        video_url,
                    ]
                    progressive_used = True
                    command_rows.append({
                        "stage": "progressive_fallback",
                        **bounded_command(executable, progressive, args.timeout),
                    })
            files = file_inventory(output)
            media = [row for row in files if row["kind"] == "media"]
            info_files = load_info_files(output)
            comment_rows = sum(
                len(row["summary"].get("comments", []))
                for row in info_files
                if row.get("summary")
            )
            status = (
                "downloaded" if media else
                "comments" if args.mode == "comments" and comment_rows else
                "metadata_only" if args.mode == "metadata" and files else
                "partial_files" if files else "failed"
            )

        files = file_inventory(output)
        media_rows = [row for row in files if row["kind"] == "media"]
        probes = {row["relative_path"]: probe_media(ffprobe, Path(row["path"]))
                  for row in media_rows}
        terminal = command_rows[-1] if command_rows else {}
        category = failure_category(terminal)
        info_files = load_info_files(output)
        # A metadata read can still succeed even when yt-dlp exits non-zero for
        # one carousel child with no video format, as long as info JSON landed.
        if args.mode in {"metadata", "comments"} and info_files:
            category = None
        if category is None and status == "failed":
            category = "no_usable_media_or_metadata_returned"
        result = {
            "schema": SCHEMA,
            "retrieved_at_epoch": time.time(),
            "operation": "search" if args.search_query else "download",
            "platform": (
                args.platform if args.search_query
                else platform_for_video_url(video_url or "")
            ),
            "query": args.search_query,
            "video_url": video_url,
            "mode": None if args.search_query else args.mode,
            "status": status,
            "failure_category": category,
            "candidates": candidates,
            "info": load_info_files(output),
            "files": files,
            "media_probes": probes,
            "commands": command_rows,
            "comment_plan": {
                "total": args.comment_limit,
                "parents": args.comment_parent_limit or None,
                "replies": args.comment_reply_limit or None,
                "replies_per_thread": args.comment_replies_per_thread or None,
                "depth": args.comment_reply_depth or None,
                "bounded_tree": any(reply_options),
            } if args.mode == "comments" else None,
            "cookie_browser": args.cookies_browser,
            "proxy": proxy,
            "info_json_sanitized": True,
            "automatic_retries": {
                "network": 2,
                "progressive_format_fallback": (
                    progressive_used if args.search_query is None else False
                ),
            },
            "limitations": [
                "Metadata, captions and media availability depend on the public page and current service behavior.",
                "A downloaded video still requires semantic review; file acquisition is not content understanding.",
                "Playlists are disabled and the size/duration bounds are enforced by yt-dlp.",
                "Comment mode retains a bounded yt-dlp sample with declared top sorting; it is not a complete comment tree.",
                "Reply limits follow yt-dlp's total,parents,replies,replies_per_thread tuple and optional max_comment_depth; defaults preserve the earlier total-only behavior.",
            ],
        }
        (output / "ytdlp-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result, ensure_ascii=True))
        usable = status in {
            "comments", "downloaded", "metadata_only", "searched", "partial_files",
        }
        return 0 if usable else 2
    except (OSError, ValueError, VideoFallbackError) as exc:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
