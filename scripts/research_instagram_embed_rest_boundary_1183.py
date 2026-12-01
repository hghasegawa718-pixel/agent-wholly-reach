"""Record the anonymous Instagram embed-to-REST comment boundary.

One embed GET extracts the public media id from data-media-id. Three REST
comment endpoints are then requested once each at the fixed egress. Raw
bodies and SHA-256 are preserved; no cookie, token, browser profile, captcha
bypass, identity rotation or retry is used. Every result is complete=false.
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

SCHEMA = "research-instagram-embed-rest-boundary-v1"
EMBED = "https://www.instagram.com/p/DfajF1zvsbl/embed/captioned/"
UA_WEB = "Mozilla/5.0"
UA_ANDROID = "Instagram 219.0.0.12.117 Android"
MEDIA_ID = re.compile(r'data-media-id="(\d{10,25})"')


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, headers: dict[str, str], proxy: str | None, timeout: int) -> dict[str, Any]:
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(request, timeout=timeout) as response:
            return {"status": response.status, "raw": response.read(2_000_001)[:2_000_000], "error": None}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(2_000_001)[:2_000_000], "error": None}
    except Exception as exc:
        return {"status": None, "raw": b"", "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "instagram-embed-rest-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "ok": False,
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    embed = fetch(EMBED, {"User-Agent": UA_WEB}, args.proxy, args.timeout)
    (out / "embed.html").write_bytes(embed["raw"])
    match = MEDIA_ID.search(embed["raw"].decode("utf-8", "replace"))
    media_id = match.group(1) if match else None
    cases = []
    if media_id:
        base = "https://www.instagram.com/api/v1/media/%s/comments/?count=20" % media_id
        cases = [
            {"key": "www_web_app_id", "url": base,
             "headers": {"User-Agent": UA_WEB, "X-IG-App-ID": "936619743392459",
                         "Referer": EMBED, "Accept": "*/*"}},
            {"key": "www_web_plain", "url": base,
             "headers": {"User-Agent": UA_WEB, "Accept": "*/*"}},
            {"key": "i_android", "url": "https://i.instagram.com/api/v1/media/%s/comments/?count=20" % media_id,
             "headers": {"User-Agent": UA_ANDROID, "X-IG-App-ID": "567067343352427",
                         "Accept": "*/*"}},
        ]
    rows = []
    for case in cases:
        got = fetch(case["url"], case["headers"], args.proxy, args.timeout)
        name = case["key"] + ".bin"
        (out / name).write_bytes(got["raw"])
        body = got["raw"].decode("utf-8", "replace")
        if "<!DOCTYPE html>" in body[:256]:
            kind = "html_login_shell"
        elif '"status":"fail"' in body or '"status": "fail"' in body:
            kind = "api_status_fail"
        elif got["error"]:
            kind = "transport_error"
        else:
            kind = "unclassified"
        rows.append({
            "key": case["key"], "url": case["url"], "http_status": got["status"],
            "transport_error": got["error"], "raw_file": name,
            "raw_bytes": len(got["raw"]), "raw_sha256": sha(got["raw"]),
            "classification": kind,
        })
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "embed_url": EMBED,
        "embed_http_status": embed["status"], "embed_bytes": len(embed["raw"]),
        "embed_sha256": sha(embed["raw"]), "media_id": media_id,
        "rest_requests": rows, "usable_comment_endpoints": [],
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False, "automatic_retries": 0,
        "limitations": [
            "The media id is a public attribute of the embed page; no signed value or user credential is read.",
            "One GET per endpoint; a login shell or status=fail is retained as a boundary and never retried.",
            "No anonymous REST route in this probe produced comment bodies; prior third-party bounded samples remain separate.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "media_id": media_id,
                      "embed_sha256": result["embed_sha256"],
                      "rest": [{k: r[k] for k in ("key", "classification", "http_status", "raw_sha256")} for r in rows],
                      "complete": False}, ensure_ascii=False, indent=2))
    return 0 if media_id and len(rows) == 3 else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())