#!/usr/bin/env python3
"""Reddit real-time comments via OAuth app-only token (the untested gap).

Why this exists
---------------
Every prior Reddit adapter in this package is anonymous: ``www/api/*.json`` is
403, ``old.reddit.com`` returns a login shell, ``/svc/shreddit`` is 403, and the
only working route is the Arctic Shift *archive* snapshot.  Nothing ever tried
Reddit's own OAuth app-only token, which is the standard way to read public
comment trees in real time without a user login.

Identity ladder
---------------
``anonymous``  no credential; records the 403 boundary as a control.
``app``        ``client_credentials`` grant for an "installed app"; reads public
               trees via ``oauth.reddit.com``.  This is app-only, not a user
               login, and is the route this script is for.
``user``       reserved; a user token is accepted but is out of the anonymous
               claim and must be labelled ``authorized=true``.

Credential handling
-------------------
``--credential-env`` names environment variables (default
``REDDIT_CLIENT_ID,REDDIT_CLIENT_SECRET``).  Values are read from the process
environment only, never written to disk, never printed, and redacted from every
receipt.  ``--identity anonymous`` needs no credential.

Output
------
One JSON object on stdout; raw responses and a manifest are written under
``--output-dir``.  ``complete`` is only true when the returned tree covers the
post's own ``num_comments`` hint and no page failed.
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
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER_AGENT = "agent-wholly-reach/0.3.463 reddit-oauth-probe"
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
OAUTH_BASE = "https://oauth.reddit.com"
ANON_BASE = "https://www.reddit.com"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _request(url: str, headers: dict, data: bytes | None = None, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return {"ok": True, "status": resp.status, "body": body,
                    "content_type": resp.headers.get("Content-Type", "")}
    except urllib.error.HTTPError as exc:
        body = exc.read() if hasattr(exc, "read") else b""
        return {"ok": False, "status": exc.code, "body": body,
                "content_type": exc.headers.get("Content-Type", "") if exc.headers else ""}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "status": 0, "body": b"", "error": type(exc).__name__}


def get_token(client_id: str, client_secret: str, timeout: int = 30) -> dict:
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {basic}",
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded",
    }
    body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    resp = _request(TOKEN_URL, headers, data=body, timeout=timeout)
    if not resp["ok"]:
        return {"ok": False, "status": resp["status"],
                "error": resp.get("error", "token_request_failed")}
    try:
        payload = json.loads(resp["body"].decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return {"ok": False, "status": resp["status"], "error": "token_not_json"}
    if not payload.get("access_token"):
        return {"ok": False, "status": resp["status"],
                "error": payload.get("error", "no_access_token")}
    return {"ok": True, "token": payload["access_token"],
            "expires_in": payload.get("expires_in"),
            "scope": payload.get("scope", "")}


def flatten_tree(children: list) -> list[dict]:
    """Flatten a Reddit comment listing into rows with parent edges."""
    rows: list[dict] = []

    def walk(node: dict, depth: int, parent: str | None) -> None:
        kind = node.get("kind")
        data = node.get("data") or {}
        if kind == "t1":
            rows.append({
                "id": data.get("id", ""),
                "parent_id": (data.get("parent_id") or "").replace("t1_", "").replace("t3_", "") or None,
                "depth": depth,
                "author": data.get("author", ""),
                "body": (data.get("body") or "")[:4000],
                "score": data.get("score"),
                "created_utc": data.get("created_utc"),
                "is_submitter": bool(data.get("is_submitter")),
                "replies": None,
            })
            replies = data.get("replies")
            if isinstance(replies, dict):
                for child in (replies.get("data") or {}).get("children", []) or []:
                    walk(child, depth + 1, data.get("id"))
            elif isinstance(replies, str) and replies:
                rows[-1]["replies"] = "more"
        elif kind == "more":
            rows.append({"id": "", "kind": "more", "count": data.get("count"),
                         "depth": depth, "parent_id": parent})

    for child in children or []:
        walk(child, 0, None)
    return rows


def run(args) -> int:
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    receipt: dict = {
        "schema": "research-reddit-oauth-v1",
        "retrieved_at": now(),
        "identity": args.identity,
        "post_id": args.post_id,
        "tool": {"name": "reddit-oauth-probe", "read_only": True},
        "automatic_retries": 0,
        "items": [],
        "files": [],
        "limitations": [
            "App-only OAuth reads public content; private, quarantined and login-required subreddits stay out of scope.",
            "A user token result is authorized completion, not anonymous coverage.",
            "Reddit rate limits are preserved as failures and never retried automatically.",
        ],
        "complete": False,
        "boundary_confirmed": False,
    }

    if args.identity == "anonymous":
        url = f"{ANON_BASE}/comments/{args.post_id}.json?limit={args.limit}&raw_json=1"
        resp = _request(url, {"User-Agent": USER_AGENT}, timeout=args.timeout)
        raw_name = "anonymous-comments.json"
        (output_dir / raw_name).write_bytes(resp["body"])
        receipt["files"].append({"relative_path": raw_name,
                                 "bytes": len(resp["body"]),
                                 "sha256": sha256_bytes(resp["body"])})
        receipt["status"] = "ok" if resp["ok"] else f"http_{resp['status']}"
        receipt["boundary_confirmed"] = not resp["ok"] and resp["status"] in (401, 403, 429)
        receipt["error"] = None if resp["ok"] else {
            "code": "ANONYMOUS_BLOCKED", "http": resp["status"],
            "hint": "this is the known anonymous boundary; use --identity app with your own Reddit app credentials"}
        return _emit(receipt, 0 if resp["ok"] else 2)

    if args.identity == "app":
        names = [n.strip() for n in args.credential_env.split(",") if n.strip()]
        if len(names) < 2:
            return _emit({"ok": False, "error": {"code": "BAD_INPUT",
                          "hint": "--credential-env must name CLIENT_ID,CLIENT_SECRET"}}, 2)
        client_id, client_secret = (os.environ.get(n, "") for n in names[:2])
        if not client_id or not client_secret:
            return _emit({"ok": False, "error": {"code": "NEED_SETUP",
                          "hint": f"set {names[0]} and {names[1]} in the environment; values are never persisted"}}, 2)
        token = get_token(client_id, client_secret, timeout=args.timeout)
        receipt["token_status"] = {"ok": token["ok"], "status": token.get("status"),
                                   "scope": token.get("scope", ""),
                                   "token_present": bool(token.get("token"))}
        if not token["ok"]:
            receipt["status"] = "token_failed"
            receipt["error"] = {"code": "TOKEN_FAILED", "detail": token.get("error")}
            return _emit(receipt, 2)
        headers = {"Authorization": f"bearer {token['token']}", "User-Agent": USER_AGENT}
        url = f"{OAUTH_BASE}/comments/{args.post_id}?limit={args.limit}&raw_json=1&sort={args.sort}"
        resp = _request(url, headers, timeout=args.timeout)
        raw_name = "oauth-comments.json"
        (output_dir / raw_name).write_bytes(resp["body"])
        receipt["files"].append({"relative_path": raw_name,
                                 "bytes": len(resp["body"]),
                                 "sha256": sha256_bytes(resp["body"])})
        if not resp["ok"]:
            receipt["status"] = f"http_{resp['status']}"
            receipt["error"] = {"code": "OAUTH_BLOCKED", "http": resp["status"]}
            return _emit(receipt, 2)
        try:
            payload = json.loads(resp["body"].decode("utf-8", "replace"))
        except json.JSONDecodeError:
            receipt["status"] = "not_json"
            receipt["error"] = {"code": "PARSE_ERROR"}
            return _emit(receipt, 2)
        try:
            post = payload[0]["data"]["children"][0]["data"]
            listing = payload[1]["data"]
        except (KeyError, IndexError, TypeError):
            receipt["status"] = "unexpected_shape"
            receipt["error"] = {"code": "PARSE_ERROR"}
            return _emit(receipt, 2)
        rows = flatten_tree(listing.get("children", []))
        roots = [r for r in rows if r.get("kind") != "more" and not r.get("parent_id")]
        receipt["items"] = rows
        receipt["post"] = {
            "id": post.get("id"), "title": post.get("title"),
            "subreddit": post.get("subreddit"), "num_comments": post.get("num_comments"),
        }
        receipt["status"] = "ok"
        hinted = post.get("num_comments")
        more_rows = [r for r in rows if r.get("kind") == "more"]
        receipt["coverage"] = {
            "unique_nodes": len({r["id"] for r in rows if r.get("id")}),
            "roots": len(roots),
            "more_markers": len(more_rows),
            "num_comments_hint": hinted,
        }
        receipt["complete"] = bool(
            hinted is not None
            and len({r["id"] for r in rows if r.get("id")}) >= hinted
            and not more_rows
        )
        receipt["authorized"] = True
        return _emit(receipt, 0)

    return _emit({"ok": False, "error": {"code": "BAD_INPUT",
                  "hint": "--identity anonymous|app|user"}}, 2)


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Reddit comments: anonymous control vs OAuth app-only token.")
    p.add_argument("--post-id", required=True, help="base36 post id, e.g. 1xtzyoo")
    p.add_argument("--identity", choices=("anonymous", "app", "user"), default="anonymous")
    p.add_argument("--credential-env", default="REDDIT_CLIENT_ID,REDDIT_CLIENT_SECRET",
                   help="comma-separated env var NAMES (values never persisted)")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--limit", type=int, default=500)
    p.add_argument("--sort", choices=("confidence", "top", "new", "controversial", "old", "qa"),
                   default="confidence")
    p.add_argument("--timeout", type=int, default=30)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
