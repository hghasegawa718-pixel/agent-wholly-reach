"""Anonymous Weibo hot-comment fallback through the public Jina Reader.

Direct m.weibo.cn hotflow paging uses an in-memory visitor session in the main
Weibo adapter. This fallback reads the same public endpoint through Jina when
that direct route is unavailable. It never reads user cookies or tokens. A
first page can be JSON; a cursor page may be redirected to Weibo's sign-in
page, which is recorded as a login gate instead of being retried or bypassed.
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
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from research_jina_reader import fetch_reader
from typing import Any

SCHEMA = "research-weibo-jina-hotflow-v1"
ENDPOINT = "https://m.weibo.cn/comments/hotflow"
READER = "https://r.jina.ai/"
PROXY = re.compile(r"^https?://[^\s:/]+:\d+$")
TAG = re.compile(r"<[^>]+>")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def clean(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    return html.unescape(TAG.sub("", text)).strip()


def project(row: dict[str, Any]) -> dict[str, Any]:
    user = row.get("user") if isinstance(row.get("user"), dict) else {}
    return {
        "id": row.get("id"), "root_id": row.get("rootid"),
        "author": user.get("screen_name"), "body": clean(row.get("text")),
        "created_at": row.get("created_at"), "like_count": row.get("like_count"),
        "reply_count": row.get("total_number"),
    }


def parse_reader(text: str) -> dict[str, Any]:
    marker = "Markdown Content:"
    position = text.find(marker)
    body = text[position + len(marker):].strip() if position >= 0 else ""
    login_gate = "passport.weibo.com/sso/signin" in text or "微博手机APP - 首页 - 扫一扫" in text
    if not body:
        return {"status": "empty", "login_gate": login_gate}
    try:
        payload = json.loads(body)
    except ValueError:
        return {"status": "unparseable", "login_gate": login_gate}
    if payload.get("ok") != 1:
        return {"status": "api_error", "ok": payload.get("ok"), "login_gate": login_gate}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    rows = data.get("data") if isinstance(data.get("data"), list) else []
    return {
        "status": "ok", "login_gate": False,
        "comments": [project(row) for row in rows if isinstance(row, dict)],
        "comment_count_hint": data.get("total_number") or data.get("total"),
        "max_id": data.get("max_id"), "max_id_type": data.get("max_id_type"),
    }


def fetch(post_id: str, max_id: str, proxy: str | None, timeout: int) -> dict[str, Any]:
    if not post_id.isdigit():
        raise ValueError("post_id_must_be_digits")
    params = {"id": post_id, "mid": post_id, "max_id": max_id}
    target = ENDPOINT + "?" + urllib.parse.urlencode(params)
    got = fetch_reader(target, proxy, timeout)
    return {
        "status": "fetched" if got["status"] == "ok" else "transport_error",
        "text": got.get("text", ""), "final_url": got.get("final_url") or "",
        "http_status": got.get("http_status"), "bytes": got.get("bytes", 0),
        "sha256": hashlib.sha256(got["raw"]).hexdigest() if got.get("raw") else None,
        "error": got.get("error"), "reader": got.get("reader"),
        "reader_attempts": got.get("reader_attempts", []),
        "endpoint_failover_attempts": got.get("endpoint_failover_attempts", 0),
    }


def run(args: argparse.Namespace) -> int:
    if args.proxy and not PROXY.fullmatch(args.proxy):
        raise ValueError("proxy_must_be_http_host_port")
    out = Path(args.output_dir).resolve()
    marker = out / "weibo-jina-hotflow-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    got = fetch(args.post_id, args.max_id, args.proxy, args.timeout)
    raw_path = out / "reader-hotflow.txt"
    raw_path.write_text(got.get("text", ""), encoding="utf-8", errors="replace")
    parsed = parse_reader(got.get("text", "")) if got.get("status") == "fetched" else {
        "status": got.get("status"), "login_gate": False}
    result = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "post_id": args.post_id,
        "target_reader_url": READER + ENDPOINT,
        "requested_max_id": args.max_id,
        "authentication": "none", "cookies_read": False, "tokens_read": False,
        "automatic_retries": 0, "complete": False,
        "transport": {key: got.get(key) for key in
                      ("status", "http_status", "final_url", "bytes", "sha256", "error", "reader", "reader_attempts", "endpoint_failover_attempts")},
        "parsed": parsed,
        "raw_file": raw_path.name,
        "limitations": [
            "This is a public Jina Reader fallback for one anonymous hotflow page.",
            "A cursor page redirected to sign-in is recorded as a login gate; no retry, captcha bypass or identity rotation is used.",
            "A public total hint and a first-page sample never prove a complete comment tree.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "transport": got.get("status"),
                      "parsed": parsed.get("status"),
                      "comments": len(parsed.get("comments") or []),
                      "login_gate": parsed.get("login_gate"), "complete": False},
                     ensure_ascii=True))
    return 0 if parsed.get("comments") else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post-id", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-id", default="0")
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=45)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
