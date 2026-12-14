"""Plan one fetcher.sh licensed social-data request; send only with a user key.

No account, no OAuth, no browser login, no user cookie or profile. The public
catalog and the 402 challenge are anonymous observations; a successful call
requires the user's own x402 payment or bby_live_ key in FETCHER_SH_API_KEY.
Planning is the default and never sends an authenticated request.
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


import argparse, datetime, hashlib, json, os, re
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, ProxyHandler, HTTPSHandler

SCHEMA = "research-fetcher-sh-v1"
CATALOG_URL = "https://fetcher.sh/llms.txt"
PRICES_URL = "https://fetcher.sh/prices.md"
KEY_ENV = "FETCHER_SH_API_KEY"

# Routes that address documented anonymous-window gaps. Prices are checked
# against the live catalog with --refresh-catalog; they are not credentials.
ENDPOINTS: dict[str, dict[str, Any]] = {
    "reddit_post_comments": {"host": "reddit", "path": "/api/post/{id}/comments", "price_usd": 0.002, "query": []},
    "reddit_comment_replies": {"host": "reddit", "path": "/api/post/{id}/comments/{commentId}/replies", "price_usd": 0.002, "query": []},
    "reddit_search_post": {"host": "reddit", "path": "/api/search/post", "price_usd": 0.002, "query": ["q", "subreddit", "sort", "limit"]},
    "x_tweet_replies": {"host": "twitter", "path": "/api/tweet/{id}/replies", "price_usd": 0.005, "query": ["limit", "cursor"]},
    "x_search": {"host": "twitter", "path": "/api/search", "price_usd": 0.005, "query": ["q", "limit", "cursor"]},
    "x_user_tweets": {"host": "twitter", "path": "/api/user/{id}/tweets", "price_usd": 0.005, "query": ["limit", "cursor"]},
    "instagram_post_comments": {"host": "instagram", "path": "/api/post/{shortcode}/comments", "price_usd": 0.002, "query": ["limit", "cursor"]},
    "tiktok_post_comments": {"host": "tiktok", "path": "/api/post/{id}/comments", "price_usd": 0.004, "query": ["limit", "cursor"]},
    "youtube_video_comments": {"host": "youtube", "path": "/api/video/{id}/comments", "price_usd": 0.005, "query": ["limit", "cursor"]},
}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def opener(proxy: str | None):
    handlers: list[Any] = [HTTPSHandler()]
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    return build_opener(*handlers)


def get(op, url: str, timeout: int, authorized: bool = False) -> dict[str, Any]:
    headers = {"Accept": "text/plain, application/json;q=0.9", "User-Agent": "deep-research-loop-fetcher-sh/1.0"}
    if authorized:
        key = os.environ.get(KEY_ENV, "")
        if not key:
            raise SystemExit(f"{KEY_ENV} is not configured; planning stays offline")
        headers["Authorization"] = "Bearer " + key
    request = Request(url, headers=headers)
    try:
        with op.open(request, timeout=timeout) as resp:
            raw = resp.read(2_000_001)
            return {"status": resp.status, "raw": raw[:2_000_000],
                    "payment_challenge": bool(resp.headers.get("payment-required")), "error": None}
    except HTTPError as exc:
        return {"status": exc.code, "raw": exc.read(8192),
                "payment_challenge": bool(exc.headers.get("payment-required")),
                "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"status": None, "raw": b"", "payment_challenge": False,
                "error": type(exc).__name__}


def build_url(name: str, params: dict[str, Any]) -> str:
    spec = ENDPOINTS[name]
    path = spec["path"]
    for key in re.findall(r"\{([A-Za-z]+)\}", path):
        if not params.get(key):
            raise SystemExit("missing_path_param:" + key)
        path = path.replace("{" + key + "}", str(params[key]))
    query = {k: params[k] for k in spec["query"] if params.get(k) not in (None, "")}
    return "https://" + spec["host"] + ".fetcher.sh" + path + ("?" + urlencode(query) if query else "")


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", help="anonymous proxy URL; no credentials in the URL")
    ap.add_argument("--endpoint", choices=sorted(ENDPOINTS), help="plan or send this route")
    ap.add_argument("--params-json", default="{}", help="path and query parameters as a JSON object")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--refresh-catalog", action="store_true", help="fetch public catalog and prices anonymously")
    ap.add_argument("--probe", action="store_true", help="fetch one anonymous 402 challenge; no payment")
    ap.add_argument("--send", action="store_true", help="use FETCHER_SH_API_KEY for one user-funded call")
    args = ap.parse_args(argv)
    if args.send and not args.endpoint:
        ap.error("--send requires --endpoint")
    out = Path(args.output_dir).resolve()
    if out.exists() and any(out.iterdir()):
        ap.error("--output-dir must be empty")
    out.mkdir(parents=True, exist_ok=True)
    op = opener(args.proxy)
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": "ok",
        "constraints": {"no_login": True, "no_user_cookie_or_profile": True,
                        "no_captcha_bypass": True, "no_identity_rotation": True,
                        "default_mode": "plan_only"},
        "key_env": KEY_ENV, "key_present": bool(os.environ.get(KEY_ENV)),
        "key_value_persisted": False, "default_endpoint": args.endpoint,
        "routes": ENDPOINTS, "complete": False,
    }
    if args.refresh_catalog:
        cat = get(op, CATALOG_URL, args.timeout)
        prices = get(op, PRICES_URL, args.timeout)
        result["catalog"] = {"url": CATALOG_URL, "status": cat["status"],
                             "sha256": sha256(cat["raw"]), "bytes": len(cat["raw"]), "error": cat["error"]}
        result["prices"] = {"url": PRICES_URL, "status": prices["status"],
                            "sha256": sha256(prices["raw"]), "bytes": len(prices["raw"]), "error": prices["error"]}
    if args.probe:
        target = build_url(args.endpoint, json.loads(args.params_json)) if args.endpoint else "https://reddit.fetcher.sh/api/search/post"
        probe = get(op, target, args.timeout)
        result["probe"] = {"url": target, "status": probe["status"],
                           "payment_challenge": probe["payment_challenge"],
                           "body_sha256": sha256(probe["raw"]), "bytes": len(probe["raw"]),
                           "error": probe["error"], "payment_attempted": False}
    if args.send:
        params = json.loads(args.params_json)
        if not isinstance(params, dict):
            raise SystemExit("params_json_must_be_object")
        target = build_url(args.endpoint, params)
        sent = get(op, target, args.timeout, authorized=True)
        raw = sent["raw"]
        body_path = out / "fetcher-sh-response.json"
        body_path.write_bytes(raw[:2_000_000])
        result["send"] = {"endpoint": args.endpoint, "url": target, "status": sent["status"],
                          "body_sha256": sha256(raw), "bytes": len(raw), "error": sent["error"],
                          "authorization_header_persisted": False,
                          "note": "User-funded licensed call; not an anonymous result."}
    p = out / "fetcher-sh-plan.json"
    p.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"plan": str(p), "sha256": sha256(p.read_bytes()),
                      "key_present": result["key_present"], "send": "send" in result,
                      "probe_status": result.get("probe", {}).get("status")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())