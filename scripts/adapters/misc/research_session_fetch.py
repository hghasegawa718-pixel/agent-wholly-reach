#!/usr/bin/env python3
"""Authorized session fetch: the shared building block for login-gated routes.

Login walls are the real boundary for Weibo deep comments, Xiaohongshu full
trees, Instagram child replies and Facebook reply trees.  Anonymous work has
converged; the only honest way past those walls is for the *user* to hand over
their own session, and for every result produced that way to be labelled as
authorized completion rather than anonymous coverage.

This script is deliberately generic:

* it reads ``AWR_SESSION_COOKIE`` / ``AWR_SESSION_TOKEN`` /
  ``AWR_SESSION_HEADERS`` from the environment (the CLI injects them with
  ``run <channel> --platform <p> --authorized``),
* it performs exactly **one** request (the caller paginates),
* it classifies login redirects, 401/403 and challenge pages separately,
* it redacts cookie/token values from the receipt before writing,
* it never stores the session anywhere.

Typical use::

    agent-wholly-reach auth set weibo --cookie "SUB=...; SUBP=..."
    agent-wholly-reach run session_fetch --platform weibo --authorized -- \
        --platform weibo \
        --url "https://m.weibo.cn/comments/hotflow?id=<mid>&mid=<mid>&max_id=0&max_id_type=1" \
        --output-dir out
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
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USER_AGENT = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
LOGIN_MARKERS = ("login", "passport", "signin", "accounts/login", "login.php", "wappoc_appmsgcaptcha")
CHALLENGE_MARKERS = ("captcha", "verify", "challenge", "security check", "人机验证", "验证码")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def redact(text: str) -> str:
    """Remove anything that looks like a cookie or bearer token."""
    text = re.sub(r"(?i)(cookie\s*[:=]\s*)([^\n\"']{4,})", r"\1***", text)
    text = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{8,}", r"\1***", text)
    text = re.sub(r"(?i)\b(SUB|SUBP|SUB_?|SRT|SRF|SVB|a1|web_session|sessionid)=([^;\s\"']+)", r"\1=***", text)
    return text


def classify(status: int, body: bytes, final_url: str) -> str:
    low = body[:4000].decode("utf-8", "replace").lower()
    url_low = (final_url or "").lower()
    if any(m in url_low for m in LOGIN_MARKERS):
        return "LOGIN_REDIRECT"
    if status in (401, 403):
        return "SESSION_INVALID"
    if any(m in low for m in CHALLENGE_MARKERS):
        return "CHALLENGE"
    if status == 429:
        return "RATE_LIMITED"
    if status >= 400:
        return f"HTTP_{status}"
    return "OK"


def build_request(args) -> tuple[urllib.request.Request, dict]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"}
    cookie = os.environ.get("AWR_SESSION_COOKIE", "")
    token = os.environ.get("AWR_SESSION_TOKEN", "")
    raw_headers = os.environ.get("AWR_SESSION_HEADERS", "")
    if cookie:
        headers["Cookie"] = cookie
    if token:
        headers["Authorization"] = f"bearer {token}"
    if raw_headers:
        try:
            for key, value in json.loads(raw_headers).items():
                headers[str(key)] = str(value)
        except json.JSONDecodeError:
            pass
    for item in args.header or []:
        if ":" in item:
            key, value = item.split(":", 1)
            headers[key.strip()] = value.strip()
    data = None
    if args.body_json:
        data = args.body_json.encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    elif args.body:
        data = args.body.encode("utf-8")
    method = (args.method or ("POST" if data else "GET")).upper()
    req = urllib.request.Request(args.url, data=data, headers=headers, method=method)
    return req, {"cookie_present": bool(cookie), "token_present": bool(token),
                 "header_names": sorted(k for k in headers)}


def run(args) -> int:
    out = Path(args.output_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    req, session = build_request(args)
    if not session["cookie_present"] and not session["token_present"]:
        print(json.dumps({
            "ok": False,
            "authorized": False,
            "error": {"code": "NEED_AUTHORIZATION",
                      "hint": f"no session for platform={args.platform}; run "
                              f"`agent-wholly-reach auth set {args.platform} --cookie ...` first"},
        }, ensure_ascii=True))
        return 2
    receipt: dict = {
        "schema": "research-session-fetch-v1",
        "retrieved_at": now(),
        "platform": args.platform,
        "authorized": True,
        "session": session,
        "request": {"method": req.get_method(), "url": args.url},
        "files": [],
        "limitations": [
            "This result uses the user's own session; it is authorized completion, not anonymous coverage.",
            "Session values are never written to disk or printed.",
            "One request per invocation; the caller owns pagination and rate limits.",
        ],
        "complete": False,
    }
    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            status, body, final_url = resp.status, resp.read(), resp.geturl()
    except urllib.error.HTTPError as exc:
        status, body, final_url = exc.code, (exc.read() if hasattr(exc, "read") else b""), args.url
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        receipt["status"] = "transport_error"
        receipt["error"] = {"code": "TRANSPORT", "detail": type(exc).__name__}
        _write(out, receipt, b"")
        return _emit(receipt, 2)

    kind = classify(status, body, final_url)
    name = "response.bin"
    (out / name).write_bytes(body)
    receipt["files"].append({"relative_path": name, "bytes": len(body), "sha256": sha256(body)})
    receipt["status"] = kind
    receipt["http"] = status
    receipt["final_url"] = redact(final_url)
    text = body.decode("utf-8", "replace")
    receipt["body_preview"] = redact(text[:1200])
    try:
        payload = json.loads(text)
        receipt["json_keys"] = sorted(payload)[:30] if isinstance(payload, dict) else []
        for key in ("data", "ok", "msg", "error", "code"):
            if isinstance(payload, dict) and key in payload:
                receipt.setdefault("json_envelope", {})[key] = payload[key]
        for container, count_key in (("data", None), ("comments", None)):
            if isinstance(payload, dict) and isinstance(payload.get(container), list):
                receipt.setdefault("counts", {})[container] = len(payload[container])
    except json.JSONDecodeError:
        receipt["content_type"] = "text"
    if kind != "OK":
        receipt["error"] = {"code": kind, "http": status,
                            "hint": "session likely expired or platform challenged the request"}
    _write(out, receipt, body)
    return _emit(receipt, 0 if kind == "OK" else 2)


def _write(out: Path, receipt: dict, body: bytes) -> None:
    path = out / "result.json"
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt.setdefault("files", []).append({
        "relative_path": "result.json", "bytes": path.stat().st_size,
        "sha256": sha256(path.read_bytes())})


def _emit(payload: dict, code: int) -> int:
    payload.setdefault("ok", code == 0)
    print(json.dumps(payload, ensure_ascii=True))
    return code


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="One authorized request using the opt-in session store.")
    p.add_argument("--platform", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--method", default="")
    p.add_argument("--header", action="append", default=[], metavar="K:V")
    p.add_argument("--body", default=None)
    p.add_argument("--body-json", default=None)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--output-dir", required=True)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
