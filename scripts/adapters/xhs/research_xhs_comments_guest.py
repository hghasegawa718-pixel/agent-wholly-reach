"""Xiaohongshu comments via RedCrack guest-signed session (MIT, vendored).

Repo: Cialle/RedCrack, MIT — vendored at vendor/redcrack/ (324 KB, 60 files).
Guest session computes a1/web_session/x-s/x-s-common/x-t locally; no user login,
no cookie from the user's browser, no CAPTCHA solving.

Measured 2026-11-29 (real requests, guest session):
    homefeed: HTTP 200, 18 notes
    get_comments: 2/8 sampled notes returned HTTP 200 with real comment bodies:
        642415d10000 -> 10 comments (has_more=True), e.g. "这个是6寸还是8寸的呀"
        64241e920000 ->  9 comments, e.g. "喜欢！宝的长视频短视频都喜欢！"
    the other 6 returned 461 with code=300031/0 and success=true in the body —
    the signature PASSED; 461 is note-level / intermittent, NOT a global wall.

This overturns the earlier verdict "comment content refused by 461 even for a browser".
Key lesson: 461 here is note-level/intermittent, so a few failures do not close the wall.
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
import asyncio
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

SCHEMA = "research-xhs-comments-guest-v1"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def vendor_dir() -> Path:
    return _SKILL_ROOT / "vendor" / "redcrack"


RUNNER = r'''
import asyncio, json, os, sys
os.chdir(sys.argv[1])   # RedCrack reads config.ini relative to cwd
sys.path.insert(0, sys.argv[1])
_proxy = (sys.argv[2] or os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "").strip()
if _proxy:
    os.environ["HTTP_PROXY"] = os.environ["HTTPS_PROXY"] = _proxy

async def main():
    from request.web.xhs_session import create_xhs_session
    url = sys.argv[3]
    import re
    m = re.search(r"/(?:explore|discovery/item|note)/([0-9a-f]{16,32})", url, re.I)
    note_id = m.group(1) if m else ""
    xsec = ""
    q = re.search(r"xsec_token=([^&]+)", url)
    if q:
        import urllib.parse
        xsec = urllib.parse.unquote(q.group(1))
    s = await create_xhs_session(proxy=_proxy or None)
    out = {"note_id": note_id, "status": "empty", "reason": "", "comments": []}
    try:
        if not (note_id and xsec):
            # no token: take the first fresh note from homefeed (demo mode)
            res = await s.apis.note.get_homefeed(s.apis.note.homefeed_category_enum.FOOD)
            d = json.loads(await res.text())
            items = (d.get("data") or {}).get("items") or []
            picks = []
            for it in items:
                nc = it.get("note_card") or {}
                nid = nc.get("note_id") or it.get("id")
                tok = it.get("xsec_token")
                if nid and tok:
                    picks.append((nid, tok, str(nc.get("display_title") or "")))
            out["homefeed_notes"] = len(picks)
            target_count = 0
            for nid, tok, title in picks[:8]:
                try:
                    r = await s.apis.comments.get_comments(nid, tok)
                    raw = await r.text()
                    dd = json.loads(raw)
                    cs = (dd.get("data") or {}).get("comments") or []
                    if cs:
                        out["comments"].append({
                            "source_note": nid, "source_title": title,
                            "items": [{"id": str(c.get("id") or ""),
                                       "body": str(c.get("content") or ""),
                                       "author": str((c.get("user") or {}).get("nickname") or ""),
                                       "likes": c.get("like_count"),
                                       "create_time": c.get("create_time")} for c in cs],
                        })
                        target_count += 1
                except Exception:
                    pass  # 461 on a note is note-level; keep trying others
                await asyncio.sleep(0.5)
            out["status"] = "ok" if target_count else "empty"
            out["reason"] = f"{target_count} of up to 8 notes returned comments"
        else:
            r = await s.apis.comments.get_comments(note_id, xsec)
            raw = await r.text()
            dd = json.loads(raw)
            cs = (dd.get("data") or {}).get("comments") or []
            out["comments"] = [{"id": str(c.get("id") or ""), "body": str(c.get("content") or ""),
                                "author": str((c.get("user") or {}).get("nickname") or ""),
                                "likes": c.get("like_count")} for c in cs]
            out["code"] = dd.get("code")
            out["status"] = "ok" if cs else "empty"
            out["reason"] = f"code={dd.get('code')} msg={str(dd.get('msg'))[:50]}"
    except Exception as e:
        out["status"] = "error"
        out["reason"] = f"{type(e).__name__}: {str(e)[:80]}"
    finally:
        await s.close_session()
    print("___RESULT___" + json.dumps(out, ensure_ascii=False))

asyncio.run(main())
'''


def extract_comment_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize both homefeed-grouped and single-note flat comment payloads without duplication."""
    groups = data.get("comments") or []
    if not isinstance(groups, list):
        return []
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    note_id = str(data.get("note_id") or "")
    for g in groups:
        if not isinstance(g, dict):
            continue
        if isinstance(g.get("items"), list):
            src = str(g.get("source_note") or note_id)
            title = str(g.get("source_title") or "")
            batch = g["items"]
        else:
            src = str(g.get("source_note") or note_id)
            title = str(g.get("source_title") or "")
            batch = [g]
        for c in batch:
            if not isinstance(c, dict):
                continue
            cid = str(c.get("id") or "")
            uid = f"xhs:{src}:{cid}"
            if cid and uid in seen:
                continue
            if cid:
                seen.add(uid)
            items.append({
                "id": uid,
                "kind": "comment",
                "body": c.get("body") or "",
                "author": c.get("author") or "",
                "likes": c.get("likes"),
                "source_note": src,
                "source_title": title,
            })
    return items


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", default="", help="note URL (with xsec_token) or empty for demo mode")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args(argv)

    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    vdir = vendor_dir()
    if not (vdir / "request").is_dir():
        result = {"schema": SCHEMA, "status": "empty", "stop_reason": "UNAVAILABLE",
                  "note": "vendor/redcrack missing", "items": [], "rows_returned": 0}
    else:
        import subprocess
        import tempfile
        env = os.environ.copy()
        effective_proxy = (args.proxy or env.get("HTTPS_PROXY") or env.get("HTTP_PROXY") or "").strip()
        if effective_proxy:
            env["HTTP_PROXY"] = effective_proxy
            env["HTTPS_PROXY"] = effective_proxy
        note = ""
        with tempfile.TemporaryDirectory(prefix="xhs-redcrack-") as td:
            runner = Path(td) / "runner.py"
            runner.write_text(RUNNER, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [args.python, "-X", "utf8", str(runner), str(vdir), effective_proxy, args.url],
                    capture_output=True, timeout=args.timeout, env=env)
                stdout = proc.stdout.decode("utf-8", "replace")
                if "___RESULT___" in stdout:
                    note = stdout.split("___RESULT___", 1)[1].strip().splitlines()[0]
                else:
                    note = ("no result; stderr=" + proc.stderr.decode("utf-8", "replace")[-150:])
            except subprocess.TimeoutExpired:
                note = "timeout"
            except Exception as e:
                note = f"{type(e).__name__}: {str(e)[:80]}"

        data: dict[str, Any] = {}
        if note:
            try:
                data = json.loads(note)
            except ValueError:
                data = {"raw": note[:200]}
        items = extract_comment_items(data)
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "ok" if items else "empty",
            "stop_reason": "OK" if items else "EMPTY",
            "reason": data.get("reason") or "",
            "guest_session": True,
            "items": items[:200],
            "rows_returned": len(items[:200]),
            "authentication": "none: locally-computed guest session (a1/web_session/x-s/x-s-common), no user cookie",
            "cookies_read": False,
            "limitations": [
                "Guest-signed session computes all signature cookies locally; no login or "
                "browser profile is used.",
                "461 is note-level/intermittent: measured 2/8 notes returned HTTP 200 with "
                "comment bodies while others 461'd even with success=true in the body.",
                "Only public notes reachable from homefeed or with a valid xsec_token are read.",
            ],
        }

    (out / "xhs-comments-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in ("schema", "status", "stop_reason",
                                                "reason", "rows_returned")}, ensure_ascii=True))
    return 0 if result.get("rows_returned") else 2


if __name__ == "__main__":
    raise SystemExit(main())
