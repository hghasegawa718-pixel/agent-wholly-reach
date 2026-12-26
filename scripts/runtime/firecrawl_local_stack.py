#!/usr/bin/env python3
"""Manage the optional local Firecrawl self-hosted API stack (Docker Compose, localhost:3002).

This turns the upstream firecrawl/firecrawl docker-compose.yaml into a local-only deployment using
the published GHCR images and modest resource/concurrency settings, then starts only the services
needed by /v2/scrape (api + playwright-service + redis + rabbitmq + nuq-postgres).

Usage (from DRL root, or with this script's path):
    python scripts/runtime/firecrawl_local_stack.py --start
    python scripts/runtime/firecrawl_local_stack.py --status
    python scripts/runtime/firecrawl_local_stack.py --stop
    python scripts/runtime/firecrawl_local_stack.py --pull          # pull images first (slow; needs network)
    python scripts/runtime/firecrawl_local_stack.py --start --proxy ""   # no upstream proxy

On hosts where public DNS resolves to a fake-IP/TUN range (e.g. 198.18.0.0/15), Firecrawl's
Playwright service rejects those addresses as private. This helper passes an upstream host proxy
(default http://host.docker.internal:7890, matching the plugin's measured environment) and sets the
service's local-target guard accordingly. The API is bound to 127.0.0.1 only; do not expose it.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

_THIS = Path(__file__).resolve()
_SKILL_ROOT = _THIS.parents[2] if _THIS.parent.name == "runtime" else _THIS.parent


def canonical_root() -> Path:
    """DRL holds the canonical vendor; when invoked from AWR, reuse the sibling DRL vendor/upstream."""
    if _SKILL_ROOT.name == "agent-wholly-reach":
        sib = _SKILL_ROOT.parent / "deep-research-loop"
        if (sib / "vendor/upstream/firecrawl").is_dir():
            return sib
    return _SKILL_ROOT


ROOT = canonical_root()
UPSTREAM_COMPOSE = ROOT / "vendor/upstream/firecrawl/docker-compose.yaml"
DEPLOY = ROOT / "vendor/deploy/firecrawl"
COMPOSE = DEPLOY / "docker-compose.yml"
ENVFILE = DEPLOY / ".env"
DEFAULT_PROXY = "http://host.docker.internal:7890"
IMAGES = [
    "ghcr.io/firecrawl/firecrawl:latest",
    "ghcr.io/firecrawl/playwright-service:latest",
    "ghcr.io/firecrawl/nuq-postgres:latest",
    "redis:alpine",
    "rabbitmq:4-management",
]


def _run(cmd: list[str], timeout: int = 300, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _docker() -> str | None:
    return shutil.which("docker") or shutil.which("docker.exe")


def _compose_cmd(*args: str) -> list[str]:
    d = _docker()
    if not d:
        raise RuntimeError("docker executable not found")
    return [d, "compose", "--project-directory", str(DEPLOY), "-f", str(COMPOSE), *args]


def prepare_compose(proxy: str | None) -> None:
    if not UPSTREAM_COMPOSE.is_file():
        raise FileNotFoundError(f"Firecrawl upstream compose not found: {UPSTREAM_COMPOSE}")
    DEPLOY.mkdir(parents=True, exist_ok=True)
    t = UPSTREAM_COMPOSE.read_text(encoding="utf-8")
    repl = [
        ("  build: apps/api", "  image: ghcr.io/firecrawl/firecrawl:latest"),
        ("    build: apps/playwright-service-ts", "    image: ghcr.io/firecrawl/playwright-service:latest"),
        ("    build: apps/nuq-postgres", "    image: ghcr.io/firecrawl/nuq-postgres:latest"),
        ("image: rabbitmq:3-management", "image: rabbitmq:4-management"),
        ("cpus: 4.0", "cpus: 2.0"),
        ("mem_limit: 8G", "mem_limit: 3G"),
        ("memswap_limit: 8G", "memswap_limit: 3G"),
        ("cpus: 2.0", "cpus: 1.0"),
        ("mem_limit: 4G", "mem_limit: 1536M"),
        ("memswap_limit: 4G", "memswap_limit: 1536M"),
        ('"${PORT:-3002}:${INTERNAL_PORT:-3002}"', '"127.0.0.1:${PORT:-3002}:${INTERNAL_PORT:-3002}"'),
        ("restart: \"no\"", "restart: \"no\""),
    ]
    for a, b in repl:
        if a in t:
            t = t.replace(a, b, 1)
    # Ensure api/playwright restart policy survives Docker restarts (only when explicitly started).
    t = t.replace("    command: node dist/src/harness.js --start-docker\n", "    command: node dist/src/harness.js --start-docker\n    restart: unless-stopped\n", 1)
    COMPOSE.write_text(t, encoding="utf-8")
    env = [
        "PORT=3002", "INTERNAL_PORT=3002", "NUM_WORKERS_PER_QUEUE=2",
        "CRAWL_CONCURRENT_REQUESTS=2", "MAX_CONCURRENT_JOBS=2", "BROWSER_POOL_SIZE=2",
    ]
    if proxy:
        env += [f"PROXY_SERVER={proxy}", "ALLOW_LOCAL_WEBHOOKS=true"]
    ENVFILE.write_text("\n".join(env) + "\n", encoding="utf-8")


def probe(base: str = "http://127.0.0.1:3002", timeout: float = 3.0) -> dict:
    try:
        with urllib.request.urlopen(base.rstrip("/") + "/", timeout=timeout) as r:
            return {"ok": True, "http_status": getattr(r, "status", 200), "base": base}
    except Exception as exc:
        return {"ok": False, "base": base, "error": f"{type(exc).__name__}: {exc}"}


def status() -> dict:
    d = _docker()
    out: dict = {"docker": d, "compose": COMPOSE.is_file(), "http": probe()}
    if d and COMPOSE.is_file():
        r = _run(_compose_cmd("ps", "--format", "json"), timeout=30)
        out["containers_rc"] = r.returncode
        out["containers_raw"] = (r.stdout or "").strip()[:4000]
        out["stderr"] = (r.stderr or "")[-400:]
    out["ok"] = bool(out["http"].get("ok"))
    return out


def pull_images() -> int:
    d = _docker()
    if not d:
        print("docker not found", file=sys.stderr)
        return 2
    for img in IMAGES:
        print(f"[pull] {img}", flush=True)
        r = subprocess.run([d, "pull", img], text=True)
        if r.returncode != 0:
            print(f"pull failed: {img}", file=sys.stderr)
            return r.returncode
    return 0


def start(proxy: str | None) -> int:
    d = _docker()
    if not d:
        print("docker not found", file=sys.stderr)
        return 2
    # Docker Desktop may be installed per-user without its bin dir on PATH for child shells.
    prepare_compose(proxy)
    cmd = _compose_cmd("up", "-d", "--pull", "never", "api")
    r = _run(cmd, timeout=300)
    if r.returncode != 0:
        sys.stderr.write((r.stderr or r.stdout or "")[-1600:])
        return r.returncode
    deadline = time.time() + 75
    st = {}
    while time.time() < deadline:
        st = status()
        if st.get("ok"):
            break
        time.sleep(3)
    print(json.dumps(st, ensure_ascii=False, indent=2))
    return 0 if st.get("ok") else 1


def stop() -> int:
    if not COMPOSE.is_file():
        return 0
    r = _run(_compose_cmd("down"), timeout=120)
    print((r.stdout or "")[-800:])
    if r.returncode != 0:
        sys.stderr.write((r.stderr or "")[-800:])
    return r.returncode


def main(argv: list[str] | None = None) -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--pull", action="store_true", help="pull required images (can be slow)")
    ap.add_argument("--proxy", default=os.environ.get("FIRECRAWL_DOCKER_PROXY", DEFAULT_PROXY),
                    help="upstream host proxy URL for container Playwright; pass --proxy '' to disable")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.pull:
        rc = pull_images()
        if rc != 0:
            return rc
    if args.stop:
        return stop()
    if args.start:
        return start(args.proxy or None)
    st = status()
    print(json.dumps(st, ensure_ascii=False, indent=2) if args.json else
          f"firecrawl local http ok={st.get('ok')} compose={COMPOSE} http={st.get('http')}")
    return 0 if st.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
