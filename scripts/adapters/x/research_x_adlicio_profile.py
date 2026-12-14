"""Read a bounded public X profile sample through a public viewer.

A fresh, non-persistent anonymous browser opens the viewer's own public tool
page, then the page's own public endpoint is called with a video URL. The
browser manages its own ordinary site session; this adapter never reads,
exports or stores cookies, tokens or browser profile data. The result is a
bounded sample, always complete=false.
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
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-x-adlicio-profile-v1"
TOOL_PAGE = "https://tryadlicio.com/tools/twitter-viewer"
ENDPOINT = "/api/tools/twitter-viewer"
HANDLE_RE = re.compile(r"^@?([A-Za-z0-9_]{1,15})$")


def normalize_url(value: str) -> tuple[str, str] | tuple[None, None]:
    value = (value or "").strip()
    match = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})", value)
    if match:
        handle = match.group(1)
        return f"https://x.com/{handle}", handle
    match = HANDLE_RE.fullmatch(value)
    if match:
        handle = match.group(1)
        return f"https://x.com/{handle}", handle
    return None, None


def fetch(post_url: str, timeout: int) -> dict[str, Any]:
    body = json.dumps({"url": post_url}, ensure_ascii=False)
    js = ("(async()=>{const r=await fetch(" + json.dumps(ENDPOINT) +
          ",{method:'POST',headers:{'content-type':'application/json'},body:" +
          json.dumps(body, ensure_ascii=False) +
          "});const t=await r.text();return JSON.stringify({status:r.status,body:t.slice(0,1000000)});})()")
    task = {
        "url": TOOL_PAGE, "headless": True, "persist": False,
        # The endpoint needs the page origin and its ordinary site session,
        # not full resource loading; commit avoids slow third-party assets.
        "waitUntil": "commit", "timeout": timeout * 1000,
        "actions": [
            {"type": "wait", "ms": 6000},
            {"type": "evaluate", "js": js, "label": "adlicio"},
        ],
        "extract": {"text": False, "html": False, "title": False, "url": False},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False), text=True,
        encoding="utf-8", errors="replace", capture_output=True,
        timeout=timeout + 90, check=False, env=env,
    )
    for line in reversed(proc.stdout.splitlines()):
        if not line.strip().startswith("{"):
            continue
        try:
            parsed = json.loads(line)
        except ValueError:
            continue
        for row in parsed.get("results") or []:
            if row.get("label") == "adlicio" and isinstance(row.get("value"), str):
                return json.loads(row["value"])
    return {"status": None, "body": "", "error": "bridge_result_missing",
            "stdout_tail": proc.stdout[-2000:], "stderr_tail": proc.stderr[-1000:]}


def run(args: argparse.Namespace) -> int:
    url, handle = normalize_url(args.url or args.handle or "")
    if not url:
        raise SystemExit("public X profile URL or handle is required")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(url, args.timeout)
    raw = str(got.get("body") or "").encode("utf-8", "replace")
    (out / "api-response.json").write_bytes(raw)
    payload: dict[str, Any] = {}
    error = got.get("error")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        error = error or "unparseable_response"
    result_data = payload.get("result") if isinstance(payload, dict) else None
    posts = []
    profile: dict[str, Any] = {}
    kind = None
    if isinstance(result_data, dict):
        kind = result_data.get("kind")
        profile_raw = result_data.get("profile") or {}
        if isinstance(profile_raw, dict):
            for key in ("handle", "name", "bio", "followers", "following", "posts",
                        "verified", "isProtected", "website", "location", "joined"):
                profile[key] = profile_raw.get(key)
        for row in result_data.get("posts") or []:
            if not isinstance(row, dict):
                continue
            posts.append({
                "id": row.get("id"), "url": row.get("url"), "text": row.get("text"),
                "handle": row.get("handle"), "takenAt": row.get("takenAt"),
                "likes": row.get("likes"), "replies": row.get("replies"),
                "reposts": row.get("reposts"), "views": row.get("views"),
            })
    result = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "input_url": url, "handle": handle, "tool_page": TOOL_PAGE, "endpoint": ENDPOINT,
        "http_status": got.get("status"),
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "error": error,
        "bridge_stdout_tail": got.get("stdout_tail") if error else None,
        "ok": bool(payload.get("ok")) if isinstance(payload, dict) else False,
        "error_code": payload.get("code") if isinstance(payload, dict) else None,
        "retry_after_ms": payload.get("retryAfterMs") if isinstance(payload, dict) else None,
        "rate_limited": (payload.get("code") == "rate_limited") if isinstance(payload, dict) else False,
        "kind": kind, "profile": profile, "post_count": len(posts),
        "post_hint": profile.get("posts"), "posts": posts[:args.max_posts],
        "cached": payload.get("cached") if isinstance(payload, dict) else None,
        "scraped_at": payload.get("scrapedAt") if isinstance(payload, dict) else None,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "browser_profile_used": False, "challenge_bypass": False, "automatic_retries": 0,
        "complete": False,
        "limitations": [
            "Third-party public viewer projection, not a first-party X API attestation.",
            "post_hint is the site's public post counter and never equals verified coverage.",
            "Protected accounts and following-only timelines are outside this anonymous route.",
        ],
    }
    (out / "x-adlicio-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("schema", "http_status", "kind", "post_count", "post_hint", "sha256", "complete")},
                     ensure_ascii=False))
    return 0 if result["ok"] and not error else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Public X profile URL")
    parser.add_argument("--handle", help="Explicit X handle")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-posts", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout <= 240:
        parser.error("timeout 30-240 required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
