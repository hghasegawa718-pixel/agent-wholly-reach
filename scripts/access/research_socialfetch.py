"""Thin adapter over the MIT-licensed, dependency-free socialfetch CLI.

socialfetch reads public social data without accounts or credentials. This
adapter bundles the upstream single-file CLI under assets/socialfetch-upstream
and exposes a bounded, auditable call: it passes only a public URL or handle,
records stdout/stderr, exit code and SHA-256, and never reads user cookies,
tokens or browser profiles. All results remain bounded samples.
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
from pathlib import Path
from typing import Any

SCHEMA = "research-socialfetch-v1"
HERE = Path(__file__).resolve().parent
CLI = _SKILL_ROOT / "assets" / "socialfetch-upstream" / "socialfetch"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")


def run_cli(target: list[str], python: str, timeout: int,
            proxy: str | None = None) -> dict[str, Any]:
    if not CLI.is_file():
        return {"ok": False, "error": "bundled_cli_missing"}
    if proxy and not PROXY.fullmatch(proxy):
        raise ValueError("proxy_must_be_http_host_port_without_credentials")
    cmd = [python, str(CLI), "--json", "--timeout", str(timeout), *target]
    child_env = os.environ.copy()
    # Windows console defaults to GBK here; upstream emits UTF-8 JSON containing
    # non-GBK characters (e.g. emoji), so force UTF-8 for the child process.
    child_env["PYTHONIOENCODING"] = "utf-8"
    if proxy:
        child_env["HTTP_PROXY"] = proxy
        child_env["HTTPS_PROXY"] = proxy
    process = subprocess.run(cmd, capture_output=True, timeout=timeout + 20,
                             check=False, env=child_env)
    out = process.stdout.decode("utf-8", "replace")
    err = process.stderr.decode("utf-8", "replace")
    try:
        payload: Any = json.loads(out)
    except json.JSONDecodeError:
        payload = None
    return {
        "ok": process.returncode == 0 and isinstance(payload, dict) and bool(payload.get("ok")),
        "exit_code": process.returncode,
        "payload": payload,
        "stdout_sha256": hashlib.sha256(process.stdout).hexdigest(),
        "stderr_tail": err[-500:],
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = run_cli(args.target, args.python, args.timeout, args.proxy)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "status": "ok" if got["ok"] else "failed",
        "target": args.target,
        "cli_sha256": hashlib.sha256(CLI.read_bytes()).hexdigest() if CLI.is_file() else None,
        "authentication": "none", "cookies_read": False, "proxy": args.proxy,
        "automatic_retries": 0, "complete": False,
        **got,
    }
    (out / "socialfetch-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("schema", "status", "exit_code")}, ensure_ascii=True))
    return 0 if got["ok"] else 2


def main(argv: list[str] | None = None) -> int:
    import sys
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", nargs="+", help="socialfetch subcommand and args, e.g. x post <url>")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--proxy", default=None,
                   help="optional http(s)://host:port egress; no credentials or identity data")
    args = p.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
