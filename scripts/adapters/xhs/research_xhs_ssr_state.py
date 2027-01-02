"""Read a public Xiaohongshu/rednote note's inline SSR state over plain HTTP.

The note page embeds window.__INITIAL_STATE__ with the note body and metadata.
Its comments.list is empty at SSR time; comments load later through a
login-gated API. This adapter reads only the inline state: no browser profile,
cookie, token, login, CAPTCHA bypass or identity rotation. Raw HTML, the exact
state substring and the decoded result are saved with SHA-256 receipts. Results
are always complete=false for comments.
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


import argparse, datetime, hashlib, json, re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

SCHEMA = "research-xhs-ssr-state-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*</script>", re.S)
NOTE_ID_RE = re.compile(r"(?:explore|discovery/item)/([0-9a-f]{24})")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(url: str, timeout: int, proxy: str | None) -> tuple[int, bytes]:
    request = Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    if proxy:
        import urllib.request as ur
        opener = ur.build_opener(ur.ProxyHandler({"http": proxy, "https": proxy}))
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(8_000_001)
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read(8_000_001)


def json_like(raw_state: str) -> str:
    """JS object literals in the state use undefined/Set/Map; map them to JSON."""
    value = re.sub(r"new Set\([^)]*\)", "[]", raw_state)
    value = re.sub(r"new Map\([^)]*\)", "{}", value)
    value = re.sub(r"(?<![A-Za-z0-9_])undefined(?![A-Za-z0-9_])", "null", value)
    return value


def decode_note(state: dict[str, Any]) -> dict[str, Any]:
    note_root = state.get("note") or {}
    detail = note_root.get("noteDetailMap") or {}
    rows = []
    for note_id, wrapper in detail.items():
        note = (wrapper or {}).get("note") or {}
        comments = (wrapper or {}).get("comments") or {}
        rows.append({
            "note_id": note_id,
            "title": note.get("title", ""),
            "description": note.get("desc", ""),
            "author": (note.get("user") or {}).get("nickname", ""),
            "time": note.get("time"),
            "last_update_time": note.get("lastUpdateTime"),
            "interact_info": {
                key: note.get("interactInfo", {}).get(key)
                for key in ("likedCount", "collectedCount", "commentCount", "shareCount")
            },
            "tags": [tag.get("name") for tag in (note.get("tagList") or []) if isinstance(tag, dict)],
            "comments": {
                "list_len": len(comments.get("list") or []),
                "cursor": comments.get("cursor", ""),
                "has_more": comments.get("hasMore"),
                "first_request_finish": comments.get("firstRequestFinish"),
                "complete": False,
                "note": "SSR state has no comment rows; later comments load through a login-gated API.",
            },
        })
    return {"note_count": len(rows), "notes": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="public note URL with xsec_token")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=None)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    marker = out / "xhs-ssr-state-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    if "xsec_token" not in urlsplit(args.url).query:
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "xsec_token_required"}, ensure_ascii=True))
        return 2
    if not NOTE_ID_RE.search(args.url):
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "note_id_not_found"}, ensure_ascii=True))
        return 2
    transport_error = None
    status, html = None, b""
    try:
        status, html = fetch(args.url, args.timeout, args.proxy)
    except HTTPError as exc:
        status = exc.code
        try:
            html = exc.read(8_000_001)
        except Exception:  # noqa: BLE001
            html = b""
        transport_error = {401: "NEED_LOGIN", 403: "PLATFORM_BLOCKED", 412: "PLATFORM_BLOCKED",
                           429: "RATE_LIMITED"}.get(status, f"http_{status}")
    except (URLError, TimeoutError, OSError) as exc:
        transport_error = f"transport:{type(exc).__name__}"
    (out / "note-page.html").write_bytes(html)
    report: dict[str, Any] = {
        "schema": SCHEMA, "retrieved_at": utc_now(), "note_url": args.url,
        "key_used": False, "paid_calls": False, "cookies_read": False,
        "login_or_profile_read": False, "challenge_bypass": False,
        "page": {"http_status": status, "bytes": len(html), "sha256": sha256(html)},
    }
    if transport_error:
        report.update({"status": "failed", "error": transport_error})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": transport_error}, ensure_ascii=True))
        return 2
    html_text = html.decode("utf-8", "replace")
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I)
    page_title = (title_match.group(1).strip() if title_match else "")[:200]
    report["page"]["title"] = page_title
    login_shell = bool(re.search(r"^登录|登录\s*-\s*rednote|sign\s*in", page_title, re.I))
    match = STATE_RE.search(html_text)
    if status != 200 or not match:
        report.update({"status": "failed", "error": "state_not_found",
                       "note": "The page did not expose an inline initial state; do not infer note content."})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "state_not_found"}, ensure_ascii=True))
        return 2
    raw_state = match.group(1)
    (out / "initial-state-raw.txt").write_text(raw_state, encoding="utf-8")
    report["state"] = {"bytes": len(raw_state), "sha256": sha256(raw_state.encode("utf-8")),
                       "cleaning": ["new Set(...)->[]", "new Map(...)->{}", "bare undefined->null"]}
    try:
        state = json.loads(json_like(raw_state))
    except json.JSONDecodeError as exc:
        report.update({"status": "failed", "error": "state_decode_failed",
                       "position": exc.pos})
        marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "state_decode_failed"}, ensure_ascii=True))
        return 2
    (out / "initial-state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    decoded = decode_note(state)
    if not decoded["note_count"] and login_shell:
        no_note_status = "login_shell"
        no_note_note = "The public note URL landed on a login/empty shell; use an anonymous browser route or a fresh public share link. No note body is claimed."
    else:
        no_note_status = "no_note"
        no_note_note = "The inline state carried no note detail; no note body is claimed."
    report.update({"status": "ok" if decoded["note_count"] else no_note_status,
                   "note_on_no_body": no_note_note,
                   "decoded": decoded, "complete": False,
                   "limitations": [
                       "Only the inline SSR state is read; comments require a login-gated API.",
                       "A public xsec_token can expire or be IP-risk blocked; receipts preserve the real status.",
                       "Counts are public hints, not evidence of full coverage.",
                   ]})
    marker.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
                      "notes": decoded["note_count"], "complete": False}, ensure_ascii=True))
    return 0 if report["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
