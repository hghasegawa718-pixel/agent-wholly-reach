"""One-shot anonymous probe of public Piped comment API instances.

Records HTTP state, byte length and SHA-256 for each candidate without saving
raw challenge bodies. No login, cookie, token, browser profile, CAPTCHA bypass,
identity rotation or automatic retry is used.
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

SCHEMA = "research-piped-instance-probe-v1"
HOSTS = [
    "p-api.lunar.icu", "api.piped.yt", "pipedapi-libre.kavin.rocks",
    "piped-backend.seitan-ayoub.lol", "api.piped.private.coffee",
    "pipedapi.ducks.party", "pipedapi.kavin.rocks",
    "pipedapi.adminforge.de", "pipedapi.r4fo.com",
    "pipedapi.leptons.xyz", "pipedapi.drgns.space",
]


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def probe(host: str, proxy: str, timeout: int) -> dict[str, Any]:
    url = f"https://{host}/comments/dQw4w9WgXcQ"
    opener = (urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy})) if proxy else urllib.request.build_opener())
    try:
        with opener.open(urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as response:
            raw = response.read(2_000_001)[:2_000_000]
            status, error = response.status, None
    except urllib.error.HTTPError as exc:
        raw, status, error = exc.read(2_000_001)[:2_000_000], exc.code, None
    except Exception as exc:
        raw, status, error = b"", None, type(exc).__name__
    if status == 200:
        try:
            payload = json.loads(raw)
            kind = "COMMENTS_OK" if isinstance(payload, dict) and isinstance(payload.get("comments"), list) else "UNCLASSIFIED"
            rows = len(payload.get("comments") or []) if isinstance(payload, dict) else 0
        except Exception:
            kind, rows = "UNCLASSIFIED", 0
    elif status is not None:
        kind, rows = "HTTP_ERROR", 0
    else:
        kind, rows = "TRANSPORT_ERROR", 0
    return {"host": host, "url": url, "http_status": status, "transport_error": error,
            "raw_bytes": len(raw), "raw_sha256": sha(raw) if raw else None,
            "classification": kind, "comment_rows": rows, "raw_body_saved": False}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=12)
    args = parser.parse_args(argv)
    out = Path(args.output_dir).resolve()
    marker = out / "piped-instance-probe-result.json"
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
        "usable_hosts": [row["host"] for row in rows if row["classification"] == "COMMENTS_OK"],
        "complete": False, "cookies_read": False, "tokens_read": False,
        "browser_profile_read": False, "challenge_solved": False,
        "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "One bounded GET per host; a failed probe is an interface state, not proof of permanent absence.",
            "Challenge bodies are hashed but not stored to avoid persisting token-bearing HTML.",
            "Search results were used only to nominate candidates; each state comes from direct anonymous probing.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "usable": result["usable_hosts"],
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())