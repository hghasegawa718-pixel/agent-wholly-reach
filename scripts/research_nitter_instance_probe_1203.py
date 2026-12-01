"""One-shot anonymous probe of Nitter search RSS instances found by public search.

Records HTTP state, item count, byte length and SHA-256 per instance without
saving raw bodies. Fixed egress only; no login, cookie, token, browser profile,
CAPTCHA bypass, identity rotation or retry.
"""
from __future__ import annotations
import os

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import research_nitter_public as nip  # noqa: E402

SCHEMA = "research-nitter-instance-probe-v1"
HOSTS = [
    "xnologin.com", "nitter.meowing.monster", "nitter.xitter.cc",
    "shi.meowing.de", "nitter.tiekoetter.com", "nitter.ip6arpa.uk",
    "goyimx.com", "xitter.gq", "teapaw.org", "teapawt.org",
    "nitter.gq", "xitter.cf", "teapawt.net", "nitter.r4fo.com",
    "nitter.catsarch.com", "nt.vern.cc", "nitter.anoxinon.de",
    "nitter.fullex.fr", "nitter.wisq.net", "nitter6.kabii.moe",
    "nitter.mie.foundation", "nitter.mizuki.st",
]


def probe(host: str, proxy: str, timeout: int) -> dict[str, Any]:
    url = f"https://{host}/search/rss?f=tweets&q=from%3NASA"
    opener = nip.make_opener(proxy, False)
    try:
        fetched = nip.fetch(url, opener, timeout)
        raw = fetched["raw"]
        status = fetched.get("status")
        classification = nip.classify_error(fetched, raw.decode("utf-8", "replace"))
        items = len(nip.parse_rss(raw)) if status == 200 and classification is None else 0
        error = None
    except Exception as exc:
        raw, status, classification, items, error = b"", None, "TRANSPORT_ERROR", 0, type(exc).__name__
    if classification is None and status == 200 and items > 0:
        kind = "RSS_OK"
    elif classification is None and status is not None:
        kind = "HTTP_ERROR"
    else:
        kind = classification or "TRANSPORT_ERROR"
    return {
        "host": host, "url": url, "http_status": status,
        "transport_error": error, "items": items,
        "raw_bytes": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
        "classification": kind, "raw_body_saved": False,
    }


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
        "limitations": [
            "One bounded GET per host; 429/403 is an interface state at this egress, not proof of permanent unavailability.",
            "Challenge bodies are hashed but not stored to avoid persisting token-bearing HTML.",
            "Search results were used only to nominate candidates; each observed state comes from direct anonymous probing.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "usable": result["usable_hosts"],
                      "complete": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())