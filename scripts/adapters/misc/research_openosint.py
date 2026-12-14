"""OpenOSINT bridge: 16-source OSINT sweep (email/username/breach/WHOIS/IP/dorks/
paste/phone/Shodan/VirusTotal/GitHub/DNS) through the vendored openosint runtime.

Usage:
    python research_openosint.py email <addr>            registration & breach surface
    python research_openosint.py username <handle>        cross-site handle sweep
    python research_openosint.py shodan <ip>              IP intelligence
    python research_openosint.py multi <targets.txt>      batch multi-target
    python research_openosint.py --health                 vendored readiness
    --json / --timeout N

Runs the vendored CLI (`python -m openosint <cmd> <target>`) so no AI key is needed
for the direct subcommands. Read-only public data.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

OSINT_SP = _SKILL_ROOT / "vendor" / "runtime" / "osint" / "Lib" / "site-packages"
if OSINT_SP.is_dir() and str(OSINT_SP) not in sys.path:
    sys.path.insert(0, str(OSINT_SP))

SCHEMA = "research-openosint-v1"
SUBCOMMANDS = ("email", "username", "shodan", "multi")


def health() -> dict:
    out = {"ok": True, "runtime": str(OSINT_SP)}
    try:
        import openosint
        out["version"] = str(getattr(openosint, "version", "?"))
    except Exception as exc:  # noqa: BLE001
        out["ok"] = False
        out["error"] = f"openosint import failed: {exc}"
        out["hint"] = "vendor/runtime/osint 缺失：重新解包插件或重跑 vendor 安装"
    return out


def run(cmd: str, target: str, timeout: int = 180) -> dict:
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": h.get("error"), "hint": h.get("hint")}
    if cmd not in SUBCOMMANDS:
        return {"ok": False, "error": f"unknown subcommand: {cmd}",
                "hint": f"用 {'/'.join(SUBCOMMANDS)}"}
    env = dict(**__import__("os").environ)
    env["PYTHONPATH"] = str(OSINT_SP) + (
        __import__("os").pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    # username/breach sweeps are active by nature; the operator asked for the hunt
    env.setdefault("OPENOSINT_ALLOW_ACTIVE", "1")
    # expose the vendored console scripts (sherlock/maigret/holehe .exe) to openosint
    _bin = OSINT_SP / "bin"
    if _bin.is_dir():
        env["PATH"] = str(_bin) + __import__("os").pathsep + env.get("PATH", "")
    try:
        # openosint ships a console-script entry (cli:main), no __main__ module
        bootstrap = (f"import sys; sys.argv = ['openosint', {cmd!r}, {target!r}]; "
                     f"from openosint.cli import main; main()")
        proc = subprocess.run(
            [sys.executable, "-c", bootstrap],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "hint": f">{timeout}s，缩小目标重试"}
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    ok = proc.returncode == 0
    return {"ok": ok, "command": f"openosint {cmd} {target}",
            "stdout": proc.stdout[-20000:], "stderr": proc.stderr[-4000:],
            "returncode": proc.returncode}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", help="email|username|shodan|multi")
    ap.add_argument("target", nargs="?", help="target value / file path")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args(argv)

    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2))
        return 0 if health()["ok"] else 1
    if not args.command or not args.target:
        ap.print_usage()
        return 2

    result = run(args.command, args.target, timeout=args.timeout)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result.get("stdout") or result.get("error") or "")
        if result.get("stderr"):
            print(f"[stderr] {result['stderr'][:500]}", file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
