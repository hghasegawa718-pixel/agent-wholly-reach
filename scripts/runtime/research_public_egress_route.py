"""Probe direct and optional local anonymous proxy routes for public URLs.

The proxy is ordinary egress configuration supplied by the caller. This tool
never reads user cookies, tokens, browser profiles or credentials, never solves
captchas and never rotates identity. Only status, byte count, latency bucket
and SHA-256 are persisted; the proxy endpoint is hashed, not written.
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

import argparse, datetime, hashlib, json, time, urllib.error, urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-public-egress-route-v1"


def sha(raw: bytes | str) -> str:
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    return hashlib.sha256(data).hexdigest()


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = [urllib.request.ProxyHandler({})]
    if proxy:
        handlers = [urllib.request.ProxyHandler({"http": proxy, "https": proxy})]
    opener = urllib.request.build_opener(*handlers)
    started = time.monotonic()
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with opener.open(request, timeout=timeout) as response:
            raw = response.read()
            return {"status": response.status, "bytes": len(raw),
                    "sha256": sha(raw), "latency_ms": int((time.monotonic() - started) * 1000),
                    "error": None}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return {"status": exc.code, "bytes": len(raw), "sha256": sha(raw),
                "latency_ms": int((time.monotonic() - started) * 1000),
                "error": "http_error"}
    except Exception as exc:
        return {"status": None, "bytes": 0, "sha256": sha(b""),
                "latency_ms": int((time.monotonic() - started) * 1000),
                "error": type(exc).__name__}


def choose_route(direct: dict[str, Any], proxied: dict[str, Any] | None) -> str:
    if isinstance(direct.get("status"), int) and 200 <= direct["status"] < 300:
        return "direct"
    if proxied and isinstance(proxied.get("status"), int) and 200 <= proxied["status"] < 300:
        return "proxy"
    return "none"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--proxy", default="", help="Optional http(s)://host:port anonymous egress")
    parser.add_argument("--timeout", type=int, default=12)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "egress-route.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True)
    direct = fetch(args.url, None, args.timeout)
    proxied = fetch(args.url, args.proxy or None, args.timeout) if args.proxy else None
    selected = choose_route(direct, proxied)
    result = {
        "schema": SCHEMA, "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "url": args.url, "direct": direct, "proxied": proxied,
        "selected_route": selected,
        "proxy_configured": bool(args.proxy),
        "proxy_endpoint_sha256": sha(args.proxy) if args.proxy else None,
        "constraints": "Anonymous egress only; no login, cookie, token, profile, captcha or identity rotation.",
        "note": "A local proxy is egress configuration. Pass it via --proxy to the platform adapter after this probe.",
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "url": args.url,
                      "direct_status": direct.get("status"),
                      "proxy_status": proxied.get("status") if proxied else None,
                      "selected_route": selected}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
