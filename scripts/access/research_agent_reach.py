"""Run one bounded read-only Agent Reach action and preserve its receipt."""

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
import shutil
import subprocess
import time


SCHEMA = "research-agent-reach-v1"
ACTION_MAP = {
    "web": {"search", "read"},
    "twitter": {"search", "profile", "tweets", "thread"},
    "reddit": {"search", "read", "subreddit"},
    "xiaohongshu": {"search", "read", "comments"},
    "instagram": {"search", "profile", "posts"},
    "facebook": {"search", "profile"},
}
LIMIT_ACTIONS = {
    ("web", "search"),
    ("twitter", "search"), ("twitter", "tweets"),
    ("reddit", "search"), ("reddit", "subreddit"),
    ("xiaohongshu", "search"), ("xiaohongshu", "comments"),
    ("instagram", "search"), ("instagram", "posts"),
    ("facebook", "search"),
}
PUBLIC_WEB_ACTIONS = {
    ("twitter", "search"),
    ("reddit", "search"), ("reddit", "read"),
    ("xiaohongshu", "search"), ("xiaohongshu", "read"),
    ("facebook", "search"),
}
LOGIN_MARKERS = (
    "no ct0 cookie",
    "not logged into",
    "login wall",
    "requires login",
    "make sure you are logged in",
    "please sign in",
)
CAPTCHA_MARKERS = (
    "captcha",
    "验证码",
    "安全验证",
    "environment risk",
    "account_risk",
)
RATE_MARKERS = (
    "http 429",
    "too many requests",
    "rate limit",
    "rate_limited",
)
URL_PATTERN = re.compile(r"https?://[^\s'\"<>]+")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize_url_text(value):
    if not isinstance(value, str):
        return value

    def replace(match):
        raw = match.group(0)
        trailing = ""
        while raw and raw[-1] in ".,;:)]}":
            trailing = raw[-1] + trailing
            raw = raw[:-1]
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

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
        safe_keys = set()
        if hostname in {"x.com", "twitter.com"} or hostname.endswith(
                (".x.com", ".twitter.com")):
            safe_keys = {"s", "t"}
        elif hostname in {"reddit.com"} or hostname.endswith(".reddit.com"):
            safe_keys = {"sort", "t"}
        elif hostname in {"xiaohongshu.com"} or hostname.endswith(
                ".xiaohongshu.com"):
            safe_keys = {"xsec_token"}
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        kept = [row for row in pairs if row[0] in safe_keys]
        query = (
            urlencode(kept)
            if kept and len(kept) == len(pairs)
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


def normalize_error(value):
    error = value.get("error")
    if not isinstance(error, dict):
        return None
    code = str(error.get("code") or "UNKNOWN")
    message = sanitize_url_text(str(error.get("message") or ""))
    hint = sanitize_url_text(str(error.get("hint") or ""))
    low = f"{code} {message}".casefold()
    if any(marker in low for marker in LOGIN_MARKERS):
        code = "NEED_LOGIN"
    elif any(marker in low for marker in CAPTCHA_MARKERS):
        code = "PLATFORM_BLOCKED"
    elif any(marker in low for marker in RATE_MARKERS):
        code = "RATE_LIMITED"
    return {
        "code": code,
        "message": message,
        "hint": hint or None,
        "requires_user_login": code == "NEED_LOGIN",
    }


def bounded_text(value, limit=120_000):
    value = value or ""
    return value if len(value) <= limit else value[:limit] + "\n[truncated]"


def resolve_executable(value):
    candidate = Path(value)
    if candidate.is_file():
        return str(candidate.resolve())
    found = shutil.which(value)
    if not found:
        raise ValueError("agent_reach_command_not_found")
    return found


def resolve_agent_reach(explicit=None):
    if explicit:
        return resolve_executable(explicit), "explicit"
    try:
        from research_agent_reach_setup import runtime_command

        bundled = runtime_command()
        if bundled.is_file():
            return str(bundled.resolve()), "bundled_private_runtime"
    except (ImportError, OSError, ValueError):
        pass
    return resolve_executable("agent-reach"), "global_fallback"


def runtime_environment():
    try:
        from research_agent_reach_setup import runtime_environment as build_env

        env = build_env()
    except (ImportError, OSError, ValueError):
        env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    return env


def build_command(args):
    executable, _ = resolve_agent_reach(args.agent_reach)
    command = [
        executable,
        args.platform,
        args.action,
        args.input,
    ]
    if (args.platform, args.action) in LIMIT_ACTIONS:
        command += ["--limit", str(args.limit)]
    if args.backend:
        command += ["--backend", args.backend]
    command += ["--timeout", str(args.timeout)]
    return command


def run_command(command, timeout):
    started = time.monotonic()
    env = runtime_environment()
    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout + 20,
            check=False,
            env=env,
        )
        return {
            "returncode": completed.returncode,
            "stdout": bounded_text(completed.stdout),
            "stderr": bounded_text(completed.stderr),
            "timed_out": False,
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "returncode": None,
            "stdout": bounded_text(
                exc.stdout.decode("utf-8", "replace")
                if isinstance(exc.stdout, bytes) else exc.stdout
            ),
            "stderr": bounded_text(
                exc.stderr.decode("utf-8", "replace")
                if isinstance(exc.stderr, bytes) else exc.stderr
            ),
            "timed_out": True,
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }


