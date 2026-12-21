"""Anonymous Reddit comment search through Adlicio's public tool API.

One POST to the site's own public BFF. No login, cookie, token, browser
profile or paid key. Search scopes and matches are bounded service windows;
complete stays false and platform totals are never inferred from it.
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
import json
import re
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-adlicio-reddit-search-v1"
BASE = "https://tryadlicio.com/api/tools/reddit-comment-search"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36"
SCOPES = ("all", "subreddit", "user", "post")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def make_fetch(proxy: str | None, timeout: int) -> Callable[[dict[str, Any]], tuple[int, str]]:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)

    def fetch(payload: dict[str, Any]) -> tuple[int, str]:
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json",
                   "Accept": "application/json", "Origin": "https://tryadlicio.com",
                   "Referer": "https://tryadlicio.com/"}
        request = Request(BASE, data=json.dumps(payload).encode("utf-8"),
                          headers=headers, method="POST")
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except HTTPError as exc:
            return exc.code, exc.read(4096).decode("utf-8", "replace")
        except (URLError, TimeoutError, OSError):
            return 0, ""

    return fetch


def request(keyword: str, scope: str, target: str,
            fetch: Callable[[dict[str, Any]], tuple[int, str]]) -> dict[str, Any]:
    if not keyword or len(keyword) > 80 or scope not in SCOPES:
        return {"status": "failed", "error": "invalid_request", "matches": []}
    if scope != "all" and not target:
        return {"status": "failed", "error": "target_required_for_scope", "matches": []}
    payload: dict[str, Any] = {"keyword": keyword, "scope": scope}
    if target:
        payload["target"] = target
    status, text = fetch(payload)
    if status != 200:
        error = f"adlicio_http_{status}"
        retry_after = None
        try:
            body = json.loads(text)
            if isinstance(body, dict) and body.get("code") == "rate_limited":
                error = "adlicio_rate_limited"
                retry_after = body.get("retryAfterMs")
        except ValueError:
            pass
        return {"status": "failed", "error": error, "retry_after_ms": retry_after,
                "matches": [], "request": payload}
    try:
        body = json.loads(text)
    except ValueError:
        return {"status": "failed", "error": "adlicio_invalid_json",
                "matches": [], "request": payload}
    if not body.get("ok") or not isinstance(body.get("result"), dict):
        return {"status": "failed", "error": "adlicio_service_error",
                "matches": [], "request": payload, "service_error": body.get("error")}
    result = body["result"]
    rows = result.get("matches")
    if not isinstance(rows, list):
        return {"status": "failed", "error": "matches_absent",
                "matches": [], "request": payload}
    matches = [row for row in rows if isinstance(row, dict)]
    return {"status": "ok" if matches else "no_gain", "matches": matches,
            "matches_returned": len(matches), "request": payload,
            "service_scope": result.get("scope"), "service_target": result.get("target")}


def run(args: argparse.Namespace) -> dict[str, Any]:
    out = Path(args.output_dir).resolve()
    marker = out / "adlicio-reddit-search-result.json"
    if marker.exists():
        return {"schema": SCHEMA, "status": "failed",
                "error": "output_directory_already_consumed"}
    result = request(args.keyword, args.scope, args.target,
                     make_fetch(args.proxy, args.timeout))
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "status": result["status"],
        "service": "adlicio_public_tool_bff", "tool": "reddit-comment-search",
        "keyword": args.keyword, "scope": args.scope, "target": args.target,
        "matches": result.get("matches") or [],
        "matches_returned": result.get("matches_returned", 0),
        "service_scope": result.get("service_scope"),
        "service_target": result.get("service_target"),
        "request_sent": result.get("request"),
        "error": result.get("error"), "service_error": result.get("service_error"),
        "retry_after_ms": result.get("retry_after_ms"),
        "proxy_used": bool(args.proxy),
        "pagination": {"complete": False,
                       "reason": "keyword search window; neither match count nor post totals prove full-tree coverage"},
        "credential_handling": {"user_cookie_read": False, "login_state_read": False,
                                "browser_profile_used": False, "paid_key_used": False},
        "automatic_retries": 0,
    }
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyword", required=True)
    parser.add_argument("--scope", choices=SCOPES, default="all")
    parser.add_argument("--target", default="")
    parser.add_argument("--proxy")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    result = run(args)
    print(json.dumps({key: result.get(key) for key in (
        "schema", "status", "scope", "matches_returned", "error",
        "service_error", "retry_after_ms")}, ensure_ascii=True))


if __name__ == "__main__":
    main()
