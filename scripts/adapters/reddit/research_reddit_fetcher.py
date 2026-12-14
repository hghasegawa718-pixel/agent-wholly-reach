"""Plan one audited reddit.fetcher.sh licensed call; no automatic payment.

The default mode is offline: it reads the bundled official AI catalog,
documentation and the anonymous 402 receipt. Only an explicit --send with a
user-provided FETCHER_REDDIT_API_KEY makes a single GET; x402 automatic
on-chain payment is deliberately not implemented. No login, Cookie, token,
browser profile or identity rotation is used or stored.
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
from pathlib import Path
from typing import Any

import requests

SCHEMA = "research-reddit-fetcher-licensed-v1"
BASE_URL = "https://reddit.fetcher.sh"
KEY_ENV = "FETCHER_REDDIT_API_KEY"
ASSET_DIR = (_SKILL_ROOT / "assets" /
             "reddit-fetcher-contract-1.6.128")

# Gap -> documented endpoint and required path/query parameters.
GAPS: dict[str, dict[str, Any]] = {
    "reddit_post": {
        "path": "/api/post/{id}", "required": ("id",),
        "optional": (), "default_query": {},
    },
    "reddit_comments": {
        "path": "/api/post/{id}/comments", "required": ("id",),
        "optional": ("sort", "limit", "after"),
        "default_query": {"sort": "top", "limit": 100},
    },
    "reddit_comment_replies": {
        "path": "/api/post/{id}/comments/{commentId}/replies",
        "required": ("id", "commentId"),
        "optional": ("sort", "limit", "after"),
        "default_query": {"sort": "top", "limit": 100},
    },
    "reddit_search_post": {
        "path": "/api/search/post", "required": ("q",),
        "optional": ("sort", "limit", "after", "subreddit"),
        "default_query": {"sort": "relevance", "limit": 25},
    },
    "reddit_subreddit_posts": {
        "path": "/api/subreddit/{name}/posts", "required": ("name",),
        "optional": ("sort", "limit", "after"),
        "default_query": {"sort": "hot", "limit": 25},
    },
    "reddit_user_comments": {
        "path": "/api/user/{username}/comments", "required": ("username",),
        "optional": ("sort", "limit", "after"),
        "default_query": {"sort": "new", "limit": 25},
    },
}

SORTS = {"best", "top", "new", "controversial", "old", "qa"}
SEARCH_SORTS = {"relevance", "top", "new", "comments"}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def load_bundle() -> tuple[dict[str, str], dict[str, str]]:
    texts: dict[str, str] = {}
    digests: dict[str, str] = {}
    for name in ("ai-catalog.json", "index.md", "llms.txt",
                 "post-comments-402.http.txt"):
        raw = (ASSET_DIR / name).read_bytes()
        texts[name] = raw.decode("utf-8")
        digests[name] = sha256_bytes(raw)
    catalog = json.loads(texts["ai-catalog.json"])
    if catalog.get("host", {}).get("identifier") != "did:web:reddit.fetcher.sh":
        raise ValueError("unexpected_official_catalog_identity")
    return texts, digests


def parse_params(items: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError("--param must be KEY=VALUE")
        key, value = item.split("=", 1)
        if not key:
            raise ValueError("--param key must not be empty")
        result[key] = value
    return result


def build_plan(gap: str, params: dict[str, str], digests: dict[str, str]
               ) -> dict[str, Any]:
    contract = GAPS[gap]
    required = list(contract["required"])
    optional = list(contract["optional"])
    missing = [name for name in required if name not in params]
    unknown = sorted(set(params) - set(required) - set(optional))
    path = contract["path"]
    for name in required:
        if name in params:
            path = path.replace("{" + name + "}", str(params[name]))
    query: dict[str, Any] = dict(contract["default_query"])
    for name in optional:
        if name in params:
            query[name] = params[name]
    if "sort" in query and gap != "reddit_search_post" and query["sort"] not in SORTS:
        raise ValueError("unsupported_sort:" + str(query["sort"]))
    if gap == "reddit_search_post" and "sort" in query and query["sort"] not in SEARCH_SORTS:
        raise ValueError("unsupported_search_sort:" + str(query["sort"]))
    if "limit" in query:
        try:
            limit = int(query["limit"])
        except (TypeError, ValueError) as exc:
            raise ValueError("limit_must_be_integer") from exc
        if not 1 <= limit <= 100:
            raise ValueError("limit_must_be_1_to_100")
        query["limit"] = limit
    url = BASE_URL + path
    if query:
        url += "?" + "&".join(f"{k}={requests.utils.quote(str(v), safe='')}"
                              for k, v in sorted(query.items()))
    return {
        "schema": SCHEMA,
        "status": "planned" if not missing and not unknown else "incomplete",
        "planned_at": utc_now(),
        "gap": gap,
        "provider": "reddit.fetcher.sh",
        "documented_price_usd_per_call": 0.002,
        "payment_options": ["x402 USDC", "prepaid Bearer key"],
        "automatic_x402_payment": False,
        "method": "GET",
        "url": url,
        "missing_required": missing,
        "unknown_params": unknown,
        "authentication": "user_provided_prepaid_bearer_key" if not missing else None,
        "credential_environment_variable": KEY_ENV,
        "credential_in_package": False,
        "cookies_read": False,
        "platform_login": "none",
        "challenge_bypass": False,
        "automatic_retries": 0,
        "licensed_route": True,
        "anonymous": False,
        "complete": False,
        "contract_sha256": digests,
        "anonymous_probe": {
            "url": BASE_URL + "/api/post/1xtzyoo/comments?limit=2",
            "http_status": 402,
            "receipt": "post-comments-402.http.txt",
            "note": "Anonymous call returns a payment challenge; no free tier was found.",
        },
        "limitations": [
            "Planning is offline and makes no network request.",
            "This is a paid third-party route; --send requires the user's own prepaid key and explicit authorization.",
            "x402 automatic on-chain payment is intentionally not implemented.",
            "Provider snapshots are not live Reddit and do not prove a complete comment tree.",
            "Hints such as num_comments are not coverage claims.",
        ],
    }


def send_plan(plan: dict[str, Any], timeout: int, output_dir: Path
              ) -> dict[str, Any]:
    if plan.get("status") != "planned":
        return {"status": "failed", "attempted": False,
                "error": "plan_not_sendable"}
    key = os.environ.get(KEY_ENV, "").strip()
    if not key:
        return {"status": "failed", "attempted": False,
                "error": KEY_ENV + "_not_configured",
                "note": "No request was sent and no payment was made."}
    headers = {"Accept": "application/json", "Authorization": "Bearer " + key}
    try:
        response = requests.get(plan["url"], headers=headers, timeout=timeout)
    except requests.RequestException as exc:
        return {"status": "unknown", "attempted": True,
                "error": "transport_error", "error_class": type(exc).__name__,
                "note": "No automatic retry; request acceptance is unknown."}
    redacted = response.text.replace(key, "<redacted-key>")
    out = output_dir / "fetcher-response.txt"
    out.write_text(redacted + "\n", encoding="utf-8")
    status = "ok" if response.status_code == 200 else "failed"
    result: dict[str, Any] = {
        "status": status, "attempted": True,
        "http_status": response.status_code, "sent_at": utc_now(),
        "response_file": out.name,
        "response_bytes": len(redacted.encode("utf-8")),
        "response_sha256": sha256_bytes(redacted.encode("utf-8")),
        "complete": False, "automatic_retries": 0,
        "error": None if status == "ok" else "http_" + str(response.status_code),
    }
    if response.status_code == 402:
        result["note"] = "Payment challenge received; no x402 payment was attempted."
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gap", choices=sorted(GAPS), required=True)
    parser.add_argument("--param", action="append", default=[])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args(argv)
    if not 5 <= args.timeout <= 180:
        parser.error("timeout must be 5-180 seconds")
    try:
        _, digests = load_bundle()
        plan = build_plan(args.gap, parse_params(args.param), digests)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": str(exc)[:200]}, ensure_ascii=True))
        return 2
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result: dict[str, Any] = {
        "schema": SCHEMA, "mode": "send" if args.send else "plan",
        "plan_status": plan["status"], "gap": args.gap,
        "credential_present": bool(os.environ.get(KEY_ENV, "").strip()),
        "send": send_plan(plan, args.timeout, out) if args.send else None,
    }
    (out / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "mode": result["mode"],
                      "plan_status": plan["status"],
                      "send_status": result["send"]["status"] if result["send"] else None,
                      "gap": args.gap}, ensure_ascii=True))
    ok = plan["status"] == "planned" and (
        not args.send or (result["send"] and result["send"]["status"] == "ok"))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
