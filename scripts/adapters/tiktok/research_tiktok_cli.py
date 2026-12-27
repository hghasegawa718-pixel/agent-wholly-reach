"""Read public TikTok metadata with the bundled tiktok-cli binary, anonymously.

Only documented read commands are exposed. The adapter never imports user
cookies, browser profiles or login state. Signed CDN URLs and any site-issued
token query strings are reduced to scheme://host/path before writing receipts.
API-plane commands may be walled by TikTok's WAF; that is recorded verbatim as
a bounded outcome, never retried or reported as an empty result.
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
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCHEMA = "research-tiktok-cli-v1"
ASSET_DIR = _SKILL_ROOT / "assets" / "tiktok-cli"
_BINARY_CANDIDATES = [
    ASSET_DIR / "tt.exe",
    _SKILL_ROOT / "assets" / "tiktok-cli-0.2.1" / "tt.exe",
    _SKILL_ROOT.parent / "deep-research-loop" / "assets" / "tiktok-cli" / "tt.exe",
    _SKILL_ROOT.parent / "deep-research-loop" / "assets" / "tiktok-cli-0.2.1" / "tt.exe",
    Path.home() / ".codex" / "skills" / "deep-research-loop" / "assets" / "tiktok-cli" / "tt.exe",
    Path.home() / ".codex" / "skills" / "deep-research-loop" / "assets" / "tiktok-cli-0.2.1" / "tt.exe",
]
BINARY = next((p for p in _BINARY_CANDIDATES if p.is_file() and (p.parent / "manifest.json").is_file()), ASSET_DIR / "tt.exe")
MANIFEST = BINARY.parent / "manifest.json"
MODES = {"video", "raw", "user", "posts", "comments", "replies", "search",
         "users", "hashtag", "sound", "trending", "discover"}
ID_RE = re.compile(r"^[A-Za-z0-9_@\-]{1,120}$")
PROXY_RE = re.compile(r"^https?://[^\s/:]+:\d+$")
URL_RE = re.compile(r"https?://[^\s\"']+")
MAX_STDOUT = 16 * 1024 * 1024
MAX_STDERR = 64 * 1024
WAF_MARKERS = ("WAF challenge", "residential session", "INVALID_UPSTREAM_RESPONSE")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def strip_query(text: str) -> str:
    """Keep a public resource path; discard signatures and guest tokens."""
    def repl(match: re.Match[str]) -> str:
        raw = match.group(0)
        try:
            parts = urlsplit(raw)
        except ValueError:
            return "<redacted-url>"
        if parts.scheme in ("http", "https") and parts.netloc:
            return parts.scheme + "://" + parts.netloc + parts.path
        return "<redacted-url>"
    return URL_RE.sub(repl, text)


def sanitize(value: Any, depth: int = 0) -> Any:
    if depth > 12:
        return "<depth-limit>"
    if isinstance(value, str):
        return strip_query(value)
    if isinstance(value, list):
        return [sanitize(item, depth + 1) for item in value[:5000]]
    if isinstance(value, dict):
        return {str(key): sanitize(item, depth + 1)
                for key, item in value.items()
                if str(key).lower() not in ("cookie", "ms token", "msToken",
                                            "visitor cookie", "authorization")}
    return value


def parse_records(stdout: bytes) -> tuple[list[Any], int]:
    rows: list[Any] = []
    unparsed = 0
    text = stdout.decode("utf-8", "replace")
    stripped = text.strip()
    parsed_whole = False
    if stripped.startswith(("[", "{")):
        try:
            value = json.loads(stripped)
        except json.JSONDecodeError:
            pass
        else:
            rows = value if isinstance(value, list) else [value]
            parsed_whole = True
    if not parsed_whole:
        for line in stripped.splitlines():
            line = line.strip()
            if not line:
                continue
            if not line.startswith("{"):
                unparsed += 1
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                unparsed += 1
                continue
            rows.append(value)
    return [sanitize(row) for row in rows], unparsed


def build_command(mode: str, target: str | None, limit: int,
                  timeout: int, data_dir: Path) -> list[str]:
    if mode not in MODES:
        raise ValueError("unsupported_tiktok_cli_mode")
    command = [str(BINARY), mode]
    if target:
        command.append(target)
    command.extend(["-o", "jsonl", "--quiet", "--no-cache", "--retries", "0",
                    "--data-dir", str(data_dir), "--timeout", f"{timeout}s",
                    "-n", str(limit)])
    return command


def run(args: argparse.Namespace) -> int:
    if not BINARY.is_file() or not MANIFEST.is_file():
        raise ValueError("bundled_tiktok_cli_missing")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    digest = sha256(BINARY.read_bytes())
    if digest != manifest["binary_sha256"]:
        raise ValueError("bundled_tiktok_cli_digest_mismatch")
    if args.mode not in MODES:
        raise ValueError("unsupported_tiktok_cli_mode")
    target = (args.target or "").strip() or None
    id_only_modes = {"video", "raw", "comments", "replies"}
    if target and args.mode in id_only_modes and not ID_RE.fullmatch(target):
        raise ValueError("invalid_target")
    if target and args.mode not in id_only_modes and len(target) > 200:
        raise ValueError("invalid_target")
    if args.mode in ("video", "raw", "comments", "replies") and not target:
        raise ValueError("target_required")
    if args.proxy and not PROXY_RE.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_or_https_host_port_without_credentials")
    output = Path(args.output_dir)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output_directory_not_empty")
    output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="tt-cli-data-") as temp:
        data_dir = Path(temp)
        command = build_command(args.mode, target, args.limit, args.timeout, data_dir)
        env = os.environ.copy()
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
                    "ALL_PROXY", "all_proxy"):
            env.pop(key, None)
        if args.proxy:
            env["HTTP_PROXY"] = args.proxy
            env["HTTPS_PROXY"] = args.proxy
        timed_out = False
        try:
            completed = subprocess.run(
                command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=env, timeout=args.timeout + 30, check=False)
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or b"")[:MAX_STDOUT]
            stderr = (exc.stderr or b"")[:MAX_STDERR]
            completed = subprocess.CompletedProcess(command, 124, stdout, stderr)
            timed_out = True
        else:
            stdout = completed.stdout[:MAX_STDOUT]
            stderr = completed.stderr[:MAX_STDERR]

    text_err = stderr.decode("utf-8", "replace")
    walled = any(marker.lower() in text_err.lower() for marker in WAF_MARKERS)
    rows, unparsed = parse_records(stdout)
    status = "ok" if completed.returncode == 0 and not timed_out else (
        "walled" if walled else "failed")
    result = {
        "schema": SCHEMA,
        "status": status,
        "retrieved_at": utc_now(),
        "tool": {"name": manifest["name"], "version": manifest["version"],
                 "commit": manifest["commit"], "sha256": digest,
                 "license": manifest["license"], "upstream": manifest["upstream"]},
        "request": {"mode": args.mode, "target": target, "limit": args.limit,
                    "proxy_used": args.proxy is not None,
                    "credential": "none", "session_imported": False},
        "command": ["<temp-data-dir>" if part == str(data_dir) else part
                    for part in command],
        "execution": {"returncode": completed.returncode, "timed_out": timed_out,
                      "stdout_bytes": len(stdout), "stdout_sha256": sha256(stdout),
                      "stderr_bytes": len(stderr), "stderr_sha256": sha256(stderr),
                      "stderr_category": ("waf_challenge" if walled else
                                          "timeout" if timed_out else
                                          "process_error" if completed.returncode else "none")},
        "records": rows,
        "record_count": len(rows),
        "unparsed_stdout_lines": unparsed,
        "completeness": {"complete": False,
                         "reason": "public SSR/API window; no complete tree is claimed"},
        "limitations": [
            "No user cookie, browser profile, login state or CAPTCHA bypass is read.",
            "Signed CDN URLs and token query strings are removed before writing receipts.",
            "A WAF challenge is recorded as walled; no retry, identity change or login is attempted.",
            "API-plane commands commonly fail from datacenter exits; SSR video/raw modes remain usable.",
        ],
    }
    (output / "tiktok-cli-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "tiktok-cli-records.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("schema", "status", "record_count", "execution")},
                     ensure_ascii=False))
    return 0 if status == "ok" else 4


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=sorted(MODES), required=True)
    parser.add_argument("--target", help="video id/URL, handle, query or sound id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 5000 or not 10 <= args.timeout <= 180:
        parser.error("limit must be 1..5000 and timeout 10..180")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)},
                         ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())