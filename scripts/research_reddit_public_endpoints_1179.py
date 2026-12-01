"""Fresh anonymous Reddit endpoint boundaries (1.6.179).

Four public read endpoints are requested once each through the fixed local
egress. The adapter saves each raw body and its SHA-256, reads no cookie,
token, login state or browser profile, solves no challenge, rotates no
identity, and keeps every result complete=false.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-reddit-public-endpoint-boundary-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
POST = "1xtzyoo"
CASES: list[dict[str, Any]] = [
    {"key": "www_json", "platform": "reddit",
     "url": f"https://www.reddit.com/comments/{POST}.json?limit=100&raw_json=1",
     "expect": "network_security_block"},
    {"key": "api_json", "platform": "reddit",
     "url": f"https://api.reddit.com/comments/{POST}?limit=100&raw_json=1",
     "expect": "network_security_block"},
    {"key": "old_json", "platform": "reddit",
     "url": f"https://old.reddit.com/comments/{POST}.json?limit=100",
     "expect": "html_shell_no_json"},
    {"key": "shreddit", "platform": "reddit",
     "url": f"https://www.reddit.com/svc/shreddit/comments/{POST}",
     "expect": "network_security_block"},
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def classify(status: int | None, body: bytes, error: str | None) -> str:
    if error:
        return "transport_error"
    lowered = body.lower()
    if status == 403 and (b"blocked by network security" in lowered or b"<title>blocked</title>" in lowered):
        return "network_security_block"
    if status == 200 and b"<!doctype html>" in lowered[:256] and b"welcome to reddit" in lowered[:8192]:
        return "html_shell_no_json"
    return "unclassified"

def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/html;q=0.9,*/*;q=0.8",
        "Referer": urllib.parse.urlsplit(url)._replace(path="/", query="", fragment="").geturl(),
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "body": response.read(2_000_001)[:2_000_000],
                    "final_url": response.geturl(), "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "body": exc.read(2_000_001)[:2_000_000],
                "final_url": exc.geturl(), "error": None}
    except Exception as exc:  # a transport boundary is itself evidence
        return {"status": None, "body": b"", "final_url": url, "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "reddit-public-endpoint-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []
    for case in CASES:
        observed = fetch(case["url"], args.proxy, args.timeout)
        classification = classify(observed["status"], observed["body"], observed["error"])
        name = case["key"] + ".bin"
        (out / name).write_bytes(observed["body"])
        receipts.append({
            "key": case["key"], "platform": case["platform"], "post_id": POST,
            "requested_url": case["url"], "final_url": observed["final_url"],
            "http_status": observed["status"], "transport_error": observed["error"],
            "bytes": len(observed["body"]),
            "sha256": hashlib.sha256(observed["body"]).hexdigest(),
            "raw_file": name, "classification": classification,
            "matched_expected_classification": classification == case["expect"],
        })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "proxy": args.proxy,
        "status": "ok", "receipts": receipts,
        "all_classifications_expected": all(row["matched_expected_classification"] for row in receipts),
        "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "One bounded request per endpoint at the fixed egress; transport failures are recorded, not retried.",
            "No cookie, token, signed-parameter value, browser profile, CAPTCHA solution or identity rotation is used.",
            "A 403 network-security block is an interface boundary for this egress, not proof that the discussion does not exist.",
            "All samples remain complete=false; public archive windows stay separate bounded sources.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "all_classifications_expected": result["all_classifications_expected"],
                      "receipts": [{k: row[k] for k in ("key", "classification", "http_status", "bytes", "sha256")}
                                   for row in receipts]}, ensure_ascii=False, indent=2))
    return 0 if result["all_classifications_expected"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=25)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
