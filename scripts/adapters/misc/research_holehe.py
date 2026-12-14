"""Email registration OSINT via holehe.

LICENCE NOTE — read before editing this file.
  holehe is GPLv3 (github.com/megadose/holehe); this bundle is MIT. GPLv3 is copyleft, so
  holehe's source must NOT be copied or vendored into this package. This adapter only
  shells out to the `holehe` console script, which keeps the two works separate.

Measured 2026-11-29 against holehe 1.61 with no account:
    support@github.com -> 123 sites, 0 registrations, 5s
    test@gmail.com     -> 123 sites, 2 registrations (adobe.com, amazon.com), 8s

holehe writes a CSV next to the cwd: holehe_<ts>_<email>_results.csv with columns
  name,domain,method,frequent_rate_limit,rateLimit,exists,emailrecovery,phoneNumber,others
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
import csv
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-holehe-email-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_holehe() -> str | None:
    here = Path(sys.executable).parent
    for name in ("holehe.exe", "holehe"):
        cand = here / name
        if cand.is_file():
            return str(cand)
    from shutil import which
    return which("holehe")


def parse_csv(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.is_file():
        return rows
    with path.open(encoding="utf-8", errors="replace", newline="") as fh:
        for rec in csv.DictReader(fh):
            rows.append({
                "id": rec.get("domain") or rec.get("name") or "",
                "kind": "account",
                "site": rec.get("name") or "",
                "domain": rec.get("domain") or "",
                "method": rec.get("method") or "",
                "exists": str(rec.get("exists", "")).strip().lower() == "true",
                "rate_limited": str(rec.get("rateLimit", "")).strip().lower() == "true",
                "email_recovery": rec.get("emailrecovery") or "",
                "phone": rec.get("phoneNumber") or "",
                "others": rec.get("others") or "",
            })
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--email", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--only-used", action="store_true",
                    help="keep only sites where the email is registered")
    ap.add_argument("--no-color", action="store_true", default=True)
    ap.add_argument("--budget", type=int, default=180)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if getattr(args, "check", False):
        import shutil as _sh
        tool = "holehe"
        found = _sh.which(tool) or _sh.which(tool + ".exe")
        print(f"{tool}: {'OK' if found else 'NEED_SETUP'} {found or ''}")
        return 0

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / "holehe-work"
    work.mkdir(parents=True, exist_ok=True)

    exe = find_holehe()
    if exe is None:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "holehe_not_installed"}, ensure_ascii=True))
        return 2

    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    cmd = [exe, args.email, "--csv"]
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

    csvs = sorted(work.glob("*_results.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    all_rows = parse_csv(csvs[0]) if csvs else []
    checked = len(all_rows)
    used = [r for r in all_rows if r["exists"]]
    limited = [r for r in all_rows if r["rate_limited"]]
    rows = used if args.only_used else all_rows

    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if all_rows else "empty",
        "email": args.email,
        "sites_checked": checked,
        "sites_registered": len(used),
        "sites_rate_limited": len(limited),
        "items": rows,
        "rows_returned": len(rows),
        "stop_reason": "OK" if all_rows else "EMPTY",
        "elapsed_seconds": round(elapsed, 1),
        "holehe_exe": exe,
        "authentication": "none: holehe probes each site's public register/password-recovery flow",
        "cookies_read": False,
        "licence_note": ("holehe is GPLv3; this adapter calls its CLI and never copies its "
                         "source into this MIT package"),
        "limitations": [
            "A hit means the email can be used on that site, not that the account is active.",
            "Rate-limited sites report neither a hit nor a miss (see sites_rate_limited).",
            "The email is sent to ~123 third parties during a run; treat the run itself as a "
            "disclosure.",
        ],
    }
    marker = out / "holehe-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "sites_checked", "sites_registered",
                                                "sites_rate_limited", "elapsed_seconds")},
                     ensure_ascii=True))
    return 0 if all_rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
