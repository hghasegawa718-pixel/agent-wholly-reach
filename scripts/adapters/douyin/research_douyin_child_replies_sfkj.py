"""Read a bounded Douyin child-reply page through a keyless public signer.

The legacy v1 web reply endpoint answers with an empty body even when signed.
This adapter signs the v2 web reply endpoint through the public sfkj a_bogus
signer, then fetches it in a fresh anonymous browser context. It reads no user
cookie, token or profile, does not bypass captcha, does not rotate identity,
and never retries automatically. Synthetic visitor fields are minted locally
for each request and redacted from the saved result.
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
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import requests

HERE = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(HERE))
from research_douyin_abogus import (  # noqa: E402
    BASE_PARAMS, USER_AGENT, fetch_signed, mint_anonymous_tokens,
)

SCHEMA = "research-douyin-child-replies-sfkj-v1"
SIGNER = "https://api.sfkj.eu.cc/api/abgous"
ENDPOINT = "https://www.douyin.com/aweme/v2/web/comment/list/reply/"
REDACT = {"msToken", "verifyFp", "fp", "a_bogus"}


def redact_url(url: str) -> str:
    parts = urlsplit(url)
    query = [(k, "<REDACTED>" if k in REDACT else v) for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def build_signed_url(video_id: str, comment_id: str, cursor: int, count: int,
                     timeout: int, out: Path) -> dict[str, Any]:
    params = dict(BASE_PARAMS)
    params.update({
        "item_id": str(video_id), "comment_id": str(comment_id),
        "cursor": str(cursor), "count": str(count), "item_type": "0",
    })
    params.update(mint_anonymous_tokens())
    query = urlencode(params)
    response = requests.get(
        SIGNER,
        params={"url_search_params": query, "user_agent": USER_AGENT, "type": "reply"},
        timeout=timeout,
    )
    (out / "signer-response.json").write_bytes(response.content)
    payload = response.json() if response.status_code == 200 else {}
    signature = (payload.get("result") or {}).get("signature") if isinstance(payload, dict) else None
    if not signature:
        raise RuntimeError(f"signer_failed:{response.status_code}")
    return {
        "url": ENDPOINT + "?" + query + "&a_bogus=" + quote(signature, safe=""),
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "status": response.status_code,
        "bytes": len(response.content),
    }


def project(row: dict[str, Any]) -> dict[str, Any]:
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    return {
        "cid": row.get("cid"),
        "text": row.get("text"),
        "nickname": user.get("nickname"),
        "create_time": row.get("create_time"),
        "digg_count": row.get("digg_count"),
        "reply_count": row.get("reply_comment_total") or row.get("reply_count"),
        "is_author": row.get("is_author"),
    }


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    signed = build_signed_url(args.video_id, args.comment_id, args.cursor,
                              args.count, args.timeout, out)
    got = fetch_signed({"v2_child_replies": signed["url"]}, args.video_id,
                       timeout=args.timeout + 180)
    raw = got.get("v2_child_replies") or {}
    (out / "browser-fetch.json").write_text(
        json.dumps(got, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    comments = [project(row) for row in (raw.get("comments") or []) if isinstance(row, dict)]
    result = {
        "schema": SCHEMA,
        "collected_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": args.video_id,
        "parent_comment_id": args.comment_id,
        "endpoint": ENDPOINT,
        "signer": SIGNER,
        "signed_url_redacted": redact_url(signed["url"]),
        "signer_status": signed["status"],
        "signer_bytes": signed["bytes"],
        "signer_sha256": signed["sha256"],
        "http_status": raw.get("status"),
        "service_status_code": raw.get("status_code"),
        "total_hint": raw.get("total"),
        "has_more": raw.get("has_more"),
        "item_count": len(comments),
        "comments": comments[:args.max_items],
        "page_complete": raw.get("has_more") == 0 and len(comments) == raw.get("total"),
        "complete": False,
        "authentication": "none",
        "cookies_read": False,
        "tokens_read": False,
        "browser_profile_used": False,
        "challenge_bypass": False,
        "identity_rotation": False,
        "automatic_retries": 0,
        "limitations": [
            "Third-party keyless signer, not an official Douyin API attestation.",
            "v1 web reply endpoint still returns an empty body; only v2 produced rows in the live test.",
            "total is a service hint; nested replies of these children are a separate unbounded question.",
            "Synthetic visitor fields are minted locally for the anonymous context and redacted in this result.",
        ],
    }
    (out / "douyin-child-replies-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("schema", "service_status_code", "total_hint", "item_count", "page_complete", "complete")},
                     ensure_ascii=False))
    return 0 if result["service_status_code"] == 0 else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video-id", required=True)
    parser.add_argument("--comment-id", required=True)
    parser.add_argument("--cursor", type=int, default=0)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--max-items", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output-dir", required=True)
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())