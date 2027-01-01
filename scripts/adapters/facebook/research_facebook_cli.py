"""Read public Facebook posts, comments and reactions with the verified fb CLI.

The fb 0.3.0 binary reads Relay data that facebook.com ships to a signed-out
browser. This adapter pins tier 0, uses a fresh per-run data directory, makes
no login or cookie access, and preserves the raw JSON of each command. Every
result is bounded and marked incomplete when only the first comment page was
available.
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
from pathlib import Path
import re
import subprocess
from typing import Any
from urllib.parse import urlsplit

from _special_cli import require_cli

SCHEMA = "research-facebook-cli-v1"
ASSET = _SKILL_ROOT / "assets/facebook-cli/fb.exe"  # bundled asset location, never a PATH fallback
FACEBOOK_HOSTS = {"www.facebook.com", "facebook.com", "m.facebook.com", "mbasic.facebook.com"}
PROXY = re.compile(r"^https?://[^\s/]+:\d+$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def validate_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or (parsed.hostname or "").casefold() not in FACEBOOK_HOSTS:
        raise ValueError("public_https_facebook_url_required")
    if parsed.username or parsed.password:
        raise ValueError("url_userinfo_forbidden")
    return parsed.geturl()


def invoke(exe: Path, command: str, url: str, output: Path, data_dir: Path,
           proxy: str | None, limit: int, timeout: int) -> dict[str, Any]:
    args = [str(exe), command, url, "--tier", "0", "--output", "json",
            "--no-cache", "--quiet", "--retries", "0", "--timeout", f"{timeout}s",
            "--data-dir", str(data_dir)]
    if command == "comments":
        args += ["-n", str(limit)]
    if proxy:
        args += ["--proxy", proxy]
    process = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8",
                             errors="replace", check=False, timeout=timeout + 30)
    raw_path = output / f"fb-{command}.json"
    raw_path.write_text(process.stdout, encoding="utf-8")
    (output / f"fb-{command}.stderr.txt").write_text(process.stderr, encoding="utf-8")
    parsed = None
    error = None
    if process.returncode != 0:
        error = {"code": "CLI_FAILED", "returncode": process.returncode,
                 "stderr_tail": process.stderr[-500:]}
    else:
        try:
            parsed = json.loads(process.stdout)
        except (ValueError, TypeError):
            error = {"code": "INVALID_JSON"}
    return {
        "command": command, "args": args[1:], "returncode": process.returncode,
        "parsed": parsed, "error": error,
        "file": {"relative_path": raw_path.name,
                 "bytes": raw_path.stat().st_size, "sha256": sha256(raw_path.read_bytes())},
    }


def first(records: Any) -> dict[str, Any]:
    if isinstance(records, list) and records and isinstance(records[0], dict):
        return records[0]
    return {}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--limit", type=int, default=30, help="Maximum top-level comments")
    parser.add_argument("--proxy", help="Optional http(s)://host:port proxy")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 200 or not 10 <= args.timeout <= 180:
        parser.error("limit 1-200 and timeout 10-180 required")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        parser.error("proxy must be http(s)://host:port")
    output = Path(args.output_dir).resolve()
    marker = output / "facebook-cli-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    try:
        url = validate_url(args.url)
        cli = require_cli("fb", _SKILL_ROOT)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)}, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    data_dir = output / "fb-data"
    data_dir.mkdir(exist_ok=True)
    receipts = []
    try:
        for command in ("post", "comments", "reactions"):
            receipts.append(invoke(cli.path, command, url, output, data_dir,
                                   args.proxy, args.limit, args.timeout))
            if cli.source == "configured" and receipts[-1]["error"]:
                break
    except (OSError, subprocess.TimeoutExpired) as exc:
        result = {"schema": SCHEMA, "status": "failed", "url": url,
                  "error": {"code": type(exc).__name__}, "retrieved_at": utc_now(),
                  "automatic_retries": 0, "cookies_read": False,
                  "commands": receipts}
        marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True))
        return 2
    post = first(receipts[0]["parsed"])
    groups = {r["command"]: r["parsed"] for r in receipts if isinstance(r["parsed"], list)}
    comments = groups.get("comments", [])
    reactions = groups.get("reactions", [])
    counts = post.get("counts") or {}
    errors = [{"command": row["command"], **row["error"]} for row in receipts if row["error"]]
    post_record = {
        "id": post.get("id"), "url": post.get("url") or url,
        "author": post.get("author"), "created_at": post.get("created_at"),
        "text": (post.get("message") or {}).get("text"),
        "counts": counts, "attachments": post.get("attachments") or [],
        "missed": post.get("missed") or [],
    }
    comment_rows = [{
        "id": row.get("id"), "author": row.get("author"),
        "text": (row.get("body") or {}).get("text"),
        "created_at": row.get("created_at"), "counts": row.get("counts") or {},
        "reply_count": row.get("replies"), "url": row.get("url"),
    } for row in comments if isinstance(row, dict)]
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "url": url,
        "status": "ok" if post_record["id"] and not errors else "failed",
        "tool": {"name": f"{cli.source}-facebook-cli-{cli.version}", "read_only": True,
                 "source": cli.source, "version": cli.version,
                 "tier": 0, "binary_sha256": cli.sha256},
        "authentication": "none", "cookies_read": False,
        "data_directory": "per_run_local", "proxy_used": bool(args.proxy),
        "post": post_record, "comments": comment_rows,
        "comments_returned": len(comment_rows),
        "reactions": reactions,
        "total_comment_hint": counts.get("comments"),
        "complete": False,
        "error": errors or None,
        "automatic_retries": 0,
        "commands": [{key: value for key, value in row.items() if key != "parsed"}
                     for row in receipts],
        "limitations": [
            "Tier 0 reads only the first public comment page; a public total is a hint, not a full tree.",
            "Reply counts are reported but the signed-out surface does not expose complete nested reply bodies.",
            "No Facebook login, browser profile, c-user token or xs token is read or stored.",
            "CLI flags are pinned to tier 0, no cache, zero retries and a fresh per-run data directory.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "comments": result["comments_returned"],
                      "reactions": len(reactions),
                      "total_hint": result["total_comment_hint"],
                      "error": result["error"]}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
