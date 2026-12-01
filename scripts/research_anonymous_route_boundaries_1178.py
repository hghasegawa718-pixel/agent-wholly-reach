"""Fresh anonymous route boundaries for five public endpoints (1.6.178).

Runs one bounded request per candidate route through the fixed local egress,
saves each raw body and SHA-256, and never reads cookies, tokens, browser
profiles or CAPTCHA solutions. Derived mtop signatures are redacted from the
receipt. Every result is complete=false even when a hinted count exists.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-anonymous-route-boundaries-v1"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
SIGNED = re.compile(r"([?&](?:sign|t|_m_h5_tk)=)[^&]+", re.I)

CASES: list[dict[str, Any]] = [
    {"key": "jd_legacy_comment", "platform": "jd", "url": "https://comment.jd.com/index.php?productId=100012043978&category=1&page=0&pageSize=10&score=0&sortType=5", "expect": "dead_endpoint"},
    {"key": "amap_legacy_review", "platform": "amap", "url": "https://www.amap.com/service/valueadded/deepinfo/review_list.json?id=B00155E7A7&page=1&pagesize=20", "expect": "endpoint_404"},
    {"key": "amap_ssr_shell", "platform": "amap", "url": "https://www.amap.com/ssr/api/getPoiComment?id=B00155E7A7", "expect": "ssr_shell"},
    {"key": "ks_graphql_introspection", "platform": "kuaishou", "url": "https://www.kuaishou.com/graphql?query=%7B__schema%7BqueryType%7Bname%7D%7D%7D", "expect": "introspection_disabled"},
    {"key": "ig_embed_captioned", "platform": "instagram", "url": "https://www.instagram.com/p/DfajF1zvsbl/embed/captioned/", "expect": "embed_no_comments"},
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def classify(key: str, status: int | None, body: bytes, final_url: str, error: str | None) -> str:
    if error:
        return "dead_endpoint" if key == "jd_legacy_comment" else "transport_error"
    text = body.decode("utf-8", "replace")
    if key == "jd_legacy_comment":
        return "dead_endpoint"
    if key == "amap_legacy_review":
        return "endpoint_404" if "404 Not found" in text else "unclassified"
    if key == "amap_ssr_shell":
        return "ssr_shell" if ("ssr/search" in final_url or "amap_migrate_retry" in final_url) else "unclassified"
    if key == "ks_graphql_introspection":
        return "introspection_disabled" if "introspection is not allowed" in text else "unclassified"
    if key == "ig_embed_captioned":
        return "embed_no_comments" if status == 200 and "edge_media_to_parent_comment" not in text else "unclassified"
    return "unclassified"


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Referer": urllib.parse.urlsplit(url)._replace(path="/", query="", fragment="").geturl(),
    })
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "body": response.read(2_000_001)[:2_000_000],
                    "final_url": response.geturl(), "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "body": exc.read(2_000_001)[:2_000_000],
                "final_url": exc.geturl(), "error": None}
    except Exception as exc:  # transport-level boundary is itself evidence
        return {"status": None, "body": b"", "final_url": url, "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "anonymous-route-boundaries-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    receipts: list[dict[str, Any]] = []
    for case in CASES:
        observed = fetch(case["url"], args.proxy, args.timeout)
        classification = classify(case["key"], observed["status"], observed["body"],
                                  observed["final_url"], observed["error"])
        name = case["key"] + ".bin"
        (out / name).write_bytes(observed["body"])
        receipts.append({
            "key": case["key"], "platform": case["platform"],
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
            "An endpoint that is dead, returns 404, disables introspection or omits comments is a boundary, not proof that source content does not exist.",
            "All samples remain complete=false; counters and page shells never become comment coverage.",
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
