#!/usr/bin/env python3
"""Provision/verify the 9-tool web-crawler stack (DRL canonical vendor; AWR shares via sync/junctions).

    python scripts/setup_crawler_runtimes.py --check    # static verification, exit 1 if incomplete
    python scripts/setup_crawler_runtimes.py --install  # clone missing upstream / install missing runtimes
    python scripts/setup_crawler_runtimes.py --json

The tracked adapters live in scripts/runtime/research_*.py (+ research_crawlee_runner.mjs).
Third-party source clones go to vendor/upstream/<name> (reference/deployment); executable runtimes
are installed once into vendor/runtime|node|tools and reused by both skills.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
_SKILL_ROOT = _HERE.parent.parent  # .../deep-research-loop (or agent-wholly-reach)
_REPO = Path(__file__).resolve().parent.parent  # same as _SKILL_ROOT

TOOLS: list[dict[str, Any]] = [
    {"key": "firecrawl", "repo": "https://github.com/firecrawl/firecrawl.git", "commit": "f9f78beab42ab2d645514b072b978137822a5146", "license": "AGPL-3.0", "adapter": "scripts/adapters/misc/research_firecrawl.py", "runtime": "service (Docker self-host); source-only in vendor/upstream"},
    {"key": "crawl4ai", "repo": "https://github.com/unclecode/crawl4ai.git", "commit": "ae5bf8403c68688cd2893b5890d32d4dda7cfb19", "license": "Apache-2.0", "adapter": "scripts/runtime/research_crawl4ai.py", "runtime": "existing vendor/runtime/crawl4ai (0.9.6)"},
    {"key": "browser-use", "repo": "https://github.com/browser-use/browser-use.git", "commit": "9eee74e3a830a59669f2e5a0cb1212a02389196d", "license": "MIT", "adapter": "scripts/runtime/research_browser_use.py", "runtime": "existing vendor/runtime/crawl4ai (browser_use 1.0.12; LLM key for tasks)"},
    {"key": "crawlee", "repo": "https://github.com/apify/crawlee.git", "commit": "81539a7ade3174a7101273198fc6b5ebf79b92e4", "license": "Apache-2.0", "adapter": "scripts/runtime/research_crawlee.py", "runtime": "vendor/node/crawlee (npm crawlee 4.0.2; Node >=22.15)"},
    {"key": "scrapy", "repo": "https://github.com/scrapy/scrapy.git", "commit": "5a327c210739f002b1ab422f1d1a4b332df826a3", "license": "BSD-3-Clause", "adapter": "scripts/runtime/research_scrapy.py", "runtime": "vendor/runtime/scrapy/Lib/site-packages (2.20.0)"},
    {"key": "markitdown", "repo": "https://github.com/microsoft/markitdown.git", "commit": "3ad018d01cdd2227f8e0942c18b199df547503b5", "license": "MIT", "adapter": "scripts/runtime/research_markitdown.py", "runtime": "vendor/runtime/markitdown/Lib/site-packages (0.1.10)"},
    {"key": "Scrapling", "repo": "https://github.com/D4Vinci/Scrapling.git", "commit": "5ada7ab81b4e82423b78b95f71a716182730f8b8", "license": "BSD-3-Clause", "adapter": "scripts/runtime/research_scrapling.py", "runtime": "existing vendor/runtime/scrapling (0.5.1)"},
    {"key": "autoscraper", "repo": "https://github.com/alirezamika/autoscraper.git", "commit": "68a818158c673bf320a8569da10a8b979c1d23fe", "license": "MIT", "adapter": "scripts/runtime/research_autoscraper.py", "runtime": "vendor/runtime/autoscraper/Lib/site-packages (1.1.14)"},
    {"key": "curl-impersonate", "repo": "https://github.com/lwthiker/curl-impersonate.git", "commit": "822dbefe42e077fb9f3f16eaf0eca24944e5aadc", "license": "MIT", "adapter": "scripts/runtime/research_curl_impersonate.py", "runtime": "vendor/tools/curl-impersonate (Windows x86_64 binary 2.5.0 from lexiforest/curl-impersonate)"},
]

BINARIES = {
    "curl-impersonate": {
        "url": "https://github.com/lexiforest/curl-impersonate/releases/download/v2.5.0/curl-impersonate-v2.5.0.x86_64-win32.tar.gz",
        "sha256": "795f10b4aa1aac893966124aaeae769e5746bf838a0aeb9604646a998d53ccfa",
        "name": "curl-impersonate-v2.5.0.x86_64-win32.tar.gz", "kind": "tar.gz", "dest": "curl-impersonate",
    },
}


def _run(cmd: list[str], timeout: int = 600, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _upstream_head(path: Path) -> str:
    try:
        r = _run(["git", "-C", str(path), "rev-parse", "HEAD"], timeout=20)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


def _runtime_ok(root: Path) -> dict[str, Any]:
    v = root / "vendor"
    checks: dict[str, bool] = {}
    checks["upstream"] = (v / "upstream").is_dir()
    checks["crawlee"] = (v / "node/crawlee/node_modules/crawlee/package.json").is_file()
    checks["scrapy"] = (v / "runtime/scrapy/Lib/site-packages/scrapy").is_dir()
    checks["markitdown"] = (v / "runtime/markitdown/Lib/site-packages/markitdown").is_dir()
    checks["autoscraper"] = (v / "runtime/autoscraper/Lib/site-packages/autoscraper").is_dir()
    checks["curl-impersonate"] = (v / "tools/curl-impersonate/curl-impersonate.exe").is_file() and (v / "tools/curl-impersonate/curl_chrome136.bat").is_file()
    checks["crawl4ai"] = any((v / "runtime").glob("**/crawl4ai/__init__.py")) if (v / "runtime").is_dir() else False
    checks["browser-use"] = any((v / "runtime").glob("**/browser_use/__init__.py")) if (v / "runtime").is_dir() else False
    checks["Scrapling"] = (v / "runtime/scrapling/scrapling").is_dir()
    return checks


def check() -> dict[str, Any]:
    root = _SKILL_ROOT
    rows = []
    runtime = _runtime_ok(root)
    all_ok = True
    for tool in TOOLS:
        key = tool["key"]
        up = root / "vendor/upstream" / key
        head = _upstream_head(up) if (up / ".git").exists() else ""
        up_ok = bool(up.is_dir())
        commit_match = head == tool["commit"] if head else None
        adapter_path = root / tool["adapter"]
        adapter_ok = adapter_path.is_file()
        runtime_ok = True if key == "firecrawl" else bool(runtime.get(key, False))
        ok = up_ok and adapter_ok and runtime_ok
        if not ok:
            all_ok = False
        rows.append({"key": key, "upstream_ok": up_ok, "head": head, "pinned_commit_match": commit_match,
                     "adapter_ok": adapter_ok, "adapter": tool["adapter"], "runtime_ok": runtime_ok,
                     "runtime": tool["runtime"], "ok": ok})
    return {"ok": all_ok, "root": str(root), "count": len(rows), "tools": rows}


def _clone(tool: dict[str, Any], root: Path) -> None:
    dest = root / "vendor/upstream" / tool["key"]
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"[clone] {tool['key']}", flush=True)
    r = _run(["git", "clone", "--depth", "1", "--single-branch", "--no-tags", tool["repo"], str(dest)], timeout=420)
    if r.returncode != 0:
        print(f"  clone failed: {r.stderr[-200:]}")
        return
    head = _upstream_head(dest)
    if head != tool["commit"]:
        r2 = _run(["git", "-C", str(dest), "fetch", "--depth", "1", "origin", tool["commit"]], timeout=180)
        if r2.returncode == 0:
            _run(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"], timeout=60)


def _pip_install(spec: str, target: Path, extra: list[str] | None = None) -> bool:
    target.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--target", str(target), "--upgrade", *(extra or []), spec]
    print(f"[pip] {spec} -> {target}", flush=True)
    r = _run(cmd, timeout=600)
    if r.returncode != 0:
        print("  pip failed:", (r.stderr or r.stdout)[-400:])
        return False
    return True


def _download_verified(meta: dict[str, Any], tools_dir: Path) -> Path | None:
    import urllib.request
    tools_dir.mkdir(parents=True, exist_ok=True)
    zpath = tools_dir / meta["name"]
    if not zpath.exists():
        print(f"[download] {meta['url']}", flush=True)
        with urllib.request.urlopen(meta["url"], timeout=180) as r:
            data = r.read()
        zpath.write_bytes(data)
    data = zpath.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != meta["sha256"]:
        print(f"  checksum mismatch for {zpath}: {got} != {meta['sha256']}")
        return None
    return zpath


def install() -> int:
    root = _SKILL_ROOT
    vendor = root / "vendor"
    for tool in TOOLS:
        _clone(tool, root)
    rt = vendor / "runtime"
    if not (rt / "scrapy/Lib/site-packages/scrapy").is_dir():
        _pip_install("scrapy==2.20.0", rt / "scrapy/Lib/site-packages")
    if not (rt / "markitdown/Lib/site-packages/markitdown").is_dir():
        _pip_install("markitdown[docx,pptx,xlsx,pdf,outlook]==0.1.10", rt / "markitdown/Lib/site-packages")
    if not (rt / "autoscraper/Lib/site-packages/autoscraper").is_dir():
        _pip_install("autoscraper==1.1.14", rt / "autoscraper/Lib/site-packages", ["--no-deps"])
    cdir = vendor / "node/crawlee"
    if not (cdir / "node_modules/crawlee/package.json").is_file():
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / "package.json").write_text(json.dumps({"name": "drl-crawlee-runtime", "private": True, "type": "module", "dependencies": {"crawlee": "4.0.2"}}, indent=1), encoding="utf-8")
        r = _run(["npm.cmd", "install", "--omit=dev", "--no-audit", "--no-fund", "--loglevel=error"], timeout=600, cwd=cdir)
        print("[npm] crawlee 4.0.2 rc", r.returncode)
    tools_dir = vendor / "tools"
    for key, meta in BINARIES.items():
        dest = tools_dir / meta["dest"]
        needed = (dest / "curl-impersonate.exe").is_file()
        if needed and dest.is_dir():
            continue
        z = _download_verified(meta, tools_dir)
        if not z:
            continue
        dest.mkdir(parents=True, exist_ok=True)
        if meta["kind"] == "zip":
            with zipfile.ZipFile(z) as zf:
                zf.extractall(dest)
        else:
            with tarfile.open(z, "r:gz") as tf:
                tf.extractall(dest, filter="data")
        print(f"[extract] {key} -> {dest}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.install:
        install()
    rep = check()
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for row in rep["tools"]:
            print(f"{'OK ' if row['ok'] else 'MISS'} {row['key']:17} upstream={row['upstream_ok']} adapter={row['adapter_ok']} runtime={row['runtime_ok']} commit_match={row['pinned_commit_match']}")
        print(f"summary: {sum(1 for r in rep['tools'] if r['ok'])}/{rep['count']} ok (root={rep['root']})")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
