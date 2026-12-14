"""Plan and optionally run one licensed social-data API request (Crawlora).

No key is bundled or printed. Planning is the default and makes no network call.
Only --send uses the user-provided CRAWLORA_API_KEY from the environment, sends
bounded GET requests, and stores the public response with a receipt.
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
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

SCHEMA = "research-licensed-social-v1"
BASE = "https://api.crawlora.net/api/v1"
KEY_ENV = "CRAWLORA_API_KEY"
TOOLS = {
    "xiaohongshu_note_comments": {"path": "/xiaohongshu/note-comments", "query": ["url", "note_id", "xsec_token", "cursor"], "cursor": "cursor"},
    "xiaohongshu_note": {"path": "/xiaohongshu/note", "query": ["url", "note_id", "xsec_token"], "cursor": None},
    "xiaohongshu_explore": {"path": "/xiaohongshu/explore", "query": ["channel_id"], "cursor": None},
    "instagram_comments": {"path": "/instagram/post/comments", "query": ["url", "max_id"], "cursor": "paging_info.max_id"},
    "tiktok_comments": {"path": "/tiktok/comments", "query": ["aweme_id", "cursor"], "cursor": "cursor"},
    "tiktok_mobile_comment_replies": {"path": "/tiktok/mobile/comment/replies", "query": ["aweme_id", "comment_id", "cursor", "count"], "cursor": "cursor"},
    "reddit_archive_comments_tree": {"path": "/reddit/archive/comments/{id}/tree", "query": ["parent_id", "limit", "start_breadth", "start_depth"], "path_params": ["id"], "cursor": None},
}
CURSOR_KEYS = {
    "xiaohongshu_note_comments": "cursor",
    "instagram_comments": "max_id",
    "tiktok_comments": "cursor",
    "tiktok_mobile_comment_replies": "cursor",
}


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
    spec = TOOLS[tool]
    path = spec["path"]
    for key in spec.get("path_params", []):
        value = args.get(key)
        if value in (None, ""):
            raise ValueError(f"missing_path_param:{key}")
        path = path.replace("{" + key + "}", quote(str(value), safe=""))
    query = {k: args[k] for k in spec["query"] if args.get(k) not in (None, "")}
    return BASE + path + ("?" + urlencode(query) if query else "")


def fetch(url: str, key: str, timeout: int) -> dict[str, Any]:
    request = Request(url, headers={
        "x-api-key": key,
        "Accept": "application/json",
        "User-Agent": "deep-research-loop-licensed-social/1.0",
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
    tool = args.tool
    spec = TOOLS[tool]
    supplied = json.loads(args.args_json)
    if not isinstance(supplied, dict):
        raise ValueError("args_json_must_be_object")
    allowed = set(spec["query"]) | set(spec.get("path_params", []))
    unknown = sorted(set(supplied) - allowed)
    if unknown:
        raise ValueError("unknown_arguments:" + ",".join(unknown))
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    key = os.environ.get(KEY_ENV, "")
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "provider": "crawlora", "tool": tool, "mode": "send" if args.send else "plan",
        "authentication": "user_provided_api_key", "credential_environment_variable": KEY_ENV,
        "credential_present": bool(key), "cookies_read": False, "platform_login": "none",
        "credential_in_package": False, "automatic_retries": 0,
        "planned_urls": [], "responses": [], "error": None,
        "limitations": [
            "Planning makes no network call and does not require a key.",
            "Only an explicit --send calls the licensed provider with the user's own key.",
            "The provider is a third party; its free tier, pricing and coverage can change.",
            "A bounded comment sample is not a complete platform reply tree.",
        ],
    }
    current = dict(supplied)
    for page in range(1, (args.max_pages if args.send else 1) + 1):
        url = build_url(tool, current)
        result["planned_urls"].append(url)
        if not args.send:
            continue
        if not key:
            result["error"] = "api_key_missing"
            break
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
        cursor_path = spec.get("cursor")
        if not cursor_path or page >= args.max_pages:
            break
        cursor = dig(payload, cursor_path)
        if cursor in (None, "", 0):
            break
        current[CURSOR_KEYS[tool]] = cursor
    result["status"] = ("planned" if not args.send
                        else ("ok" if result["responses"] and not result["error"] else "failed"))
    marker = out / "licensed-social-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"], "tool": tool,
                      "mode": result["mode"], "requests": len(result["planned_urls"]),
                      "responses": len(result["responses"]), "error": result["error"]},
                     ensure_ascii=True))
    return 0 if result["status"] in {"planned", "ok"} else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True, choices=sorted(TOOLS))
    parser.add_argument("--args-json", required=True, help="JSON object of provider tool arguments")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--send", action="store_true", help="Actually call the licensed provider")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 1 <= args.max_pages <= 10 or not 5 <= args.timeout <= 120:
        parser.error("max_pages 1-10 and timeout 5-120 required")
    try:
        return run(args)
    except (ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": str(exc)[:200]},
                         ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
