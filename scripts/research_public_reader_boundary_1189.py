"""Fresh anonymous boundary receipts for X, WeChat comments and FxTwitter.

One GET per public URL at the fixed egress; raw bodies and SHA-256 are kept.
No login, cookie, token, browser profile, captcha bypass, identity rotation
or retry is used. Every case stays complete=false.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-public-reader-boundary-v1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"
WX_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 "
         "Mobile/15E148 MicroMessenger/8.0.40 NetType/WIFI")
CASES: list[dict[str, Any]] = [
    {"key": "jina_tumblr_bare_post", "url": "https://r.jina.ai/https://www.tumblr.com/post/802394382071365632", "ua": UA, "expect": "READER_NOT_FOUND"},
    {"key": "jina_douban_topic_root", "url": "https://r.jina.ai/https://www.douban.com/group/topic/", "ua": UA, "expect": "READER_NOT_FOUND"},
    {"key": "jina_zhihu_question", "url": "https://r.jina.ai/https://www.zhihu.com/question/543841577", "ua": UA, "expect": "VERIFICATION_SHELL"},
    {"key": "x_nitter_google", "url": "https://nitter.kareem.one/search/rss?f=tweets&q=from%3AGoogle", "ua": UA, "expect": "RATE_LIMITED"},
    {"key": "x_nitter_nvidia", "url": "https://nitter.kareem.one/search/rss?f=tweets&q=from%3ANVIDIA", "ua": UA, "expect": "RATE_LIMITED"},
    {"key": "x_nitter_deepmind", "url": "https://nitter.kareem.one/search/rss?f=tweets&q=from%3ADeepMind", "ua": UA, "expect": ["RATE_LIMITED", "HTTP_404"]},
]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def classify(status: int | None, body: bytes, error: str | None) -> str:
    if error:
        return "TRANSPORT_ERROR"
    text = body.decode("utf-8", "replace")
    if status == 429:
        return "RATE_LIMITED"
    if status == 200 and ("Title: Not found" in text or "Target URL returned error 404" in text):
        return "READER_NOT_FOUND"
    if status == 200 and ("Verification" in text or "\u9a8c\u8bc1" in text[:2000]):
        return "VERIFICATION_SHELL"
    if status == 200 and b"<rss" in body[:256] and b"<item>" in body:
        return "RSS_OK"
    if status == 404:
        return "HTTP_404_JSON" if b'"code":404' in body else "HTTP_404"
    return "UNCLASSIFIED"


def fetch(url: str, ua: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "raw": response.read(2_000_001)[:2_000_000], "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(2_000_001)[:2_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "public-reader-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in CASES:
        got = fetch(case["url"], case["ua"], args.proxy, args.timeout)
        kind = classify(got["status"], got["raw"], got["error"])
        name = case["key"] + ".bin"
        (out / name).write_bytes(got["raw"])
        rows.append({
            "key": case["key"], "url": case["url"], "http_status": got["status"],
            "transport_error": got["error"], "raw_file": name,
            "raw_bytes": len(got["raw"]),
            "raw_sha256": hashlib.sha256(got["raw"]).hexdigest(),
            "classification": kind, "matched_expected": (kind in case["expect"] if isinstance(case["expect"], list) else kind == case["expect"]),
        })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "proxy": args.proxy,
        "receipts": rows, "all_expected": all(row["matched_expected"] for row in rows),
        "usable_comment_sources": [], "complete": False,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "One bounded request per URL at the fixed egress; 429, verification shells and 404 are interfaces, not proof of absence.",
            "No cookie, token, browser profile, captcha solution or identity rotation is used.",
            "Existing bounded third-party samples stay separate evidence; no full tree is claimed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "all_expected": result["all_expected"],
                      "receipts": [{k: r[k] for k in ("key", "classification", "http_status", "raw_sha256")}
                                   for r in rows], "complete": False}, ensure_ascii=False, indent=2))
    return 0 if result["all_expected"] else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
