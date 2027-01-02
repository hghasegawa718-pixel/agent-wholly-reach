"""Prepare a proxy-aware Edge CDP target for REA browser scenario capture.

REA's launch mode does not read proxy environment variables, so headless browser
scenarios can time out on platforms reached only through an explicit proxy. This
helper launches a short-lived Edge with --proxy-server and a caller-selected CDP
port, opens one page target at the requested URL, and prints the exact connect
parameters for rea.capture_browser_scenario. It never reads cookies, tokens or
login state from any browser profile; the Edge instance uses a fresh temp profile.

The caller is responsible for ending the Edge process when finished.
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
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge(explicit=None):
    if explicit and Path(explicit).is_file():
        return explicit
    for candidate in EDGE_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    try:
        from agent_wholly_reach import portable_runtime as _rt
        _root = Path(__file__).resolve().parents[2]
        for _name in ('edge', 'browser', 'chrome'):
            _source, _argv = _rt.resolve(_name, _root)
            if len(_argv) == 1:
                return _argv[0]
    except Exception:
        pass
    raise ValueError("edge_executable_not_found")


def validate_proxy(value):
    if not re.match(r"^https?://[^\s:/]+:\d+$", value or ""):
        raise ValueError("proxy_must_be_http_host_port")
    return value


def cdp_get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--proxy", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--cdp-port", type=int, default=9333)
    p.add_argument("--edge")
    p.add_argument("--profile-dir", required=True)
    p.add_argument("--wait-seconds", type=float, default=4.0)
    args = p.parse_args(argv)

    if not 1024 <= args.cdp_port <= 65535:
        p.error("--cdp-port must be 1024..65535")
    proxy = validate_proxy(args.proxy)
    parsed = urllib.parse.urlsplit(args.url)
    if parsed.scheme != "https" or not parsed.hostname:
        p.error("--url must be an https URL")
    edge = find_edge(args.edge)
    profile = Path(args.profile_dir).resolve()
    profile.mkdir(parents=True, exist_ok=True)

    launch_args = [
        edge, "--headless=new", "--disable-gpu", "--no-first-run",
        "--no-default-browser-check", f"--remote-debugging-port={args.cdp_port}",
        f"--user-data-dir={profile}", f"--proxy-server={proxy}", "about:blank",
    ]
    # detached so the browser survives this helper's exit
    proc = subprocess.Popen(
        launch_args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0),
    )
    version = None
    deadline = time.monotonic() + max(5, args.wait_seconds + 8)
    while time.monotonic() < deadline:
        try:
            version = cdp_get(args.cdp_port, "/json/version")
            break
        except (OSError, ValueError):
            time.sleep(0.4)
    if version is None:
        result = {
            "schema": "rea-proxy-capture-v1",
            "status": "cdp_unavailable",
            "edge_pid": proc.pid,
            "cdp_port": args.cdp_port,
            "proxy": proxy,
        }
        print(json.dumps(result, ensure_ascii=True))
        return 2

    req = urllib.request.Request(
        f"http://127.0.0.1:{args.cdp_port}/json/new?{args.url}", method="PUT"
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        target = json.loads(response.read().decode("utf-8"))
    result = {
        "schema": "rea-proxy-capture-v1",
        "status": "ready",
        "edge_pid": proc.pid,
        "profile_dir": str(profile),
        "cdp_endpoint": f"http://127.0.0.1:{args.cdp_port}",
        "target_id": target.get("id"),
        "target_url": target.get("url"),
        "proxy": proxy,
        "rea_call": {
            "tool": "capture_browser_scenario",
            "browser": {
                "mode": "connect",
                "cdp_endpoint": f"http://127.0.0.1:{args.cdp_port}",
                "target_id": target.get("id"),
            },
            "start_url": {"url": args.url, "query": []},
            "environment": {"service_workers": "allow"},
            "capture": {"events": ["network"], "at_end": ["url", "dom", "screenshot"]},
            "actions": [{"step_id": "settle", "action": "wait_for_timeout", "duration_ms": 6000}],
        },
        "limitations": [
            "REA launch mode does not read proxy env vars; use the connect parameters above.",
            "service_workers=allow is required for service-worker sites such as TikTok.",
            "Stop the returned Edge PID when the capture is finished.",
            "No cookies, tokens or login state are exported from any profile.",
        ],
    }
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
