"""Plan and optionally run one licensed Crawlfeed public-data request.

Planning is the default and makes no network call. Only --send uses the
user-provided CRAWLFEED_KEY from the environment. The key is never bundled,
printed, written to a receipt, or placed in a URL. Responses are bounded
samples, never complete platform comment or reply trees.

Endpoints and parameters are taken from the provider's public OpenAPI
document retrieved 2026-11-20 (see references/crawlfeed-licensed-1.6.120.md).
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
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SCHEMA = "research-crawlfeed-v1"
BASE = "https://api.crawlfeed.dev"
KEY_ENV = "CRAWLFEED_KEY"
COMMENT_PLATFORMS = (
    "tiktok", "instagram", "x", "youtube", "snapchat", "facebook", "threads",
    "linkedin", "twitch", "telegram", "linktree", "bluesky", "salla", "zid",
    "mock", "reddit", "pinterest", "truthsocial", "kick", "rumble", "kwai",
    "github", "spotify", "soundcloud", "apple_music", "google", "amazon",
    "hackernews", "appstore",
)
REPLY_PLATFORMS = ("tiktok", "instagram")


def _spec(platform: str, kind: str) -> dict[str, Any]:
    required = ["post_id"]
    if kind == "replies":
        required.append("comment_id")
    return {
        "platform": platform,
        "kind": kind,
        "path": f"/v1/{platform}/{kind}",
        "required": required,
        "optional": ["cursor", "fresh", "enrich", "include_raw"],
        "cursor": "meta.next_cursor",
    }


TOOLS: dict[str, dict[str, Any]] = {}
for _platform in COMMENT_PLATFORMS:
    TOOLS[f"{_platform}_comments"] = _spec(_platform, "comments")
for _platform in REPLY_PLATFORMS:
    TOOLS[f"{_platform}_replies"] = _spec(_platform, "replies")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def dig(payload: Any, path: str) -> Any:
    cur = payload
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def build_url(tool: str, args: dict[str, Any]) -> str:
    spec = TOOLS.get(tool)
    if spec is None:
        raise ValueError("unknown_tool")
    missing = [key for key in spec["required"] if args.get(key) in (None, "")]
    if missing:
        raise ValueError("missing_arguments:" + ",".join(missing))
    allowed = set(spec["required"]) | set(spec["optional"])
    unknown = sorted(set(args) - allowed)
    if unknown:
        raise ValueError("unknown_arguments:" + ",".join(unknown))
    query = {key: args[key] for key in sorted(allowed) if args.get(key) not in (None, "")}
    return BASE + spec["path"] + ("?" + urlencode(query) if query else "")


def fetch(url: str, key: str, timeout: int) -> dict[str, Any]:
    request = Request(url, headers={
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "deep-research-loop-crawlfeed/1.0",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(4_000_001)
            return {"http_status": response.status, "raw": raw[:4_000_000],
                    "error": None, "url": url}
    except HTTPError as exc:
        return {"http_status": exc.code, "raw": exc.read(4096), "url": url,
                "error": f"http_{exc.code}"}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "raw": b"", "url": url,
                "error": type(exc).__name__}


def run(args: argparse.Namespace) -> int:
    try:
        supplied = json.loads(args.args_json)
    except json.JSONDecodeError as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": f"invalid_json:{exc.msg}"}))
        return 2
    if not isinstance(supplied, dict):
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "args_must_be_object"}))
        return 2
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    try:
        first_url = build_url(args.tool, supplied)
    except ValueError as exc:
        failure = {"schema": SCHEMA, "retrieved_at": utc_now(), "status": "failed",
                   "provider": "crawlfeed", "tool": args.tool, "error": str(exc),
                   "complete": False, "responses": []}
        (out / "crawlfeed-result.json").write_text(
            json.dumps(failure, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(failure, ensure_ascii=True))
        return 2
    key = os.environ.get(args.key_env, "")
    spec = TOOLS[args.tool]
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "provider": "crawlfeed", "tool": args.tool,
        "platform": spec["platform"], "kind": spec["kind"],
        "mode": "send" if args.send else "plan",
        "authentication": "user_provided_bearer_key",
        "key_environment_variable": args.key_env,
        "key_present": bool(key), "key_in_package": False,
        "cookies_read": False, "platform_login": "none", "automatic_retries": 0,
        "planned_urls": [first_url], "responses": [], "error": None,
        "complete": False,
        "limitations": [
            "Planning makes no network call and requires no key.",
            "Only explicit --send calls the licensed provider with the user's own key.",
            "Each page costs provider credits; no automatic retry or additional page is fetched.",
            "Reply rows are a third-party public-data page, not a complete platform tree.",
            "Crawlfeed's free browser tools require a normal Turnstile check; they were not used here.",
        ],
    }
    result["status"] = "planned" if not args.send else "pending"
    (out / "crawlfeed-plan.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.send:
        if not key:
            result["error"] = "api_key_missing"
        else:
            current = dict(supplied)
            for page in range(1, args.max_pages + 1):
                url = build_url(args.tool, current)
                if page > 1:
                    result["planned_urls"].append(url)
                response = fetch(url, key, args.timeout)
                name = f"response-{page}.json"
                (out / name).write_bytes(response["raw"])
                result["responses"].append({
                    "page": page, "url": url, "http_status": response["http_status"],
                    "error": response["error"], "bytes": len(response["raw"]),
                    "sha256": sha256(response["raw"]), "file": name,
                })
                if response["error"]:
                    result["error"] = response["error"]
                    break
                try:
                    payload = json.loads(response["raw"].decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    result["error"] = "invalid_json"
                    break
                cursor = dig(payload, spec["cursor"])
                if not cursor or page == args.max_pages:
                    break
                current["cursor"] = str(cursor)
    result["status"] = ("planned" if not args.send else
                        ("ok" if result["responses"] and not result["error"] else "failed"))
    (out / "crawlfeed-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "tool": args.tool,
                      "platform": spec["platform"], "mode": result["mode"],
                      "error": result["error"]}, ensure_ascii=True))
    return 0 if result["status"] in {"planned", "ok"} else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True, choices=sorted(TOOLS))
    parser.add_argument("--args-json", required=True, help="JSON object of tool parameters")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--key-env", default=KEY_ENV)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)
    if not 1 <= args.max_pages <= 20 or not 10 <= args.timeout <= 300:
        parser.error("max-pages 1-20 and timeout 10-300 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
