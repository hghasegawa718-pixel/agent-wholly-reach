#!/usr/bin/env python3
"""Offline verification of the self-contained 7-tool web-crawler runtime (DRL canonical vendor).

    python scripts/setup_crawler_runtimes.py --check    # read-only local verification, exit 1 if incomplete
    python scripts/setup_crawler_runtimes.py --json

This checker never downloads, clones, installs, or launches anything. Executable
runtimes are distributed with the skill under vendor/runtime|node|tools; this
script only verifies their presence and the matching adapter files.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
_SKILL_ROOT = _HERE.parent.parent

TOOLS: list[dict[str, Any]] = [
    {"key": "crawl4ai", "commit": "ae5bf8403c68688cd2893b5890d32d4dda7cfb19", "license": "Apache-2.0", "adapter": "scripts/runtime/research_crawl4ai.py", "runtime": "bundled vendor/runtime/crawl4ai (0.9.6)"},
    {"key": "crawlee", "commit": "81539a7ade3174a7101273198fc6b5ebf79b92e4", "license": "Apache-2.0", "adapter": "scripts/runtime/research_crawlee.py", "runtime": "vendor/node/crawlee (npm 4.0.2; vendored Node fallback)"},
    {"key": "scrapy", "commit": "5a327c210739f002b1ab422f1d1a4b332df826a3", "license": "BSD-3-Clause", "adapter": "scripts/runtime/research_scrapy.py", "runtime": "vendor/runtime/scrapy/Lib/site-packages (2.20.0)"},
    {"key": "markitdown", "commit": "3ad018d01cdd2227f8e0942c18b199df547503b5", "license": "MIT", "adapter": "scripts/runtime/research_markitdown.py", "runtime": "vendor/runtime/markitdown/Lib/site-packages (0.1.10)"},
    {"key": "Scrapling", "commit": "5ada7ab81b4e82423b78b95f71a716182730f8b8", "license": "BSD-3-Clause", "adapter": "scripts/runtime/research_scrapling.py", "runtime": "bundled vendor/runtime/scrapling (0.5.1)"},
    {"key": "autoscraper", "commit": "68a818158c673bf320a8569da10a8b979c1d23fe", "license": "MIT", "adapter": "scripts/runtime/research_autoscraper.py", "runtime": "vendor/runtime/autoscraper/Lib/site-packages (1.1.14)"},
    {"key": "curl-impersonate", "commit": "822dbefe42e077fb9f3f16eaf0eca24944e5aadc", "license": "MIT", "adapter": "scripts/runtime/research_curl_impersonate.py", "runtime": "vendor/tools/curl-impersonate (Windows x86_64 2.5.0)"},
]


def _module_installed(name: str) -> bool:
    """Host Python package check for non-bundled installs (Linux/Android rootfs)."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _runtime_ok(root: Path) -> dict[str, bool]:
    v = root / "vendor"
    return {
        "crawlee": (v / "node/crawlee/node_modules/crawlee/package.json").is_file(),
        "scrapy": (v / "runtime/scrapy/Lib/site-packages/scrapy").is_dir() or _module_installed("scrapy"),
        "markitdown": (v / "runtime/markitdown/Lib/site-packages/markitdown").is_dir() or _module_installed("markitdown"),
        "autoscraper": (v / "runtime/autoscraper/Lib/site-packages/autoscraper").is_dir() or _module_installed("autoscraper"),
        "curl-impersonate": ((v / "tools/curl-impersonate/curl-impersonate.exe").is_file() and (v / "tools/curl-impersonate/curl_chrome136.bat").is_file()) or _module_installed("curl_cffi"),
        "crawl4ai": (any((v / "runtime").glob("**/crawl4ai/__init__.py")) if (v / "runtime").is_dir() else False) or _module_installed("crawl4ai"),
        "Scrapling": (v / "runtime/scrapling/scrapling").is_dir() or _module_installed("scrapling"),
    }


def check(root: Path | None = None) -> dict[str, Any]:
    root = root or _SKILL_ROOT
    runtime = _runtime_ok(root)
    rows = []
    for tool in TOOLS:
        key = tool["key"]
        adapter_path = root / tool["adapter"]
        adapter_ok = adapter_path.is_file()
        runtime_ok = bool(runtime.get(key, False))
        rows.append({"key": key, "adapter_ok": adapter_ok, "adapter": tool["adapter"], "runtime_ok": runtime_ok, "runtime": tool["runtime"], "commit_pin": tool["commit"], "ok": adapter_ok and runtime_ok})
    return {"ok": all(r["ok"] for r in rows), "mode": "offline-check-only", "root": str(root), "count": len(rows), "tools": rows}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="run the read-only local self-check (default action)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rep = check()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for row in rep["tools"]:
            print(f"{'OK ' if row['ok'] else 'MISS'} {row['key']:17} adapter={row['adapter_ok']} runtime={row['runtime_ok']}")
        print(f"summary: {sum(1 for r in rep['tools'] if r['ok'])}/{rep['count']} ok (offline check only; root={rep['root']})")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
