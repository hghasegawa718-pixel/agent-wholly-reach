#!/usr/bin/env python3
"""Passthrough bridge to upstream-native CLIs in the vendored runtimes.

The focused `research_<tool>.py` adapters cover the common web-crawl path with JSON receipts.
This bridge exposes the remaining upstream console entrypoints/scripts without re-implementing them:
Scrapy commands, MarkItDown CLI, Scrapling CLI, Crawl4AI `crwl`, and Crawlee CLI.
Stdout/stderr/stdin are inherited; exit code is the upstream process exit code.

Usage:
    python scripts/runtime/research_upstream_cli.py --list
    python scripts/runtime/research_upstream_cli.py scrapy fetch https://example.com
    python scripts/runtime/research_upstream_cli.py markitdown file.pdf -o out.md
    python scripts/runtime/research_upstream_cli.py Scrapling extract get https://example.com --help
    python awr.py run upstream_cli crawl4ai --help
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent

if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt
from agent_wholly_reach.native_packages import package_dir
_ALIASES = {"crwl": "crawl4ai", "scrapling": "scrapling"}


def _vendor(rel: str) -> Path | None:
    path = _SKILL_ROOT / 'vendor' / rel
    return path if path.exists() else None


def _py_env(paths: list[Path]) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in paths)
    return env


def resolve(tool: str) -> tuple[list[str], dict[str, str], str] | None:
    if rt.restricted():
        return None
    key = _ALIASES.get(tool.lower(), tool.lower())
    if key == "scrapy":
        sp = package_dir(_SKILL_ROOT, "scrapy")
        if not sp:
            return None
        return [sys.executable, "-m", "scrapy"], _py_env([sp]), "Scrapy CLI"
    if key == "markitdown":
        sp = package_dir(_SKILL_ROOT, "markitdown")
        if not sp:
            return None
        return [sys.executable, "-m", "markitdown"], _py_env([sp]), "MarkItDown CLI"
    if key == "scrapling":
        sp = package_dir(_SKILL_ROOT, "scrapling")
        if not sp:
            return None
        return [sys.executable, "-c", "import sys; sys.argv=['scrapling']+sys.argv[1:]; from scrapling.cli import main; main()"], _py_env([sp]), "Scrapling CLI"
    if key == "crawl4ai":
        cp = package_dir(_SKILL_ROOT, "crawl4ai")
        ex = package_dir(_SKILL_ROOT, "extract")
        sc = package_dir(_SKILL_ROOT, "scrapling")
        if not cp:
            return None
        return [sys.executable, "-c", "import sys; sys.argv=['crwl']+sys.argv[1:]; from crawl4ai.cli import cli; cli()"], _py_env([p for p in (cp, ex, sc) if p]), "Crawl4AI CLI (crwl)"
    if key == "crawlee":
        cli = _vendor("node/crawlee/node_modules/crawlee/cli.js")
        if not cli:
            cli = _SKILL_ROOT / 'node_modules/crawlee/cli.js'
        _, node = rt.resolve('node', _SKILL_ROOT)
        if not node or not cli.is_file():
            return None
        return [*node, str(cli)], os.environ.copy(), "Crawlee CLI (project scaffold/runner)"
    return None


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", nargs="?", help="scrapy | markitdown | scrapling | crawl4ai | crawlee")
    ap.add_argument("args", nargs=argparse.REMAINDER, help="arguments passed verbatim to the upstream CLI")
    ap.add_argument("--list", action="store_true", dest="list_tools")
    ns = ap.parse_args(argv)
    if ns.list_tools or not ns.tool:
        out: dict[str, Any] = {"schema": "research-upstream-cli-v1", "tools": {}}
        for name in ("scrapy", "markitdown", "scrapling", "crawl4ai", "crawlee"):
            r = resolve(name)
            out["tools"][name] = {"available": bool(r), "description": r[2] if r else None}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    resolved = resolve(ns.tool)
    if not resolved:
        print(f"unknown/unavailable upstream CLI tool: {ns.tool}; use --list", file=sys.stderr)
        return 2
    base, env, _ = resolved
    cmd = base + list(ns.args)
    env["PYTHONUTF8"] = "1"
    try:
        return subprocess.run(cmd, env=env, cwd=os.getcwd()).returncode
    except OSError as exc:
        print(f"Cannot start upstream CLI: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
