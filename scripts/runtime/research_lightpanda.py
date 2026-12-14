"""Lightpanda bridge: run the vendored Linux binary inside WSL2 and fetch pages
through it. Lightpanda is a Zig headless browser built for AI workloads — an order of
magnitude lighter than Chromium — and its CDP/HTTP interface is forwarded by WSL to
localhost automatically.

Usage:
    python research_lightpanda.py <url>                 fetch + render, print Markdown
    python research_lightpanda.py --health              check WSL + binary readiness
    python research_lightpanda.py --install-hints       print one-shot WSL setup commands
    --json / --timeout N / --wait-ms N

This tier never reads cookies, tokens or browser profiles; it renders public pages in a
disposable session. The Linux ELF binary ships under vendor/browser/lightpanda and runs inside
the user's existing WSL2 distro — no install required beyond WSL itself.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

BIN = _SKILL_ROOT / "vendor" / "browser" / "lightpanda" / "lightpanda-linux-x86_64"
SCHEMA = "research-lightpanda-v1"


def wsl_distros() -> list[str]:
    """Names of installed WSL distros, or [] when WSL is absent."""
    try:
        proc = subprocess.run(["wsl", "-l", "-q"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return []
    lines = [l.strip().replace("\x00", "") for l in proc.stdout.splitlines()
             if l.strip() and l.strip().replace("\x00", "") != "NAME"]
    return [l for l in lines if l and not l.startswith("Windows Subsystem")]


def wsl_path(win_path: Path) -> str:
    """Convert C:\\... to /mnt/c/... for WSL."""
    drive = win_path.drive[0].lower()
    rest = win_path.as_posix()[2:]
    return f"/mnt/{drive}{rest}"


def pick_distro() -> str | None:
    distros = wsl_distros()
    if not distros:
        return None
    for pref in ("Debian", "Ubuntu", "docker-desktop"):
        if pref in distros:
            return pref
    return distros[0]


def health() -> dict:
    distros = wsl_distros()
    has_wsl = bool(distros)
    has_bin = BIN.is_file()
    out = {
        "ok": has_wsl and has_bin,
        "wsl": has_wsl,
        "distros": distros,
        "binary": str(BIN) if has_bin else None,
        "hint": None,
    }
    if not has_wsl:
        out["hint"] = ("WSL 未安装：管理员 PowerShell 运行 `wsl --install` 并重启，"
                       "或安装任意发行版后重试。")
    elif not has_bin:
        out["hint"] = "vendor/browser/lightpanda/lightpanda-linux-x86_64 缺失，重新解包插件即可。"
    return out


def fetch(url: str, timeout: int = 60, wait_ms: int = 3000) -> dict:
    """Run the vendored binary in WSL: lightpanda fetch --dump markdown."""
    h = health()
    if not h["ok"]:
        return {"ok": False, "error": "NEED_SETUP", "hint": h["hint"]}
    distro = pick_distro()
    bin_in_wsl = wsl_path(BIN)
    cmd = ["wsl", "-d", distro, "--", bin_in_wsl,
           "fetch", url, "--dump", "markdown"]
    # cold start: the first WSL run may boot the distro and return an empty page
    for attempt in range(2):
        try:
            proc = subprocess.run(cmd, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout + 60)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "timeout", "hint": "lightpanda fetch 超时"}
        except OSError as exc:
            return {"ok": False, "error": f"wsl_error: {exc}"}
        if proc.returncode != 0:
            return {"ok": False, "error": "lightpanda_failed",
                    "stderr": proc.stderr[:800]}
        if proc.stdout.strip():
            return {"ok": True, "content": proc.stdout.strip(),
                    "chars": len(proc.stdout.strip())}
    return {"ok": False, "error": "empty_page",
            "hint": "lightpanda 两次抓取都返回空内容（目标页可能需要 JS 或已屏蔽）"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--health", action="store_true")
    ap.add_argument("--install-hints", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--wait-ms", type=int, default=3000)
    args = ap.parse_args(argv)

    if args.install_hints:
        print("WSL 安装（一次性）：管理员 PowerShell ->  wsl --install  （重启）")
        print("发行版建议：wsl --install -d Debian")
        print("之后本脚本自动用 vendor 内二进制，无需在 WSL 内装任何东西。")
        return 0
    if args.health:
        print(json.dumps(health(), ensure_ascii=False, indent=2)
              if args.json else
              f"wsl={health()['wsl']} binary={health()['binary']}")
        return 0 if health()["ok"] else 1
    if not args.url:
        ap.print_usage()
        return 2

    result = fetch(args.url, timeout=args.timeout, wait_ms=args.wait_ms)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        if result.get("ok"):
            print(result["content"])
        else:
            print(f"error: {result.get('error')} {result.get('hint') or ''}",
                  file=sys.stderr)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
