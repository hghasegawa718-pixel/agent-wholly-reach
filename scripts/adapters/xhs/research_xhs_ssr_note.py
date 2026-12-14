"""Read a xiaohongshu note anonymously: SSR state, no token needed, no signing library.

Breakthrough finding: requesting /explore/<id> **without** any token returns HTML that
carries `window.__INITIAL_STATE__`, and inside it `noteDetailMap[<id>].note` holds the full
body text, interaction counts (liked / collected / comment / share), the image list and the
author. Six fresh sitemap ids all worked.

Why earlier rounds missed it: the ids used then (`6a7c4784...`) pointed at notes that no
longer exist, so the page 404'd and carried no state. A live id is readable directly.

What this does NOT give: comment *content*. The state only has `commentCount`. The comment
API still answers 404/500 to visitors.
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
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-xhs-ssr-note-v1"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

NOTE_ID_RE = re.compile(r"(?:explore|discovery/item|item)/([0-9a-f]{24})|^([0-9a-f]{24})$")


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def note_id(value: str) -> str:
    text = (value or "").strip()
    m = NOTE_ID_RE.search(text)
    if m:
        return m.group(1) or m.group(2)
    raise SystemExit("need a note URL or 24-hex note id")


def fetch(url: str, timeout: int = 30,
          proxy: str = "") -> tuple[int | None, str]:
    opener = None
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9"})
    try:
        handle = opener.open(req, timeout=timeout) if opener else \
            urllib.request.urlopen(req, timeout=timeout)
        with handle as resp:
            return resp.status, resp.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(50_000).decode("utf-8", "replace")
    except Exception:
        return None, ""


def extract_state(html: str) -> str:
    """Return the raw __INITIAL_STATE__ object text, or ''."""
    i = html.find("__INITIAL_STATE__")
    if i < 0:
        return ""
    brace = html.find("{", i)
    if brace < 0:
        return ""
    depth, in_str, esc = 0, False, False
    for j in range(brace, len(html)):
        ch = html[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return html[brace:j + 1]
    return ""


def load_state(blob: str) -> dict | None:
    """JS object -> dict. `undefined` must become null; some fields use \\u002F."""
    if not blob:
        return None
    for candidate in (blob, re.sub(r"\bundefined\b", "null", blob)):
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def string_field(blob: str, key: str) -> str:
    """Regex fallback for one field, tolerant of the JS quoting."""
    m = re.search(r'"' + re.escape(key) + r'"\s*:\s*"((?:[^"\\]|\\.)*)"', blob)
    if not m:
        return ""
    raw = m.group(1).replace("\\u002F", "/").replace('\\"', '"').replace("\\n", "\n")
    return raw


def parse_note(state: dict | None, blob: str, nid: str) -> dict[str, Any]:
    note: dict[str, Any] = {}
    if state:
        detail = (state.get("note") or {}).get("noteDetailMap") or {}
        entry = detail.get(nid) or next(iter(detail.values()), {}) if detail else {}
        note = (entry or {}).get("note") or {}

    desc = note.get("desc") or string_field(blob, "desc")
    inter = note.get("interactInfo") or {}
    if not inter:
        # counts are unique enough to pull individually
        inter = {k: string_field(blob, k)
                 for k in ("likedCount", "collectedCount", "commentCount", "shareCount")}

    user = note.get("user") or {}
    author = user.get("nickname") or user.get("nickName") or string_field(blob, "nickname")

    images: list[str] = []
    for item in (note.get("imageList") or []):
        url = item.get("urlDefault") or item.get("urlPre") or ""
        if url:
            images.append(url)

    title = (desc.splitlines()[0] if desc else "")[:80]
    return {
        "id": nid,                 # evidence keys rows on id
        "kind": "post",
        "text": (desc or title)[:1200],   # evidence requires text/content/body
        "note_id": nid,
        "title": title,
        "desc": desc,
        "author": author,
        "liked_count": inter.get("likedCount", ""),
        "collected_count": inter.get("collectedCount", ""),
        "comment_count": inter.get("commentCount", ""),
        "share_count": inter.get("shareCount", ""),
        "images": images[:12],
        "type": note.get("type") or "",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True, help="note URL or 24-hex note id")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--proxy", default="", help="egress proxy")
    args = ap.parse_args(argv)

    nid = note_id(args.url)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    status, html = fetch(f"https://www.xiaohongshu.com/explore/{nid}", args.timeout,
                         proxy=args.proxy)
    blob = extract_state(html) if html else ""
    state = load_state(blob)
    row = parse_note(state, blob, nid)

    # a token in the page proves the note is live; capture it as metadata only
    tokens = list(dict.fromkeys(re.findall(r"xsec_token=([A-Za-z0-9%_\-+=]{10,90})", html or "")))

    ok = bool(row.get("desc") or row.get("title"))
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if ok else ("not_found" if status in (404, 200) else "error"),
        "http_status": status,
        "url": f"https://www.xiaohongshu.com/explore/{nid}",
        "state_found": bool(blob),
        "token_seen": bool(tokens),
        "notes": [row] if ok else [],
        "note_id": nid,
        "comment_content_available": False,
        "stop_reason": "OK" if ok else "NOT_FOUND",
        "instances_tried": [{"instance": "www.xiaohongshu.com", "status": status,
                             "bytes": len(html or "")}],
        "authentication": "none: server-rendered state, no login, no cookie, no signature",
        "cookies_read": False,
        "credentials_persisted": False,
        "browser_used": False,
        "limitations": [
            "Reads note body + interaction counts only; comment CONTENT is not in the state.",
            "commentCount tells you how many comments exist, not what they say.",
            "Deleted or never-public ids return a 404 page with no state.",
        ],
    }
    marker = out / "xhs-ssr-note-result.json"
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "note_id", "state_found", "token_seen")},
                     ensure_ascii=True))
    if ok:
        print(json.dumps({"title": row["title"], "comment_count": row["comment_count"],
                          "liked": row["liked_count"], "author": row["author"]},
                         ensure_ascii=True))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
