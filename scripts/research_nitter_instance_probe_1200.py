"""One-shot anonymous probe of candidate Nitter search RSS instances.

Records HTTP state, item count, byte length and SHA-256 per instance without
saving raw bodies. Fixed egress only; no login, cookie, token, browser profile,
captcha bypass, identity rotation or retry.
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

SCHEMA = "research-nitter-instance-probe-v1"
HOSTS = [
    "nitter.mie.foundation", "nitter.mizuki.st", "nitter.netbub.com",
    "shitter.thepixora.com", "nitter.privacyredirect.com",
    "nitter.jaydenha.uk", "nitter.kareem.one",
]


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def probe(host: str, proxy: str, timeout: int) -> dict[str, Any]:
    url = f"https://{host}/search/rss?f=tweets&q=from%3ANASA"
    opener = (urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as response:
            raw, status, error = response.read(2_000_001)[:2_000_000], response.status, None
    except urllib.error.HTTPError as exc:
        raw, status, error = exc.read(2_000_001)[:2_000_000], exc.code, None
    except Exception as exc:
        raw, status, error = b"", None, type(exc).__name__
    items = raw.count(b"<item>") if status == 200 else 0
    if status == 200 and items > 0:
        kind = "RSS_OK"
    elif status is not None:
        kind = "HTTP_ERROR"
    else:
        kind = "TRANSPORT_ERROR"
    return {"host": host, "url": url, "http_status": status,
            "transport_error": error, "items": items,
            "raw_bytes": len(raw), "raw_sha256": sha(raw) if raw else None,
            "classification": kind, "raw_body_saved": False}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=12)
    args = parser.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "nitter-instance-probe-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows = [probe(host, args.proxy, args.timeout) for host in HOSTS]
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "proxy": args.proxy, "hosts": rows,
        "usable_hosts": [row["host"] for row in rows if row["classification"] == "RSS_OK"],
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": ["One bounded GET per host; 429/403 is an interface state at this egress, not proof of permanent unavailability.",
                        "Challenge bodies are hashed but not stored to avoid persisting token-bearing HTML."],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "usable": result["usable_hosts"],
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())