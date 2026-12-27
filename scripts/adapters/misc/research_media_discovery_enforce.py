"""Enforce mandatory media reading across social-platform receipts.

Scans bounded JSON receipts for public video page URLs, direct image/audio/
video/file URLs, deduplicates them, and runs research_media_full_read.py on
each candidate. Signed URLs containing token-like query parameters are skipped
without persisting their values. Every result stays complete=false because
semantic review belongs to the research agent.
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
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SCHEMA = "research-media-discovery-enforce-v1"
URL_RE = re.compile(r"https?://[^\s\"'<>\\]+")
SENSITIVE_KEYS = {
    "token", "xsec_token", "signature", "sign", "sig", "auth", "auth_key",
    "access_token", "refresh_token", "session", "cookie", "key", "credential",
    "secret", "password", "passwd", "nonce", "stamp", "salt",
}
VIDEO_HOSTS = {
    "youtube.com", "youtu.be", "bilibili.com", "tiktok.com", "douyin.com",
    "douyinvod.com", "kuaishou.com", "kwimgs.com", "v.qq.com",
    "finder.video.qq.com", "weixin.qq.com", "iqiyi.com", "youku.com",
    "x.com", "twitter.com", "twimg.com", "fxtwitter.com", "instagram.com",
    "facebook.com", "fbcdn.net", "reddit.com", "redd.it", "i.redd.it",
    "v.redd.it", "tikwm.com", "weibo.com", "weibo.cn", "sinaimg.cn",
    "xiaohongshu.com", "xhslink.com", "xhscdn.com", "zhihu.com",
    "zhimg.com", "tumblr.com", "tumblrusercontent.com", "bilivideo.com",
    "ytimg.com", "googlevideo.com", "vimeo.com", "kuaishoucdn.com",
    "xiaohongshu.com", "weibo.com", "sohu.com", "163.com", "mgtv.com",
}
DECLARED_MEDIA_KEYS = (
    "image", "video", "media", "cover", "thumbnail", "thumb", "avatar",
    "audio", "photo", "picture", "attachment", "file_url", "download_url",
    "stream", "poster", "embed_url", "preview_url", "original_url",
)
DECLARED_MEDIA_EXCLUDE = (
    "source_url", "browser_url", "page_url", "api_url", "permalink",
    "profile_url", "homepage", "canonical", "referer",
)

def host_matches(host: str) -> bool:
    host = host.lower().rstrip(".")
    return any(host == base or host.endswith("." + base) for base in VIDEO_HOSTS)
IMAGE_CDN_SUFFIXES = {"qpic.cn", "mmbiz.qpic.cn"}
DIRECT_EXTENSIONS = {
    ".mp4", ".webm", ".m4v", ".mov", ".mp3", ".wav", ".m4a", ".aac",
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp",
    ".pdf", ".zip", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def clean_url(value: str, declared_media: bool = False) -> tuple[str | None, str | None]:
    value = value.rstrip(".,);]}")
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return None, "bad_url"
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return None, "unsupported_scheme"
    query = []
    for key, _ in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
        if any(term in key.lower() for term in SENSITIVE_KEYS):
            return None, "signed_url_skipped"
        query.append((key, _))
    safe = urllib.parse.urlunsplit((
        parts.scheme, parts.netloc, parts.path,
        urllib.parse.urlencode(query, doseq=True), "",
    ))
    host = parts.netloc.lower().split(":")[0]
    suffix = Path(urllib.parse.unquote(parts.path)).suffix.lower()
    if suffix in DIRECT_EXTENSIONS:
        return safe, "direct_media"
    if any(host == s or host.endswith("." + s) for s in IMAGE_CDN_SUFFIXES):
        if any(key.lower() == "wx_fmt" for key, _ in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)):
            return safe, "direct_media"
    if declared_media:
        return safe, "declared_media"
    if host_matches(host):
        return safe, "video_page"
    return None, "not_media"


def walk_strings(value: Any, key: str = ""):
    if isinstance(value, str):
        yield value, key
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from walk_strings(name, "")
            yield from walk_strings(item, str(name))
    elif isinstance(value, list):
        for item in value:
            yield from walk_strings(item, key)

def is_declared_media_key(key: str) -> bool:
    lower = key.lower()
    if any(term in lower for term in DECLARED_MEDIA_EXCLUDE):
        return False
    return any(term in lower for term in DECLARED_MEDIA_KEYS)


TEXT_SUFFIXES = {".json", ".xml", ".html", ".htm", ".txt", ".md"}


def discover(receipts_dir: Path, max_files: int) -> tuple[list[dict[str, Any]], dict[str, int]]:
    found: dict[str, dict[str, Any]] = {}
    counted = {"files_scanned": 0, "files_skipped": 0, "string_urls": 0,
               "signed_skipped": 0}
    for path in sorted(receipts_dir.rglob("*")):
        if counted["files_scanned"] >= max_files:
            break
        if (not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES
                or path.stat().st_size > 5_000_000):
            counted["files_skipped"] += 1
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix.lower() == ".json":
            try:
                strings = list(walk_strings(json.loads(text)))
            except Exception:
                counted["files_skipped"] += 1
                continue
        else:
            strings = [(text, "")]
        counted["files_scanned"] += 1
        for value, context_key in strings:
            for match in URL_RE.findall(value):
                counted["string_urls"] += 1
                safe, kind = clean_url(match, declared_media=is_declared_media_key(context_key))
                if kind == "signed_url_skipped":
                    counted["signed_skipped"] += 1
                    continue
                if safe is None or safe in found:
                    continue
                found[safe] = {"url": safe, "kind": kind,
                               "source_receipt": path.relative_to(receipts_dir).as_posix()}
    return list(found.values()), counted


def run(args: argparse.Namespace) -> int:
    receipts = Path(args.receipts_dir).resolve()
    out = Path(args.output_dir).resolve()
    marker = out / "media-discovery-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    candidates, scan = discover(receipts, args.max_files)
    priority = {"direct_media": 0, "declared_media": 1, "video_page": 2}
    candidates.sort(key=lambda row: priority.get(row["kind"], 3))
    processed: list[dict[str, Any]] = []
    for index, row in enumerate(candidates[:args.max_items]):
        stem = f"media-{index:02d}"
        target = out / stem
        target.mkdir(exist_ok=True)
        (target / "request.json").write_text(
            json.dumps({"url": row["url"], "kind": row["kind"]}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        command = [
            sys.executable, str(_ROOT / "runtime" / "research_media_full_read.py"),
            "--url", row["url"], "--output-dir", str(target),
            "--proxy", args.proxy, "--max-filesize-mb", str(args.max_media_mb),
            "--max-duration-seconds", str(args.max_seconds),
            "--frame-count", str(args.frame_count), "--asr-seconds", str(args.asr_seconds),
            "--timeout", str(args.timeout),
        ]
        try:
            proc = subprocess.run(command, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=args.timeout + 90)
            stdout, stderr, exit_code = proc.stdout, proc.stderr, proc.returncode
        except Exception as exc:
            stdout, stderr, exit_code = "", type(exc).__name__, None
        (target / "stdout.txt").write_text(stdout, encoding="utf-8")
        (target / "stderr.txt").write_text(stderr[:20000], encoding="utf-8")
        result_file = target / "media-full-read-result.json"
        result_sha = sha(result_file) if result_file.is_file() else None
        try:
            summary = json.loads(stdout) if stdout.strip() else None
        except Exception:
            summary = None
        processed.append({
            **row, "output_dir": stem, "exit_code": exit_code,
            "result_file": result_file.name if result_sha else None,
            "result_sha256": result_sha, "summary": summary,
            "media_acquired": bool(result_sha and summary and summary.get("ok")),
        })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "receipts_dir": str(receipts), "scan": scan,
        "discovered_count": len(candidates), "processed_count": len(processed),
        "candidates": candidates, "processed": processed,
        "semantic_review_required": True, "visual_review_required": True,
        "complete": False,
        "cookies_read": False, "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "Only public URLs already present in saved receipts are considered; no new search is performed.",
            "Signed or token-bearing URLs are skipped and their values are never persisted.",
            "Max-items, size and duration bounds keep the run finite; skipped items stay explicit.",
            "Frames, audio, subtitles and files require agent semantic review; no full-coverage claim is made.",
            "Declared media URLs without file extensions are accepted only from media-named JSON fields; page URLs stay excluded.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "discovered": len(candidates),
                      "processed": len(processed),
                      "acquired": sum(1 for row in processed if row["media_acquired"]),
                      "complete": False}, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--max-files", type=int, default=500)
    parser.add_argument("--max-items", type=int, default=24)
    parser.add_argument("--max-media-mb", type=int, default=100)
    parser.add_argument("--max-seconds", type=int, default=600)
    parser.add_argument("--frame-count", type=int, default=4)
    parser.add_argument("--asr-seconds", type=int, default=60)
    parser.add_argument("--timeout", type=int, default=300)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())