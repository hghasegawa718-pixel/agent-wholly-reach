"""Read one public TikTok video record with the bundled Apache-2.0 tt CLI.

Anonymous wrapper: no user cookies, login state, tokens or browser profiles.
It passes an explicit browser User-Agent and an optional caller-supplied proxy,
records the bundled binary digest, and classifies the tool's WAF exit code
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


SCHEMA = "research-tiktok-cli-meta-v1"
TOOL_VERSION = "0.2.1"
TOOL_SHA256 = "c135de98863278018f5bb2c8c8307c9a4402b2c2c75d8932014ecb3e388ed424"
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
    root = _SKILL_ROOT / "assets"
    candidates = [
        root / "tiktok-cli" / "tt.exe",
        root / "tiktok-cli-0.2.1" / "tt.exe",
    ]
    path = next((c for c in candidates if c.is_file()), None)
    if path is None:
        raise FileNotFoundError("bundled tt.exe is missing")
    if digest(path.read_bytes()) != TOOL_SHA256:
        raise ValueError("bundled tt.exe digest does not match the release record")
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


def run(args: argparse.Namespace) -> int:
    target = parse_target(args.url)
    binary = bundled_binary()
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
    if status == "ok":
        try:
            parsed = json.loads(raw.decode("utf-8"))
            record = parsed[0] if isinstance(parsed, list) and parsed else parsed
        except (UnicodeDecodeError, json.JSONDecodeError):
            status, stop_reason, record = "failed", "invalid_json", None
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": status,
        "stop_reason": stop_reason,
        "target": target,
        "tool": {
            "name": "tamnd/tiktok-cli",
            "version": TOOL_VERSION,
            "binary": "assets/tiktok-cli-0.2.1/tt.exe",
            "sha256": TOOL_SHA256,
            "license": "Apache-2.0",
        },
        "anonymous": True,
        "user_cookie_or_profile_used": False,
        "proxy_used": bool(args.proxy),
        "exit_code": exit_code,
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
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
