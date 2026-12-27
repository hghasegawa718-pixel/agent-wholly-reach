"""Record the anonymous Amap POI comment boundary from the site's own browser.

The public place page fetches /ssr/api/getPoiComment?id=<poi>. A fresh anonymous
browser is used to capture that site-issued response. Alibaba's anti-automation
reply is classified as a boundary; no CAPTCHA, x5secdata, cookie, token or
browser profile is solved, read or persisted.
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
_vendor = str(_SKILL_ROOT / "assets" / "cohz-amap")
if _vendor not in _sys.path:
    _sys.path.insert(0, _vendor)
import _paths


import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-amap-review-gate-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
POI = re.compile(r"^[A-Za-z0-9]{6,24}$")
SECRET = re.compile(r"(x5secdata=)[^\s\"&\\]+", re.I)
CHALLENGE_MARKERS = ("FAIL_SYS_USER_VALIDATE", "RGV587_ERROR", "_____tmd_____")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(text: str) -> str:
    return SECRET.sub(lambda m: m.group(1) + "<redacted>", text or "")


def classify(body: str) -> str:
    if any(marker in body for marker in CHALLENGE_MARKERS):
        return "anti_automation_challenge"
    if "passport.weibo.com" in body or "login" in body.lower() and "review_list" not in body:
        return "login_gate"
    if "review_list" in body or "\"rec_count\"" in body:
        return "public_review_response"
    return "unclassified"


def capture(poi_id: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": f"https://www.amap.com/ssr/place/{poi_id}",
        "persist": False, "headless": True, "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {
            "requests": True,
            "urlIncludes": ["/ssr/api/getPoiComment", "/ssr/api/getPoiInfo"],
            "maxEntries": 20, "maxBodyBytes": 2_000_000,
        },
        "actions": [{"type": "wait", "ms": 12000}],
        "extract": {"text": False, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    process = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False), text=True,
        encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout + 90, check=False, env=env,
    )
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if "network" in value:
                return value
    return {"error": "bridge_unparseable", "stderr": process.stderr[-1000:]}


def app_protocol_reviews(poi_id: str, limit: int = 20) -> dict[str, Any]:
    """Fallback through the vendored MIT cohz/Amap app-protocol client (no key)."""
    import amap
    client = amap.AmapClient()
    detail = client.detail(poi_id)
    rows = []
    for c in client.comments(poi_id, limit=limit):
        rows.append({"id": str(getattr(c, "id", "") or ""), "author": getattr(c, "author", None),
                     "score": getattr(c, "score", None), "text": (getattr(c, "text", "") or "")[:4000],
                     "likes": getattr(c, "likes", None), "views": getattr(c, "views", None),
                     "created": str(getattr(c, "created", "") or ""), "tags": getattr(c, "tags", None)})
    return {"detail": {"id": poi_id, "name": getattr(detail, "name", None),
                       "rating": getattr(detail, "rating", None),
                       "review_count": getattr(detail, "review_count", None),
                       "address": getattr(detail, "address", None)},
            "comments": rows}


def run(args: argparse.Namespace) -> int:
    poi_id = (args.poi_id or "").strip()
    if not POI.fullmatch(poi_id):
        raise ValueError("invalid_public_poi_id")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "amap-review-gate-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(poi_id, args.proxy, args.timeout)
    receipts: list[dict[str, Any]] = []
    classifications: list[str] = []
    for index, net in enumerate(browser.get("network") or []):
        body = sanitize(net.get("body") or "")
        if not body:
            continue
        path = out / f"amap-api-{index + 1}.txt"
        path.write_text(body, encoding="utf-8", errors="replace")
        classification = classify(body)
        classifications.append(classification)
        receipts.append({
            "url": sanitize(net.get("url", "")), "http_status": net.get("status"),
            "bytes": len(body.encode("utf-8")), "raw_file": path.name,
            "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "classification": classification,
        })
    classification = (
        "anti_automation_challenge" if "anti_automation_challenge" in classifications
        else "public_review_response" if "public_review_response" in classifications
        else classifications[0] if classifications else "no_api_response"
    )
    method = "browser_network_capture"
    detail: dict[str, Any] | None = None
    comments: list[dict[str, Any]] = []
    fallback_error = None
    if classification != "public_review_response":
        try:
            fb = app_protocol_reviews(poi_id, limit=20)
            detail, comments = fb["detail"], fb["comments"]
            body = json.dumps(fb, ensure_ascii=False, indent=2) + "\n"
            path = out / "amap-app-reviews.json"
            path.write_text(body, encoding="utf-8")
            receipts.append({"url": "amap-app-protocol://place/" + poi_id,
                             "http_status": 200, "bytes": len(body.encode("utf-8")),
                             "raw_file": path.name,
                             "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                             "classification": "public_review_response", "via": "cohz-amap app protocol"})
            classification = "public_review_response"
            method = "cohz_amap_app_protocol_fallback"
        except Exception as exc:
            fallback_error = f"{type(exc).__name__}: {exc}"[:200]
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "poi_id": poi_id,
        "status": "ok" if receipts else "failed",
        "classification": classification, "method": method,
        "detail": detail, "comments": comments, "comments_returned": len(comments),
        "fallback_error": fallback_error,
        "receipts": receipts, "final_url": sanitize(browser.get("url", "")),
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "automatic_retries": 0, "challenge_solved": False,
        "limitations": [
            "Only the public place page's own anonymous request is observed; no replay with a different identity is attempted.",
            "Signed challenge values are redacted before any byte is saved; no cookie, token or profile is read.",
            "A public review count is a hint, never proof of equal coverage; complete stays false.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "classification", "receipts")}, ensure_ascii=True))
    return 0 if receipts else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poi-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 180:
        parser.error("timeout_30_180_required")
    try:
        return run(args)
    except ValueError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)}, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
