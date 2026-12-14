"""Record bounded anonymous egress evidence for public research endpoints.

The probe issues one plain GET per caller-selected URL, saves the raw body and
an HTTP/error classification with SHA-256. It never sends credentials, login
state, cookies, tokens or browser profile data, makes no automatic retry, and
does not bypass challenges. A timeout or error is evidence about the current
egress only, never proof that a platform is permanently unavailable.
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
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCHEMA = "research-egress-boundary-v1"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def probe(url: str, timeout: int, opener: Any = None) -> dict[str, Any]:
    if not url.startswith(("https://", "http://")):
        raise ValueError("http_or_https_url_required")
    if not 5 <= timeout <= 120:
        raise ValueError("timeout_5_120_required")
    request = Request(url, headers={"User-Agent": USER_AGENT,
                                    "Accept": "application/json, text/html;q=0.9, */*;q=0.8"})
    open_fn = opener.open if opener is not None else urlopen
    try:
        with open_fn(request, timeout=timeout) as response:
            raw = response.read(1_000_001)[:1_000_000]
            return {"http_status": response.status, "raw": raw, "error": None,
                    "bytes": len(raw)}
    except HTTPError as exc:
        raw = exc.read(65_537)[:65_536]
        return {"http_status": exc.code, "raw": raw,
                "error": {"type": "HTTPError", "message": str(exc.reason)[:200]},
                "bytes": len(raw)}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"",
                "error": {"type": type(exc).__name__, "message": str(exc)[:200]},
                "bytes": 0}


def run(args: argparse.Namespace, opener: Any = None) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "egress-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    checks: list[dict[str, Any]] = []
    for index, url in enumerate(args.url, 1):
        result = probe(url, args.timeout, opener)
        name = f"probe-{index}.bin"
        (out / name).write_bytes(result["raw"])
        digest = hashlib.sha256(result["raw"]).hexdigest()
        checks.append({"url": url, "http_status": result["http_status"],
                       "error": result["error"], "bytes": result["bytes"],
                       "sha256": digest, "raw_file": name})
    document = {
        "schema": SCHEMA, "created_at": utc_now(), "status": "ok",
        "case_name": args.case_name, "checks": checks,
        "automatic_retries": 0,
        "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_used": False,
        "challenge_bypass": False,
        "complete": False,
        "limitations": [
            "Results describe this egress at the recorded time only.",
            "Timeouts and HTTP errors are not proof of permanent platform unavailability.",
            "No credential, login state, browser profile or challenge solution is used.",
        ],
    }
    marker.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "case_name": args.case_name,
                      "checks": len(checks), "statuses": [c["http_status"] for c in checks]},
                     ensure_ascii=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case-name", required=True)
    p.add_argument("--url", action="append", required=True)
    p.add_argument("--output-dir", required=True)
    p.add_argument("--timeout", type=int, default=25)
    args = p.parse_args(argv)
    try:
        return run(args)
    except (ValueError, UnicodeDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)[:200]}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
