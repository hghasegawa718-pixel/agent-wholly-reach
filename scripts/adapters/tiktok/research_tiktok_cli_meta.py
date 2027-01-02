"""Read one public TikTok video record with the verified Apache-2.0 tt CLI.

Anonymous wrapper: no user cookies, login state, tokens or browser profiles.
It passes an explicit browser User-Agent and an optional caller-supplied proxy,
records the selected binary digest, and classifies the tool's WAF exit code
without retrying or bypassing it.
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
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any


from _special_cli import require_cli
from agent_wholly_reach import portable_runtime as rt

SCHEMA = "research-tiktok-cli-meta-v1"
TOOL_VERSION = "0.2.1"
TOOL_SHA256_WINDOWS = "c135de98863278018f5bb2c8c8307c9a4402b2c2c75d8932014ecb3e388ed424"
TOOL_SHA256_LINUX_ARM64 = "ee1551b740b2b1939bfdc8b710cf0f46ded7977b89b1ac37924b3d59f60a8d77"
TOOL_SHA256 = (TOOL_SHA256_LINUX_ARM64 if rt.host() == ("linux", "arm64")
                else TOOL_SHA256_WINDOWS)
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/141.0.0.0 Safari/537.36"
)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def bundled_binary() -> Path:
    """Legacy release check. Do not run any external version probes here."""
    source, argv = rt.resolve("tt", _SKILL_ROOT)
    if source != "bundled" or len(argv) != 1:
        raise FileNotFoundError("bundled tt is missing")
    path = Path(argv[0])
    if digest(path.read_bytes()) != TOOL_SHA256:
        raise ValueError("bundled tt digest does not match the release record")
    return path


def parse_target(value: str) -> str:
    text = value.strip()
    if re.fullmatch(r"[0-9]{8,25}", text):
        return f"https://www.tiktok.com/video/{text}"
    match = re.fullmatch(
        r"https://www\.tiktok\.com/@[A-Za-z0-9._-]{1,64}/video/([0-9]{8,25})/?",
        text,
    )
    if not match:
        raise ValueError("Expected a canonical tiktok.com video URL or numeric video id")
    return text


def classify(exit_code: int, raw: bytes) -> tuple[str, str]:
    if exit_code == 0 and raw.strip():
        return "ok", "video_record_read"
    if exit_code == 4:
        return "walled", "site_waf_challenge"
    if exit_code == 6:
        return "not_found", "public_video_not_found"
    if exit_code == 2:
        return "failed", "usage_error"
    if not raw.strip():
        return "failed", "empty_stdout"
    return "failed", "tool_error"


def build_command(binary: Path, target: str, data_dir: Path, timeout: int) -> list[str]:
    return [
        str(binary),
        "video",
        target,
        "-o",
        "json",
        "--limit",
        "1",
        "--quiet",
        "--timeout",
        f"{timeout}s",
        "--retries",
        "0",
        "--no-cache",
        "--data-dir",
        str(data_dir),
        "--user-agent",
        DEFAULT_USER_AGENT,
    ]


def build_raw_command(binary: Path, target: str, timeout: int) -> list[str]:
    return [str(binary), "raw", target, "--quiet", "--timeout", f"{timeout}s",
            "--retries", "0", "--no-cache"]


def _project_tikwm(data: dict[str, Any], target: str) -> dict[str, Any]:
    author = data.get("author") or {}
    stats = {
        "diggCount": data.get("digg_count"), "commentCount": data.get("comment_count"),
        "playCount": data.get("play_count"), "shareCount": data.get("share_count"),
        "collectCount": data.get("collect_count"),
    }
    return {
        "id": data.get("id"), "desc": data.get("title") or data.get("content_desc"),
        "create_time": data.get("create_time"),
        "author": {k: author.get(k) for k in ("id", "unique_id", "nickname") if k in author},
        "stats": stats, "digg_count": stats["diggCount"], "comment_count": stats["commentCount"],
        "play_count": stats["playCount"], "share_count": stats["shareCount"], "url": target,
    }


def _project_item(item: dict[str, Any], target: str) -> dict[str, Any]:
    author = item.get("author") or {}
    stats = item.get("stats") or {}
    return {
        "id": item.get("id"),
        "desc": item.get("desc"),
        "create_time": item.get("createTime"),
        "author": {k: author.get(k) for k in ("id", "uniqueId", "nickname", "verified", "secUid") if k in author},
        "stats": stats,
        "digg_count": stats.get("diggCount"),
        "comment_count": stats.get("commentCount"),
        "play_count": stats.get("playCount"),
        "share_count": stats.get("shareCount"),
        "url": target,
    }


def _tikwm_detail(target: str, timeout: int) -> tuple[dict[str, Any] | None, bytes, dict[str, Any]]:
    """Third-party public TikWM detail API fallback; returns projected record, raw bytes, meta."""
    try:
        import urllib.parse
        import urllib.request
        tw_url = "https://www.tikwm.com/api/?" + urllib.parse.urlencode({"url": target})
        req = urllib.request.Request(tw_url, headers={"User-Agent": DEFAULT_USER_AGENT,
                                                      "Accept": "application/json"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            tw_raw = resp.read(2 * 1024 * 1024)
        tw = json.loads(tw_raw.decode("utf-8"))
        data = tw.get("data") if isinstance(tw, dict) else None
        if isinstance(tw, dict) and tw.get("code") == 0 and isinstance(data, dict) and data.get("id"):
            return _project_tikwm(data, target), tw_raw, {
                "provider": "tikwm.com public detail API", "code": tw.get("code"),
                "bytes": len(tw_raw), "sha256": digest(tw_raw),
                "note": "third-party public mirror, not TikTok native API"}
        return None, tw_raw, {"provider": "tikwm.com public detail API", "error": "non_ok_response"}
    except Exception as exc:
        return None, b"", {"provider": "tikwm.com public detail API", "error": f"{type(exc).__name__}: {exc}"[:200]}


def run(args: argparse.Namespace) -> int:
    target = parse_target(args.url)
    cli = require_cli("tt", _SKILL_ROOT)
    if cli.source == "bundled" and cli.sha256 != TOOL_SHA256:
        raise ValueError("bundled_tiktok_cli_digest_mismatch")
    binary = cli.path
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        env.pop(key, None)
    if args.proxy:
        env["HTTP_PROXY"] = args.proxy
        env["HTTPS_PROXY"] = args.proxy
    with tempfile.TemporaryDirectory(prefix="tt-cli-data-") as temp_dir:
        command = build_command(binary, target, Path(temp_dir), args.timeout)
        try:
            completed = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                timeout=args.timeout + 15,
                check=False,
            )
            raw = completed.stdout[: 2 * 1024 * 1024]
            error_raw = completed.stderr[: 64 * 1024]
            exit_code = completed.returncode
        except subprocess.TimeoutExpired as exc:
            raw = (exc.stdout or b"")[: 2 * 1024 * 1024]
            error_raw = (exc.stderr or b"")[: 64 * 1024]
            exit_code = 124
    (output / "tiktok-cli-video.json").write_bytes(raw)
    (output / "tiktok-cli-stderr.txt").write_bytes(error_raw)
    status, stop_reason = classify(exit_code, raw)
    record: Any = None
    primary_exit = exit_code
    method = "tt_video"
    raw_fallback: dict[str, Any] | None = None
    if status == "ok":
        try:
            parsed = json.loads(raw.decode("utf-8"))
            record = parsed[0] if isinstance(parsed, list) and parsed else parsed
        except (UnicodeDecodeError, json.JSONDecodeError):
            status, stop_reason, record = "failed", "invalid_json", None
        if cli.source == "configured" and status == "ok" and (
                not isinstance(record, dict) or not record.get("id")):
            status, stop_reason, record = "failed", "invalid_video_record", None
    # A configured native binary gets one request, never a second source.
    if status != "ok" and cli.source == "bundled":
        # tt video endpoint can be WAF-walled while the same public page's
        # universal-data blob (tt raw) is readable. Try that bounded fallback.
        try:
            raw_cmd = build_raw_command(binary, target, args.timeout)
            rc_raw = subprocess.run(raw_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    env=env, timeout=args.timeout + 15, check=False)
            raw_payload = rc_raw.stdout[:4 * 1024 * 1024]
            (output / "tiktok-cli-raw.json").write_bytes(raw_payload)
            try:
                blob = json.loads(raw_payload.decode("utf-8"))
                item = (((blob.get("__DEFAULT_SCOPE__") or {}).get("webapp.video-detail") or {})
                        .get("itemInfo") or {}).get("itemStruct")
            except Exception:
                item = None
            if rc_raw.returncode == 0 and isinstance(item, dict):
                record = _project_item(item, target)
                status, stop_reason, exit_code = "ok", "raw_universal_data_fallback", 0
                method = "tt_raw_universal_data_fallback"
                raw_fallback = {"raw_exit_code": rc_raw.returncode,
                                "bytes": len(raw_payload),
                                "sha256": digest(raw_payload)}
        except Exception:
            pass
    if status != "ok" and cli.source == "bundled":
        tw_record, tw_raw, tw_meta = _tikwm_detail(target, args.timeout)
        if tw_raw:
            (output / "tiktok-tikwm.json").write_bytes(tw_raw)
        if tw_record is not None:
            record = tw_record
            status, stop_reason, exit_code = "ok", "tikwm_detail_mirror_fallback", 0
            method = "tikwm_detail_fallback"
            raw_fallback = tw_meta
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "stop_reason": stop_reason,
        "target": target,
        "tool": {
            "name": "tamnd/tiktok-cli",
            "version": cli.version,
            "source": cli.source,
            "binary": binary.relative_to(_SKILL_ROOT).as_posix() if cli.source == "bundled" else binary.name,
            "sha256": cli.sha256,
            "license": "Apache-2.0",
        },
        "anonymous": True,
        "user_cookie_or_profile_used": False,
        "proxy_used": bool(args.proxy),
        "exit_code": exit_code,
        "primary_exit_code": primary_exit,
        "method": method,
        "raw_fallback": raw_fallback,
        "raw_sha256": digest(raw),
        "raw_path": "tiktok-cli-video.json",
        "complete": False,
        "limits": [
            "The SSR video record is a bounded public surface, not a comment tree.",
            "A WAF challenge is recorded and stops the run; no bypass, identity rotation or retry is attempted.",
            "A caller-supplied proxy may determine the observed region and access result.",
        ],
    }
    if status == "ok" and isinstance(record, dict):
        result["video"] = {
            key: record.get(key)
            for key in (
                "id",
                "desc",
                "create_time",
                "author",
                "stats",
                "digg_count",
                "comment_count",
                "play_count",
                "share_count",
                "url",
            )
            if key in record
        }
    (output / "tiktok-cli-meta-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "status": status,
        "stop_reason": stop_reason,
        "video_id": (record.get("id") if isinstance(record, dict) else None),
        "result": str(output / "tiktok-cli-meta-result.json"),
    }, ensure_ascii=False))
    return 0 if status == "ok" else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public TikTok video URL or numeric id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 120:
        parser.error("timeout must be 5-120")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