def parse_envelope(result):
    stdout = (result.get("stdout") or "").strip()
    if not stdout:
        return None
    try:
        value = json.loads(stdout)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", required=True, choices=sorted(ACTION_MAP))
    parser.add_argument("--action", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument(
        "--backend", choices=["opencli", "public-web", "exa", "jina"]
    )
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--agent-reach")
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)

    if args.action not in ACTION_MAP[args.platform]:
        parser.error(f"unsupported action for {args.platform}: {args.action}")
    if not args.input.strip():
        parser.error("--input must not be empty")
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    if args.backend == "public-web" and (
            args.platform, args.action) not in PUBLIC_WEB_ACTIONS:
        parser.error("public-web is not declared for this platform/action")
    if args.backend in {"exa", "jina"} and args.platform != "web":
        parser.error("exa/jina backends are available only for the web channel")
    if not 1 <= args.timeout <= 600:
        parser.error("--timeout must be between 1 and 600")

    output = Path(args.output_dir).resolve()
    marker = output / "agent-reach-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)

    try:
        command = build_command(args)
        _, command_source = resolve_agent_reach(args.agent_reach)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2

    command_result = run_command(command, args.timeout)
    envelope = parse_envelope(command_result)
    if envelope is None and command_result["timed_out"]:
        normalized_error = {
            "code": "TIMEOUT",
            "message": f"Agent Reach did not finish within {args.timeout} seconds",
            "hint": "Inspect the saved command receipt and retry only after changing the route.",
            "requires_user_login": False,
        }
    elif envelope is None:
        normalized_error = {
            "code": "UPSTREAM_BROKEN",
            "message": bounded_text(command_result.get("stderr") or "invalid Agent Reach JSON"),
            "hint": None,
            "requires_user_login": False,
        }
    else:
        normalized_error = normalize_error(envelope)

    ok = bool(envelope and envelope.get("ok"))
    items = envelope.get("items", []) if envelope else []
    attempts = (envelope.get("meta") or {}).get("attempts", []) if envelope else []
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "platform": args.platform,
        "action": args.action,
        "input": args.input,
        "limit": args.limit,
        "backend_requested": args.backend,
        "status": "ok" if ok else (
            "login_required" if normalized_error
            and normalized_error["code"] == "NEED_LOGIN"
            else "failed"
        ),
        "error": normalized_error,
        "items": items,
        "attempts": attempts,
        "access": envelope.get("access") if envelope else None,
        "command": {
            "argv": command,
            "source": command_source,
            "returncode": command_result["returncode"],
            "timed_out": command_result["timed_out"],
            "elapsed_seconds": command_result["elapsed_seconds"],
            "stdout": bounded_text(command_result["stdout"]),
            "stderr": bounded_text(command_result["stderr"]),
        },
        "automatic_retries": False,
        "limitations": [
            "A search result is discovery; it does not establish full post, comment or reply coverage.",
            "Login-required and platform-blocked states must be handled in the normal browser session.",
            "Agent Reach is read-only here; no posting, commenting, liking or messaging is exposed.",
        ],
    }
    raw_path = output / "agent-reach-envelope.json"
    raw_path.write_text(
        json.dumps(envelope, ensure_ascii=False, indent=2) + "\n"
        if envelope is not None else "",
        encoding="utf-8",
    )
    result["files"] = [{
        "relative_path": raw_path.name,
        "bytes": raw_path.stat().st_size,
        "sha256": file_sha256(raw_path),
    }]
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if ok else (3 if result["status"] == "login_required" else 2)


if __name__ == "__main__":
    raise SystemExit(main())
