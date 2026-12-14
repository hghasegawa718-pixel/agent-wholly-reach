"""Read public X surfaces with the bundled x-cli binary, anonymously.

Only tier 0 syndication/oEmbed and tier 1 site-minted guest GraphQL are
exposed. The adapter never imports session cookies, never invokes auth,
search, home, followers, following, bookmarks or any write command. A local
proxy, when supplied, is passed only through this process environment and is
not written to the receipt.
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
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCHEMA = "research-x-cli-v1"
ASSET_DIR = _SKILL_ROOT / "assets" / "x-cli"
MANIFEST = ASSET_DIR / "manifest.json"
BINARY = ASSET_DIR / "x.exe"
HANDLE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
POST_ID = re.compile(r"^[0-9]{1,25}$")
PROXY = re.compile(r"^https?://[^\s/:]+:\d+$")
MAX_STDOUT = 16 * 1024 * 1024
MAX_STDERR = 64 * 1024
MODES = {"timeline", "tweet", "user", "thread", "replies"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def clean_proxy(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not PROXY.fullmatch(value):
        raise ValueError("proxy_must_be_http_or_https_host_port_without_credentials")
    return value


def source_paths(row: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for source in row.get("sources") or []:
        if not isinstance(source, str):
            continue
        try:
            parts = urlsplit(source)
        except ValueError:
            continue
        if parts.scheme in ("http", "https") and parts.netloc and parts.path:
            value = parts.scheme + "://" + parts.netloc + parts.path
            if value not in out:
                out.append(value)
    return out


def sanitize(row: dict[str, Any]) -> dict[str, Any]:
    """Keep public record content; drop all site-issued token values."""
    keep = {
        "kind", "id", "uri", "url", "tier", "surfaces", "text", "created_at",
        "lang", "author", "reply_to", "reply_to_user", "metrics", "entities",
        "reason", "target", "code",
    }
    out = {key: row[key] for key in keep if key in row}
    paths = source_paths(row)
    if paths:
        out["source_paths"] = paths
    if isinstance(out.get("author"), dict):
        out["author"] = sanitize(out["author"])
    return out


def parse_jsonl(stdout: bytes) -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    unparsed = 0
    for raw in stdout.decode("utf-8", "replace").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        if not raw.startswith("{"):
            unparsed += 1
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            unparsed += 1
            continue
        if isinstance(value, dict):
            rows.append(sanitize(value))
    return rows, unparsed


def build_command(mode: str, target: str, limit: int, guest: bool,
                  timeout: int, data_dir: Path, binary: Path) -> list[str]:
    if mode not in MODES:
        raise ValueError("unsupported_x_cli_mode")
    command = [str(binary), mode, target]
    if guest:
        command.append("--guest")
    command.extend([
        "-o", "jsonl", "--quiet", "--no-cache", "--retries", "0",
        "--data-dir", str(data_dir), "--timeout", f"{timeout}s",
        "-n", str(limit),
    ])
    return command


def run(args: argparse.Namespace) -> int:
    if not BINARY.is_file() or not MANIFEST.is_file():
        raise ValueError("bundled_x_cli_missing")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    digest = sha256(BINARY.read_bytes())
    if digest != manifest.get("binary_sha256"):
        raise ValueError("bundled_x_cli_digest_mismatch")
    mode = args.mode
    if mode not in MODES:
        raise ValueError("unsupported_x_cli_mode")
    target = (args.handle if mode == "timeline" else args.post_id or "").strip()
    if not target:
        raise ValueError("target_required")
    if mode == "timeline" and not HANDLE.fullmatch(target.lstrip("@")):
        raise ValueError("x_handle_required")
    if mode != "timeline" and not POST_ID.fullmatch(target):
        raise ValueError("numeric_post_id_required")
    if mode == "timeline":
        target = target.lstrip("@")
    proxy = clean_proxy(args.proxy)
    output = Path(args.output_dir)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output_directory_not_empty")
    output.mkdir(parents=True, exist_ok=True)
    completed: subprocess.CompletedProcess[bytes] | None = None
    with tempfile.TemporaryDirectory(prefix="x-cli-data-") as temp:
        data_dir = Path(temp)
        command = build_command(mode, target, args.limit, args.guest,
                                args.timeout, data_dir, BINARY)
        env = os.environ.copy()
        env.pop("HTTP_PROXY", None); env.pop("HTTPS_PROXY", None)
        env.pop("http_proxy", None); env.pop("https_proxy", None)
        if proxy:
            env["HTTP_PROXY"] = proxy
            env["HTTPS_PROXY"] = proxy
        try:
            completed = subprocess.run(
                command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=args.timeout + 30, env=env, check=False,
            )
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or b"")[:MAX_STDOUT]
            stderr = (exc.stderr or b"")[:MAX_STDERR]
            completed = subprocess.CompletedProcess(command, 124, stdout, stderr)
            timed_out = True
        else:
            timed_out = False
    stdout = completed.stdout[:MAX_STDOUT]
    stderr = completed.stderr[:MAX_STDERR]
    rows, unparsed = parse_jsonl(stdout)
    unique: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(row.get("id") or row.get("target") or hashlib.sha256(
            json.dumps(row, sort_keys=True).encode()).hexdigest())
        unique.setdefault(key, row)
    result = {
        "schema": SCHEMA,
        "status": "ok" if completed.returncode == 0 and not timed_out else "failed",
        "retrieved_at": utc_now(),
        "tool": {"name": manifest["name"], "version": manifest["version"],
                 "commit": manifest["commit"], "sha256": digest,
                 "license": manifest["license"], "upstream": manifest["upstream"]},
        "request": {"mode": mode, "target": target, "guest": args.guest,
                    "limit": args.limit, "proxy_used": proxy is not None,
                    "tier_cap": 1 if args.guest else 0,
                    "credential": "none", "session_imported": False},
        "command": ["<temp-data-dir>" if part == str(data_dir) else part
                    for part in command],
        "execution": {"returncode": completed.returncode, "timed_out": timed_out,
                      "stdout_bytes": len(stdout), "stdout_sha256": sha256(stdout),
                      "stderr_bytes": len(stderr), "stderr_sha256": sha256(stderr)},
        "records": list(unique.values()),
        "record_count": len(unique),
        "unparsed_stdout_lines": unparsed,
        "completeness": {"complete": False,
                         "reason": "public bounded window; tool itself does not assert a complete tree"},
        "limitations": [
            "No user cookie, browser profile, login state or CAPTCHA bypass is read.",
            "Site-issued token query strings are removed; only scheme/host/path source references remain.",
            "Search, home timeline, followers/following, bookmarks and write commands are excluded.",
        ],
    }
    (output / "x-cli-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "x-cli-records.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in unique.values()),
        encoding="utf-8")
    print(json.dumps({key: result[key] for key in
                      ("schema", "status", "record_count", "execution")},
                     ensure_ascii=False))
    return 0 if result["status"] == "ok" else 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=sorted(MODES), required=True)
    parser.add_argument("--handle", help="public X handle for timeline mode")
    parser.add_argument("--post-id", help="numeric post id for tweet/user/thread/replies")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--guest", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if args.limit < 1 or args.limit > 3200 or args.timeout < 5 or args.timeout > 180:
        parser.error("limit must be 1..3200 and timeout 5..180")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)},
                         ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
