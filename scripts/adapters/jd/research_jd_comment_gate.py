"""Record the anonymous JD product-comment boundary from the site's own browser.

A public JD item page issues a signed ``getLegoWareDetailComment`` request. An
anonymous fresh browser is used to observe that site-issued request and its
response. Signed parameters (h5st, uuid, x-api-eid-token, t) are redacted before
bytes are saved. No cookie, token, browser profile, challenge solution or
identity rotation is used. The result is always complete=false.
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
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-jd-comment-gate-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
SKU = re.compile(r"^\d{6,20}$")
COMMENT_MARKERS = ("getLegoWareDetailComment", "getCommentList", "productPageComments", "productCommentSummaries")
SIGNED = re.compile(r"(h5st|uuid|x-api-eid-token|t|loginType|build)=([^&\"\'\s]+)", re.I)
FREQ_MARKERS = ("pc-frequent-pro", "PC频控页", "The Request Forbidden", "频繁", "403")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(text: str) -> str:
    return SIGNED.sub(lambda m: m.group(1) + "=<redacted>", text or "")


def classify(body: str, status: int | None, final_url: str) -> str:
    if any(marker in body for marker in FREQ_MARKERS) or any(marker in final_url for marker in ("pc-frequent-pro", "passport", "login")):
        return "frequency_control_or_login_gate"
    if status == 403 or status == 444:
        return "signed_endpoint_forbidden"
    if status == 200 and ("comments" in body or "commentList" in body):
        return "public_comment_response"
    return "unclassified"


def capture(sku: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    task = {
        "url": f"https://item.jd.com/{sku}.html",
        "persist": False, "headless": True, "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000, "proxy": proxy,
        "captureNetwork": {
            "requests": True,
            "urlIncludes": list(COMMENT_MARKERS),
            "maxEntries": 20, "maxBodyBytes": 1_000_000,
        },
        "actions": [{"type": "wait", "ms": 9000}],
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


def run(args: argparse.Namespace) -> int:
    sku = (args.sku or "").strip()
    if not SKU.fullmatch(sku):
        raise ValueError("invalid_public_sku")
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "jd-comment-gate-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    browser = capture(sku, args.proxy, args.timeout)
    final_url = sanitize(browser.get("url", ""))
    receipts: list[dict[str, Any]] = []
    classifications: list[str] = []
    for index, net in enumerate(browser.get("network") or []):
        url = sanitize(net.get("url", ""))
        body = sanitize(net.get("body") or "")
        classification = classify(body, net.get("status"), final_url)
        classifications.append(classification)
        path = out / f"jd-comment-api-{index + 1}.txt"
        path.write_text(body, encoding="utf-8", errors="replace")
        receipts.append({
            "url": url, "http_status": net.get("status"),
            "bytes": len(body.encode("utf-8")), "raw_file": path.name,
            "raw_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "classification": classification,
        })
    classifications = classifications or ["no_api_response"]
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "sku": sku,
        "status": "ok" if receipts else "failed",
        "classification": classifications[0],
        "receipts": receipts, "final_url": final_url,
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "automatic_retries": 0, "challenge_solved": False,
        "limitations": [
            "Only the public item page's own anonymous request is observed; no replay with a different identity is attempted.",
            "Signed values are redacted before any byte is saved; no cookie, token or profile is read.",
            "A signed endpoint that returns 403 or a frequency page is a boundary for anonymous collection, not proof that the comments do not exist.",
            "complete stays false; counts or titles never equal comment coverage.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "classification", "receipts")}, ensure_ascii=True))
    return 0 if receipts else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sku", required=True)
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
