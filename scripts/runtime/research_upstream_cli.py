#!/usr/bin/env python3
"""Passthrough bridge to upstream-native CLIs in the vendored runtimes.

The focused `research_<tool>.py` adapters cover the common web-crawl path with JSON receipts.
This bridge exposes the remaining upstream console entrypoints/scripts without re-implementing them:
Scrapy commands, MarkItDown CLI, Scrapling CLI, browser-use CLI, Crawl4AI `crwl`, and Crawlee CLI.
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
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

_THIS = Path(__file__).resolve()
_ROOT = _THIS.parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
_ALIASES = {"browser_use": "browser-use", "browseruse": "browser-use", "crwl": "crawl4ai", "scrapling": "scrapling"}


def _roots() -> list[Path]:
    roots = [_SKILL_ROOT]
    for c in (_SKILL_ROOT.parent / "deep-research-loop", Path.home() / ".codex" / "skills" / "deep-research-loop", Path.home() / ".agents" / "skills" / "deep-research-loop"):
        try:
            if c.exists() and c.resolve() not in [x.resolve() for x in roots]:
                roots.append(c)
        except OSError:
            pass
    return roots


def _vendor(rel: str) -> Path | None:
    for r in _roots():
        p = r / "vendor" / rel
        if p.exists():
            return p
    return None


def _py_env(paths: list[Path]) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in paths) + (os.pathsep + existing if existing else "")
    return env


def _node() -> str:
    for cand in (shutil.which("node"), shutil.which("node.exe")):
        if cand:
            return cand
    for r in _roots():
        for hit in (r / "vendor").rglob("node.exe"):
            return str(hit)
    raise RuntimeError("node executable not found")


def _python_entry(module: str, prog: str, arg: str) -> str:
    # -c receives the remaining argv after the script code; rebuild sys.argv[0] for click/argparse.
    if arg == "module":
        return ""
    return f"import sys; sys.argv=[{prog!r}]+sys.argv[1:]; from {module} import main; main()"


def resolve(tool: str) -> tuple[list[str], dict[str, str], str] | None:
    key = _ALIASES.get(tool.lower(), tool.lower())
    if key == "scrapy":
        sp = _vendor("runtime/scrapy/Lib/site-packages")
        if not sp:
            return None
        return [sys.executable, "-m", "scrapy"], _py_env([sp]), "Scrapy CLI"
    if key == "markitdown":
        sp = _vendor("runtime/markitdown/Lib/site-packages")
        if not sp:
            return None
        return [sys.executable, "-m", "markitdown"], _py_env([sp]), "MarkItDown CLI"
    if key == "scrapling":
        sp = _vendor("runtime/scrapling")
        if not sp:
            return None
        return [sys.executable, "-c", "import sys; sys.argv=['scrapling']+sys.argv[1:]; from scrapling.cli import main; main()"], _py_env([sp]), "Scrapling CLI"
    if key == "browser-use":
        cp = _vendor("runtime/crawl4ai/Lib/site-packages")
        ex = _vendor("runtime/extract/Lib/site-packages")
        sc = _vendor("runtime/scrapling")
        if not cp:
            return None
        return [sys.executable, "-c", "import sys; sys.argv=['browser-use']+sys.argv[1:]; from browser_use.cli import main; main()"], _py_env([p for p in (cp, ex, sc) if p]), "browser-use CLI"
    if key == "crawl4ai":
        cp = _vendor("runtime/crawl4ai/Lib/site-packages")
        ex = _vendor("runtime/extract/Lib/site-packages")
        sc = _vendor("runtime/scrapling")
        if not cp:
            return None
        return [sys.executable, "-c", "import sys; sys.argv=['crwl']+sys.argv[1:]; from crawl4ai.cli import cli; cli()"], _py_env([p for p in (cp, ex, sc) if p]), "Crawl4AI CLI (crwl)"
    if key == "crawlee":
        cli = _vendor("node/crawlee/node_modules/crawlee/cli.js")
        if not cli:
            return None
        return [_node(), str(cli)], os.environ.copy(), "Crawlee CLI (project scaffold/runner)"
    return None


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", nargs="?", help="scrapy | markitdown | scrapling | browser-use | crawl4ai | crawlee")
    ap.add_argument("args", nargs=argparse.REMAINDER, help="arguments passed verbatim to the upstream CLI")
    ap.add_argument("--list", action="store_true", dest="list_tools")
    ns = ap.parse_args(argv)
    if ns.list_tools or not ns.tool:
        out: dict[str, Any] = {"schema": "research-upstream-cli-v1", "tools": {}}
        for name in ("scrapy", "markitdown", "scrapling", "browser-use", "crawl4ai", "crawlee"):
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
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
