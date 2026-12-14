"""Read XHS/rednote public note comments and replies via the current anonymous API host.

The site now serves the public comment endpoints from webapi.rednote.com. This
adapter mints a site-issued anonymous guest session in memory, signs each
request with the bundled xhs runtime, and pages root comments plus each root's
sub-comments. Cursors, cookies, guest tokens and signature headers stay in
memory; the receipt contains only sanitized public rows and counts. Every
sample is bounded and marked complete=false.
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
from urllib.parse import unquote
from pathlib import Path
from typing import Any

SCHEMA = "research-xhs-rednote-comments-v1"
API_HOST = "https://webapi.rednote.com"
NOTE_ID = re.compile(r"[0-9a-f]{24}")
XSEC = re.compile(r"[?&]xsec_token=([A-Za-z0-9_-]+=*)", re.I)
SECRET_KEY = re.compile(r"token|cookie|cursor|authorization|session|secret|x-s$|x-t$", re.I)
URL_RE = re.compile(r"https?://[^\s\"']+")
TOKEN_TEXT = re.compile(r"(xsec_token|access_token|refresh_token)[=:][A-Za-z0-9_=-]+", re.I)


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sanitize(value: Any, depth: int = 0) -> Any:
    if depth > 10:
        return "<depth-limit>"
    if isinstance(value, str):
        text = TOKEN_TEXT.sub(r"\1=<redacted>", value)
        def repl(match: re.Match[str]) -> str:
            parts = match.group(0).split("?", 1)[0]
            return parts if "token=" not in match.group(0).lower() else "<redacted-url>"
        return URL_RE.sub(repl, text)
    if isinstance(value, list):
        return [sanitize(v, depth + 1) for v in value[:5000]]
    if isinstance(value, dict):
        return {str(k): sanitize(v, depth + 1) for k, v in value.items()
                if not SECRET_KEY.search(str(k))}
    return value


def public_row(item: dict[str, Any], root_id: str = "") -> dict[str, Any]:
    user = item.get("user_info") or {}
    return sanitize({
        "id": item.get("id"),
        "root_id": root_id or item.get("root_id") or item.get("id"),
        "content": item.get("content"),
        "create_time": item.get("create_time"),
        "like_count": item.get("like_count"),
        "ip_location": item.get("ip_location"),
        "sub_comment_count": item.get("sub_comment_count"),
        "nickname": user.get("nickname"),
        "user_id": user.get("user_id"),
    })


def page(client: Any, path: str, params: dict[str, Any]) -> dict[str, Any]:
    return client._main_api_get(path, params) or {}


def collect(client: Any, note_id: str, xsec: str, root_pages: int,
            sub_pages: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    roots: list[dict[str, Any]] = []
    subs: list[dict[str, Any]] = []
    log: list[dict[str, Any]] = []
    seen_roots: set[str] = set()
    cursor = ""
    for index in range(root_pages):
        data = page(client, "/api/sns/web/v2/comment/page", {
            "note_id": note_id, "cursor": cursor, "top_comment_id": "",
            "image_formats": "jpg,webp,avif", "xsec_token": xsec,
        })
        rows = data.get("comments") or []
        fresh = [r for r in rows if r.get("id") and r["id"] not in seen_roots]
        for row in fresh:
            seen_roots.add(row["id"])
            roots.append(public_row(row))
        entry = {"kind": "roots", "page": index + 1, "raw": len(rows),
                 "new": len(fresh), "has_more": bool(data.get("has_more"))}
        if not rows and data.get("has_more"):
            entry["boundary"] = "anonymous_window_exhausted"
        log.append(entry)
        if not rows or not data.get("has_more") or not data.get("cursor"):
            break
        cursor = data["cursor"]

    seen_subs: set[str] = set()
    for root in roots:
        root_id = root["id"]
        cursor = ""
        for index in range(sub_pages):
            data = page(client, "/api/sns/web/v2/comment/sub/page", {
                "note_id": note_id, "root_comment_id": root_id,
                "num": 10, "cursor": cursor,
            })
            rows = data.get("comments") or []
            fresh = [r for r in rows if r.get("id") and r["id"] not in seen_subs]
            for row in fresh:
                seen_subs.add(row["id"])
                subs.append(public_row(row, root_id))
            entry = {"kind": "subs", "root_id": root_id, "page": index + 1,
                     "raw": len(rows), "new": len(fresh),
                     "has_more": bool(data.get("has_more"))}
            if not rows and data.get("has_more"):
                entry["boundary"] = "anonymous_window_exhausted"
            log.append(entry)
            if not rows or not data.get("has_more") or not data.get("cursor"):
                break
            cursor = data["cursor"]
    return roots, subs, log


def run(args: argparse.Namespace) -> int:
    from research_xhs_api import _load_clients
    Xhshow, XhsClient, errors = _load_clients()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": now(), "note_url": re.sub(r"(xsec_token=)[^&]+", r"\1<redacted>", args.url),
        "api_host": API_HOST, "status": "failed", "failure_category": None,
        "import_errors": errors or [], "roots": [], "sub_comments": [],
        "page_log": [], "counts": {}, "complete": False,
        "limitations": [
            "Anonymous site-issued guest session only; no user cookie, login, profile or token is read.",
            "Cursors, guest identifiers and signature headers are used in memory and are never written to the receipt.",
            "This is a bounded public window; platform hinted totals are not coverage evidence.",
            "Captcha or IP-risk responses stop the attempt without fabricating rows.",
            "has_more=true followed by an empty next page is recorded as anonymous_window_exhausted; it is an anonymous window boundary, not proof that the platform has no further comments.",
        ],
    }
    if not Xhshow or not XhsClient:
        result["failure_category"] = "runtime_unavailable"
        finalize(result, out)
        return 2
    note = NOTE_ID.search(args.url or "")
    match = XSEC.search(unquote(args.url or ""))
    token = match.group(1) if match else (args.xsec_token or "").strip()
    if not note or not token:
        result["failure_category"] = "note_or_token_missing"
        finalize(result, out)
        return 2

    import httpx
    import xhs_cli.client as clientmod
    import xhs_cli.constants as const
    clientmod.EDITH_HOST = API_HOST
    const.EDITH_HOST = API_HOST
    generator = Xhshow()
    a1 = generator.generate_a1()
    web_id = generator.generate_web_id(a1)
    client = XhsClient({"a1": a1, "webId": web_id}, timeout=args.timeout,
                       request_delay=args.delay, max_retries=1)
    client._http = httpx.Client(timeout=args.timeout, follow_redirects=True,
                                proxy=args.proxy or None)
    try:
        activated = client.login_activate()
        result["anonymous_activation"] = {"user_id_present": bool(activated.get("user_id")),
                                          "session_present": bool(activated.get("session"))}
        roots, subs, log = collect(client, note.group(0), token,
                                   args.root_pages, args.sub_pages)
        result["roots"] = roots
        result["sub_comments"] = subs
        result["page_log"] = log
        exhausted = [{"kind": row.get("kind"), "page": row.get("page"),
                      "root_id": row.get("root_id")}
                     for row in log if row.get("boundary") == "anonymous_window_exhausted"]
        result["counts"] = {"roots": len(roots), "sub_comments": len(subs),
                            "pages": len(log),
                            "anonymous_window_exhausted": exhausted}
        result["status"] = "ok"
    except Exception as exc:
        result["failure_category"] = classify_failure(exc)
        result["error_type"] = type(exc).__name__
        result["error_detail"] = str(exc)[:160]
    finalize(result, out)
    print(json.dumps({k: result[k] for k in ("status", "failure_category", "counts")},
                     ensure_ascii=False))
    return 0 if result["status"] == "ok" else 1


def classify_failure(exc: Exception) -> str:
    name = type(exc).__name__
    text = str(exc)
    if "Captcha" in name or "NeedVerify" in name or "NeedVerify" in text or "461" in text or "471" in text:
        return "captcha_required"
    if "IpBlocked" in name or "300012" in text:
        return "ip_risk"
    if "Signature" in name or "300015" in text or "406" in text:
        return "signature_rejected"
    if "-101" in text or "无登录信息" in text:
        return "session_required"
    return "api_error"


def finalize(result: dict[str, Any], out: Path) -> str:
    raw = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    result["result_sha256"] = digest
    final = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if re.search(rb"xsec_token=[A-Za-z0-9_-]{20,}", final):
        raise RuntimeError("receipt contains a live xsec_token")
    (out / "xhs-rednote-comments-result.json").write_bytes(final)
    return digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public note URL with xsec_token")
    parser.add_argument("--xsec-token", default="")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default="")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--delay", type=float, default=0.2)
    parser.add_argument("--root-pages", type=int, default=20)
    parser.add_argument("--sub-pages", type=int, default=6)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
