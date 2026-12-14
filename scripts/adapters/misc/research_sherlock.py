"""Username OSINT across ~400 sites via sherlock, as the wide-net counterpart to maigret.

Why both, measured 2026-11-29 on `torvalds`:
    sherlock  125 sites in 39s   (all sites, local data.json)
    maigret     8 sites in 17s   (top-20 only, but each with a numeric uid)
    overlap    2 sites           (GitHub, Telegram)

    maigret-only: Twitter, Facebook, Pinterest, Tumblr, Bit.ly, GitHubGist
    sherlock-only: 123 small and regional sites

So they answer different questions: maigret is precise on the majors (it extracts uids),
sherlock is wide on the long tail. The whois command uses maigret by default and this
adapter when --deep is asked for.

sherlock needs two workarounds on Windows:
  * --local, or it tries to fetch data.json from GitHub and ends up with zero sites
  * --json silently writes "{}"; parse stdout's "[+] site: url" lines instead
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
# vendored OSINT runtime (sherlock/maigret/holehe .exe + packages) — preferred over PATH
_OSINT_SP = _SKILL_ROOT / "vendor" / "runtime" / "osint" / "Lib" / "site-packages"
if _OSINT_SP.is_dir():
    if str(_OSINT_SP) not in _sys.path:
        _sys.path.insert(0, str(_OSINT_SP))
    _osint_bin = str(_OSINT_SP / "bin")
    if _osint_bin not in __import__("os").environ.get("PATH", ""):
        __import__("os").environ["PATH"] = (
            _osint_bin + __import__("os").pathsep
            + __import__("os").environ.get("PATH", ""))
    # .EXE wrappers launch the system python; PYTHONPATH lets them see the vendored pkgs
    _osint_pp = __import__("os").environ.get("PYTHONPATH", "")
    if str(_OSINT_SP) not in _osint_pp:
        __import__("os").environ["PYTHONPATH"] = (
            str(_OSINT_SP) + (__import__("os").pathsep + _osint_pp if _osint_pp else ""))

for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-sherlock-osint-v1"
FOUND = re.compile(r"^\[\+\]\s*([^:]+):\s*(\S+)")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_sherlock() -> str | None:
    here = Path(sys.executable).parent
    for name in ("sherlock.exe", "sherlock"):
        cand = here / name
        if cand.is_file():
            return str(cand)
    from shutil import which
    return which("sherlock")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--username", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=10, help="per-site timeout")
    ap.add_argument("--budget", type=int, default=300, help="hard cap for the whole run")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--no-local", action="store_true",
                    help="let sherlock fetch data.json from GitHub (usually ends up empty)")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "sherlock"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    exe = find_sherlock()
    if exe is None:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "sherlock_not_installed"}, ensure_ascii=True))
        return 2

    cmd = [exe, args.username, "--timeout", str(args.timeout),
           "--print-found", "--no-color"]
    if not args.no_local:
        cmd.append("--local")
    if args.proxy:
        cmd += ["--proxy", args.proxy]

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"

    started = datetime.datetime.now(datetime.timezone.utc)
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=args.budget, env=env)
        elapsed = (datetime.datetime.now(datetime.timezone.utc) - started).total_seconds()
    except subprocess.TimeoutExpired:
        print(json.dumps({"schema": SCHEMA, "status": "timeout",
                          "stop_reason": "TIMEOUT"}, ensure_ascii=True))
        return 2
    except Exception as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": f"{type(exc).__name__}: {str(exc)[:120]}"},
                         ensure_ascii=True))
        return 2

    stdout = (proc.stdout or b"").decode("utf-8", "replace")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in stdout.splitlines():
        m = FOUND.match(line.strip())
        if not m:
            continue
        site = m.group(1).strip()
        url = m.group(2).strip()
        key = site.lower()
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "id": f"sherlock:{key}",
            "kind": "account",
            "site": site,
            "handle": args.username,
            "url": url,
            "uid": "",
        })

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "username": args.username,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "sherlock_exe": exe,
        "local_data": not args.no_local,
        "authentication": "none: plain HTTP probes against public profile URLs",
        "cookies_read": False,
        "limitations": [
            "No uids: sherlock only reports claimed/unclaimed, unlike maigret.",
            "Measured against maigret it missed Twitter/Facebook/Pinterest — simple HTTP "
            "checks are blocked there, while maigret's multi-strategy checks succeed.",
            "Conversely it finds ~120 small and regional sites that maigret's top-N does not.",
            "--local is required here: without it sherlock fetches data.json and ends with 0 sites.",
            "--json writes an empty object; results are parsed from stdout instead.",
        ],
    }
    (out / "sherlock-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "rows_returned", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
