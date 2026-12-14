"""Probe WeChat article comment endpoints through the public Jina Reader.

The article page itself emits anonymous appmsg_comment endpoints with public
identifiers. This adapter reads one such endpoint through Jina Reader, records
the exact JSON response and identifies a ``no session`` boundary without
solving captchas, reading cookies/tokens or changing identity.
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
import re
import urllib.parse
import urllib.request
from pathlib import Path
from research_jina_reader import fetch_reader
from typing import Any

SCHEMA = "research-wechat-comment-jina-v1"
READER = "https://r.jina.ai/"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
ALLOWED_ACTIONS = {"getcomment", "getsegment", "getextracomment"}
HOST = "mp.weixin.qq.com"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def validate(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.netloc != HOST or parts.path != "/mp/appmsg_comment":
        raise SystemExit("a public mp.weixin.qq.com/mp/appmsg_comment URL is required")
    query = urllib.parse.parse_qs(parts.query)
    if query.get("action", [""])[0] not in ALLOWED_ACTIONS:
        raise SystemExit("unsupported appmsg_comment action")
    return url


def parse_reader(text: str) -> dict[str, Any]:
    marker = "Markdown Content:"
    position = text.find(marker)
    body = text[position + len(marker):].strip() if position >= 0 else ""
    if not body:
        return {"status": "empty", "login_page": "passport.weixin" in text}
    try:
        payload = json.loads(body)
    except ValueError:
        return {"status": "unparseable", "login_page": "passport.weixin" in text}
    base = payload.get("base_resp") if isinstance(payload.get("base_resp"), dict) else {}
    errmsg = str(payload.get("errmsg") or base.get("errmsg") or "")
    ret = payload.get("ret") if payload.get("ret") is not None else base.get("ret")
    return {"status": "json", "ret": ret, "errmsg": errmsg,
            "no_session": "no session" in errmsg.lower() or ret == -3,
            "login_page": False}


def fetch(url: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    got = fetch_reader(url, proxy, timeout)
    return {
        "status": "fetched" if got["status"] == "ok" else "transport_error",
        "text": got.get("text", ""), "http_status": got.get("http_status"),
        "final_url": got.get("final_url"), "bytes": got.get("bytes", 0),
        "sha256": hashlib.sha256(got["raw"]).hexdigest() if got.get("raw") else None,
        "error": got.get("error"), "reader": got.get("reader"),
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
    }


def run(args: argparse.Namespace) -> int:
    url = validate((args.endpoint_url or "").strip())
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "wechat-comment-jina-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(url, args.proxy, args.timeout)
    raw_path = out / "reader-comment.txt"
    raw_path.write_text(got.get("text", ""), encoding="utf-8", errors="replace")
    parsed = parse_reader(got["text"]) if got["status"] == "fetched" else {
        "status": got["status"], "no_session": False, "login_page": False}
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(),
        "target_host": HOST, "action": query.get("action", [None])[0],
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "automatic_retries": 0, "complete": False,
        "transport": {key: got.get(key) for key in
                      ("status", "http_status", "final_url", "bytes", "sha256", "error", "reader", "reader_attempts", "endpoint_failover_attempts")},
        "parsed": parsed, "raw_file": raw_path.name,
        "limitations": [
            "Public identifiers from the article page are used; no login, key, pass_ticket or cookie is supplied.",
            "A no-session response bounds this anonymous Reader route; it is not a claim about the endpoint in a signed-in browser.",
            "A public comment count is never treated as proof of equal coverage.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "action": result["action"],
                      "transport": got["status"], "parsed": parsed.get("status"),
                      "no_session": parsed.get("no_session"), "complete": False},
                     ensure_ascii=True))
    return 0 if parsed.get("status") == "json" else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint-url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
