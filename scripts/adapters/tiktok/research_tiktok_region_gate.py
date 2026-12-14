#!/usr/bin/env python3
"""TikTok egress-region gate: separate "our exit is blocked" from "TikTok is down".

The boundary doc records that a TikTok video page redirects to
``https://www.tiktok.com/in/about`` (the regional ban page) from some exits,
while the same script reads real content from others.  That is an **egress
property**, not a platform property, and it must not be reported as a permanent
platform limit.

This adapter makes one request per route (direct and/or one explicit proxy),
records the final URL, detects the region/lock signals, and prints a verdict:

* ``REGION_BLOCKED``  final URL hits ``/in/about`` or the ban notice text,
* ``LOGIN_WALL``      login modal/redirect without the ban notice,
* ``OK``              the page rendered without either signal,
* ``TRANSPORT``       DNS/TLS/timeout before any platform answer.

No retries, no identity rotation, no cookie reading.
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
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
REGION_MARKERS = ("/in/about", "is not available in your country", "无法在你的国家",
                  "not available in your region")
LOGIN_MARKERS = ("login", "log in", "登录")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def probe(url: str, proxy: str | None, timeout: int) -> dict:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read()
            return {"ok": True, "status": resp.status, "final_url": resp.geturl(), "body": body}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "final_url": url,
                "body": exc.read() if hasattr(exc, "read") else b""}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": 0, "final_url": url, "body": b"",
                "error": type(exc).__name__}


def classify(result: dict) -> str:
    if result.get("error") or result.get("status") == 0:
        return "TRANSPORT"
    url = (result.get("final_url") or "").lower()
    text = (result.get("body") or b"")[:60000].decode("utf-8", "replace").lower()
    if any(marker in url for marker in REGION_MARKERS) or any(marker in text for marker in REGION_MARKERS):
        return "REGION_BLOCKED"
    if any(marker in text for marker in LOGIN_MARKERS) and "video" not in url:
        return "LOGIN_WALL"
    if result.get("ok"):
        return "OK"
    return f"HTTP_{result.get('status')}"


def region_of(proxy: str | None, timeout: int) -> dict:
    probe_url = "http://ip-api.com/json/?fields=status,country,countryCode,query"
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    try:
        with urllib.request.build_opener(*handlers).open(probe_url, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return {}


def run(args) -> int:
    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    routes: list[dict] = []
    plans = [("direct", None)]
    if args.proxy:
        plans.append(("proxy", args.proxy))
    for name, proxy in plans:
        result = probe(args.video_url, proxy, args.timeout)
        verdict = classify(result)
        raw = f"{name}.html"
        (out / raw).write_bytes(result.get("body") or b"")
        routes.append({
            "route": name,
            "proxy": (proxy or "").replace("//", "//").split("@")[-1] if proxy else "",
            "verdict": verdict,
            "http": result.get("status"),
            "final_url": urllib.parse.urlsplit(result.get("final_url") or "").netloc
            + urllib.parse.urlsplit(result.get("final_url") or "").path,
            "bytes": len(result.get("body") or b""),
            "sha256": sha256(result.get("body") or b""),
            "file": raw,
        })
    receipt = {
        "schema": "research-tiktok-region-gate-v1",
        "retrieved_at": now(),
        "video_url": args.video_url,
        "expect_region": args.expect_region,
        "routes": routes,
        "egress": {name: region_of(proxy, args.timeout) for name, proxy in plans},
        "verdict": routes[0]["verdict"],
        "conclusion": _conclusion(routes),
        "limitations": [
            "A REGION_BLOCKED verdict is an egress property; retry from an allowed exit before calling TikTok unavailable.",
            "One request per route, no retries and no identity rotation.",
            "No cookies or browser profiles are read.",
        ],
        "complete": False,
    }
    (out / "result.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                     encoding="utf-8")
    ok = any(r["verdict"] == "OK" for r in routes)
    receipt["ok"] = ok
    print(json.dumps(receipt, ensure_ascii=True))
    return 0 if ok else 2


def _conclusion(routes: list[dict]) -> str:
    verdicts = {r["route"]: r["verdict"] for r in routes}
    if len(verdicts) > 1 and verdicts.get("direct") == "REGION_BLOCKED" and verdicts.get("proxy") == "OK":
        return "direct exit is region-blocked but the explicit proxy reads the page: use the proxy"
    if all(v == "TRANSPORT" for v in verdicts.values()):
        return "transport failure on every route: check network/DNS before judging the platform"
    if all(v == "REGION_BLOCKED" for v in verdicts.values()):
        return "every tested exit is region-blocked: change the egress region"
    return "see per-route verdicts"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Classify TikTok egress-region blocking per route.")
    p.add_argument("--video-url", required=True)
    p.add_argument("--proxy", default=None)
    p.add_argument("--expect-region", default=None)
    p.add_argument("--timeout", type=int, default=25)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
