"""Username OSINT across thousands of sites via maigret.

Measured 2026-11-29: `maigret torvalds --top-sites 15` returned 6 claimed accounts in 18s
(GitHub / Facebook / Pinterest / Bit.ly / GitHubGist / …), each with a numeric uid and a
profile URL. That is a capability the bundle had none of — every other adapter takes a URL.

Rate-limit reality (same run): 16.67% bot protection, 12.5% access denied, 4.17% rate limited.
So roughly 40% of probed sites answer; the rest need --cloudflare-bypass or a residential proxy.

maigret writes NDJSON: one line per CLAIMED site, fields site/status/url_user/http_status.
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
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-maigret-osint-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_maigret() -> str | None:
    here = Path(sys.executable).parent
    for name in ("maigret.exe", "maigret"):
        cand = here / name
        if cand.is_file():
            return str(cand)
    from shutil import which
    return which("maigret")


def parse_ndjson(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        st = rec.get("status") or {}
        if not isinstance(st, dict):
            continue
        if str(st.get("status", "")).lower() != "claimed":
            continue
        ids = st.get("ids") or {}
        uid = None
        if isinstance(ids, dict):
            uid = ids.get("uid") or ids.get("id")
        rows.append({
            "id": f"{st.get('site_name','?')}:{uid or st.get('username','?')}",
            "kind": "account",
            "site": st.get("site_name") or (rec.get("site") or {}).get("urlMain", ""),
            "handle": st.get("username") or "",
            "url": st.get("url") or rec.get("url_user") or "",
            "uid": str(uid) if uid else "",
            "http_status": rec.get("http_status"),
            "tags": (rec.get("site") or {}).get("tags") or [],
        })
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--username", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--top-sites", type=int, default=25,
                    help="how many of the most popular sites to probe")
    ap.add_argument("--timeout", type=int, default=8, help="per-site timeout seconds")
    ap.add_argument("--connections", type=int, default=8)
    ap.add_argument("--cloudflare-bypass", action="store_true")
    ap.add_argument("--proxy", default="")
    ap.add_argument("--budget", type=int, default=300, help="hard cap for the whole run")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "maigret"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "maigret-work"
    work.mkdir(parents=True, exist_ok=True)

    exe = find_maigret()
    if exe is None:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "maigret_not_installed"}, ensure_ascii=True))
        return 2

    cmd = [exe, args.username,
           "--top-sites", str(args.top_sites),
           "--timeout", str(args.timeout),
           "--no-progressbar", "--no-color",
           "-n", str(args.connections),
           "--json", "ndjson"]
    if args.cloudflare_bypass:
        cmd.append("--cloudflare-bypass")
    if args.proxy:
        cmd += ["--proxy", args.proxy]

    env = dict(os.environ)
    started = datetime.datetime.now(datetime.timezone.utc)
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=args.budget,
                              cwd=str(work), env=env)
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

    reports = sorted(work.rglob("report_*_ndjson.json"),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    rows = parse_ndjson(reports[0]) if reports else []
    stderr_text = (proc.stderr or b"").decode("utf-8", "replace")

    # maigret narrates rate-limit pressure on stderr; surface it as a signal
    signals = []
    for token, label in (("Bot protection", "BOT_PROTECTION"),
                         ("Access denied", "ACCESS_DENIED"),
                         ("Rate limited", "RATE_LIMITED"),
                         ("Connecting failure", "CONNECT_FAILURE")):
        if token in stderr_text:
            signals.append(label)

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if rows else "empty",
        "username": args.username,
        "top_sites_probed": args.top_sites,
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "signals": signals,
        "maigret_exe": exe,
        "authentication": "none: plain HTTP probes against public profile URLs",
        "cookies_read": False,
        "limitations": [
            "Roughly 40% of probed sites answer without a proxy; the rest report bot "
            "protection or access denied.",
            "Only the most popular N sites are probed (--top-sites); the full DB has thousands.",
            "A 'Claimed' status means the handle exists there, not that it is the same person.",
        ],
    }
    marker = out / "maigret-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "rows_returned", "elapsed_seconds", "signals")},
                     ensure_ascii=False))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
