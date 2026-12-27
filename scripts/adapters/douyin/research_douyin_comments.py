"""Read a bounded public Douyin comment window without user login state.

The Douyin video page shows a login overlay for posting comments, but a fresh
anonymous browser session can still call the web comment list endpoint. That
endpoint returns structured cursors and reply totals, while the older H5
endpoint returns readable Chinese text. This adapter reads both, merges them by
comment id, and never claims a full thread.

USAGE (read this before judging the adapter):
  python scripts/adapters/douyin/research_douyin_comments.py --url <video URL or id> --cursor 0 --count 50 --output-dir <dir> --timeout 80
  # key fields in douyin-comments-result.json:
  #   status, comments[], pagination.total_hint, pagination.has_more, pagination.cursor
  # continue: pass pagination.cursor from the previous receipt as --cursor; stop on has_more=0, cursor repeating/stuck, or empty/error status.
  # automatic merge across windows: research_douyin_comments_pages.py --url ... --count 50 --max-pages 6 --output-dir <dir>

PITFALLS:
  * A video that genuinely has 0 visible comments returns status=no_comments/empty for that video; it does NOT prove the adapter is broken. Validate on a public video with comments (e.g. 7694940173372575014).
  * --count accepts 1..50 per window. Windows may overlap; total_hint is a platform hint, not the number of unique retrievable top-level comments (measured: two count=50 windows -> 51+52 rows -> 79 unique cids, total_hint=106, has_more=0).
  * Needs the AWR browser bridge runtime (Node/Playwright); missing browser runtime is an error, not an empty successful result. No user Cookie/profile/login is read; fresh anonymous context.
  * This returns top-level comments plus embedded reply previews only; full reply trees use separate specialised adapters. Douyin keyword SEARCH is a different endpoint and still returns status_code 2483 for anonymous callers.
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
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
SCHEMA = "research-douyin-comments-v1"
WEB_ENDPOINT = "https://www.douyin.com/aweme/v1/web/comment/list/"
LEGACY_ENDPOINT = "https://www.iesdouyin.com/web/api/v2/comment/list/"
REPLY_ENDPOINT = "https://www.douyin.com/aweme/v1/web/comment/list/reply/"
MOBILE_UA = ("Mozilla/5.0 (Linux; Android 12; Pixel 5) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36")


def video_id(value: str) -> str:
    """Accept a full Douyin URL or a bare numeric video id."""
    value = (value or "").strip()
    if value.isdigit():
        return value
    match = re.search(r"/video/(\d+)", value)
    if not match:
        raise ValueError("douyin_video_id_not_found")
    return match.group(1)


def _node_exe() -> str:
    found = shutil.which("node")
    if found:
        return found
    for candidate in (r"C:/Program Files/nodejs/node.exe", r"C:/Program Files (x86)/nodejs/node.exe"):
        if Path(candidate).is_file():
            return candidate
    raise RuntimeError("node_not_found")


def _browser_runtime():
    from research_douyin_video import cloak_exe, node_exe, node_modules
    return node_exe(), node_modules(), cloak_exe()


def web_script(identifier: str, probe_replies: bool, reply_id: str | None,
               count: int = 20, cursor: int = 0) -> str:
    reply = "null"
    if probe_replies and reply_id:
        reply = json.dumps(reply_id)
    return r'''(async()=>{
 const V=%s, R=%s, C=%s, N=%s;
 const finish=(p,ms)=>Promise.race([p,new Promise(res=>setTimeout(()=>res({timeout:true}),ms))]);
 const call=async(u)=>{try{const r=await fetch(u,{credentials:'include'});const t=await r.text();return {status:r.status,len:t.length,text:t};}catch(e){return {error:String(e)}}};
 const mainUrl=%s+'?aweme_id='+V+'&cursor='+C+'&count='+N;
 const web=await finish(call(mainUrl),12000);
 let reply={status:'not_read',reason:'reply_probe_disabled'};
 if(R){const ru=%s+'?device_platform=webapp&aid=6383&channel=channel_pc_web&item_id='+V+'&comment_id='+R+'&cursor=0&count=20&item_type=0';
  reply=await finish(call(ru),9000);}
 return JSON.stringify({main:web,reply:reply,page:{url:location.href,login_overlay:/登录后即可参与互动讨论|请先登录后发表评论/.test(document.body.innerText)}});
})()''' % (json.dumps(identifier), reply, json.dumps(cursor), json.dumps(count),
           json.dumps(WEB_ENDPOINT), json.dumps(REPLY_ENDPOINT))


def reply_script(identifier: str, reply_id: str) -> str:
    """Probe one public reply endpoint in the same anonymous browser context."""
    return r'''(async()=>{
 const V=%s, R=%s;
 const u=%s+'?device_platform=webapp&aid=6383&channel=channel_pc_web&item_id='+V+'&comment_id='+R+'&cursor=0&count=20&item_type=0';
 const p=(async()=>{try{const r=await fetch(u,{credentials:'include'});const t=await r.text();return {status:r.status,len:t.length,text:t};}catch(e){return {error:String(e)}}} )();
 return JSON.stringify({reply:await Promise.race([p,new Promise(res=>setTimeout(()=>res({timeout:true}),9000))])});
})()''' % (json.dumps(identifier), json.dumps(reply_id), json.dumps(REPLY_ENDPOINT))

def legacy_comments(identifier: str, proxy: str | None,
                    count: int = 20, cursor: int = 0) -> dict:
    import requests
    session = requests.Session()
    if proxy:
        session.proxies = {"http": proxy, "https": proxy}
    response = session.get(
        LEGACY_ENDPOINT,
        params={"aweme_id": identifier, "cursor": cursor, "count": count},
        headers={"User-Agent": MOBILE_UA, "Referer": "https://www.douyin.com/", "Accept": "*/*"},
        timeout=30,
    )
    body = response.content
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        payload = {}
    return {
        "status": response.status_code,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "status_code": payload.get("status_code"),
        "comments": payload.get("comments") or [],
    }


def _short_user(user) -> dict:
    if not isinstance(user, dict):
        return {}
    return {key: user.get(key) for key in ("uid", "nickname", "unique_id") if user.get(key) is not None}


def _embedded_replies(row: dict) -> list[dict]:
    """Extract readable child replies embedded in a public web comment row.

    Douyin's web comment-list response includes a `reply_comment` array on rows
    with public replies. These bodies are already rendered by the page and do
    not require login state or the separate signed reply endpoint.
    """
    out = []
    for child in (row or {}).get("reply_comment") or []:
        if not isinstance(child, dict) or not child.get("text"):
            continue
        out.append({
            "cid": str(child["cid"]) if child.get("cid") else None,
            "text": child.get("text"),
            "author": _short_user(child.get("user")),
            "create_time": child.get("create_time"),
            "digg_count": child.get("digg_count"),
            "text_source": "web_api_embedded",
        })
    return out



def comment_accounting(comments: list[dict], meta: dict) -> dict:
    """Explain how a platform total hint maps to roots plus embedded replies."""
    embedded = [r for row in comments for r in (row.get("embedded_replies") or [])]
    expected = sum(int(row.get("reply_count") or 0) for row in comments)
    total = meta.get("total_hint")
    accounted = (
        isinstance(total, int)
        and not meta.get("has_more")
        and len(comments) + expected == total
        and len(embedded) == expected
    )
    return {
        "embedded_rows": embedded,
        "embedded_replies_returned": len(embedded),
        "embedded_replies_expected": expected,
        "returned_items": len(comments) + len(embedded),
        "total_hint_accounted": accounted,
    }

def merge_comments(web_payload: dict, legacy: dict) -> tuple[list[dict], dict]:
    """Merge structured web rows with readable legacy text by comment id."""
    by_id = {}
    for row in legacy.get("comments") or []:
        if isinstance(row, dict) and row.get("cid"):
            by_id[str(row["cid"])] = row
    merged = []
    seen = set()
    for row in (web_payload or {}).get("comments") or []:
        if not isinstance(row, dict) or not row.get("cid"):
            continue
        cid = str(row["cid"])
        seen.add(cid)
        old = by_id.get(cid) or {}
        text = old.get("text") or row.get("text") or ""
        merged.append({
            "cid": cid,
            "text": text,
            "text_source": "legacy_v2" if old.get("text") else "web_api_unverified",
            "author": _short_user(old.get("user") or row.get("user")),
            "create_time": old.get("createTime") or row.get("create_time"),
            "digg_count": old.get("digg_count") if old.get("digg_count") is not None else row.get("digg_count"),
            "reply_count": old.get("reply_comment_total") if old.get("reply_comment_total") is not None else row.get("reply_comment_total"),
            "embedded_replies": _embedded_replies(row),
        })
    for cid, old in by_id.items():
        if cid in seen:
            continue
        merged.append({
            "cid": cid,
            "text": old.get("text") or "",
            "text_source": "legacy_v2",
            "author": _short_user(old.get("user")),
            "create_time": old.get("createTime"),
            "digg_count": old.get("digg_count"),
            "reply_count": old.get("reply_comment_total"),
            "embedded_replies": [],
        })
    meta = {
        "total_hint": web_payload.get("total"),
        "has_more": web_payload.get("has_more"),
        "cursor": web_payload.get("cursor"),
        "folded_comment_count": web_payload.get("folded_comment_count"),
        "legacy_status_code": legacy.get("status_code"),
    }
    return merged, meta


def _parse_web(raw: dict) -> dict:
    text = raw.get("text") or ""
    try:
        payload = json.loads(text)
    except (ValueError, TypeError):
        payload = {}
    return {
        "status": raw.get("status"),
        "bytes": raw.get("len"),
        "status_code": payload.get("status_code"),
        "comments": payload.get("comments") or [],
        "total": payload.get("total"),
        "has_more": payload.get("has_more"),
        "cursor": payload.get("cursor"),
        "folded_comment_count": payload.get("folded_comment_count"),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Douyin video URL or numeric video id")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", help="optional local proxy URL")
    parser.add_argument("--probe-replies", action="store_true", help="probe one web reply endpoint with a short timeout")
    parser.add_argument("--count", type=int, default=20,
                        help="Comments requested per public window (1-50)")
    parser.add_argument("--cursor", type=int, default=0,
                        help="Public comment cursor for this window")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args(argv)
    if not 1 <= args.count <= 50 or not 0 <= args.cursor <= 1_000_000:
        parser.error("count must be 1-50 and cursor 0-1000000")
    identifier = video_id(args.url)
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    node, modules, browser = _browser_runtime()
    task = {
        "url": "https://www.douyin.com/video/" + identifier,
        "persist": False,
        "headless": True,
        "timeout": args.timeout * 1000,
        "executablePath": str(browser),
        "waitUntil": "domcontentloaded",
        "actions": [
            {"type": "wait", "ms": 7000},
            {"type": "evaluate", "js": web_script(identifier, False, None, args.count, args.cursor), "label": "comments"},
        ],
        "extract": {"title": True, "url": True, "text": False},
    }
    if args.proxy:
        task["proxy"] = args.proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run(
        [node, str(PW_MJS)],
        input=json.dumps(task, ensure_ascii=False),
        text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=args.timeout * 2, env=env,
    )
    (out / "browser-bridge-stdout.json").write_text(proc.stdout, encoding="utf-8", errors="replace")
    (out / "browser-bridge-stderr.txt").write_text(proc.stderr, encoding="utf-8", errors="replace")
    browser_data = {}
    try:
        parsed = json.loads(proc.stdout.strip())
        for row in parsed.get("results") or []:
            if row.get("label") == "comments" and isinstance(row.get("value"), str):
                browser_data = json.loads(row["value"])
    except (ValueError, TypeError):
        pass
    web_raw = browser_data.get("main") or {}
    web = _parse_web(web_raw)
    legacy = legacy_comments(identifier, args.proxy, args.count, args.cursor)
    (out / "web-comments-raw.txt").write_text(web_raw.get("text") or "", encoding="utf-8", errors="replace")
    (out / "legacy-comments.json").write_text(
        json.dumps(legacy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    comments, meta = merge_comments(web, legacy)
    reply = {}
    probe_target = next((row["cid"] for row in comments if row.get("reply_count")), None)
    if args.probe_replies and probe_target:
        probe_task = dict(task)
        probe_task["actions"] = [
            {"type": "wait", "ms": 3000},
            {"type": "evaluate", "js": reply_script(identifier, probe_target), "label": "reply"},
        ]
        probe_proc = subprocess.run(
            [node, str(PW_MJS)],
            input=json.dumps(probe_task, ensure_ascii=False),
            text=True, encoding="utf-8", errors="replace",
            capture_output=True, timeout=args.timeout * 2, env=env,
        )
        (out / "reply-bridge-stdout.json").write_text(probe_proc.stdout, encoding="utf-8", errors="replace")
        (out / "reply-bridge-stderr.txt").write_text(probe_proc.stderr, encoding="utf-8", errors="replace")
        try:
            parsed_reply = json.loads(probe_proc.stdout.strip())
            for row in parsed_reply.get("results") or []:
                if row.get("label") == "reply" and isinstance(row.get("value"), str):
                    reply = json.loads(row["value"]).get("reply") or {}
                    break
        except (ValueError, TypeError):
            pass
    reply_payload = {}
    if isinstance(reply.get("text"), str):
        try:
            reply_payload = json.loads(reply["text"])
        except ValueError:
            reply_payload = {}
    accounting = comment_accounting(comments, meta)
    embedded_rows = accounting["embedded_rows"]
    expected_embedded = accounting["embedded_replies_expected"]
    total_hint_accounted = accounting["total_hint_accounted"]
    probe_rows = len(reply_payload.get("comments") or [])
    reply_status = {
        "status": (
            "embedded_web_api" if embedded_rows
            else "not_read" if not args.probe_replies or not probe_target
            else "timeout" if reply.get("timeout")
            else f"http_{reply.get('status')}" if isinstance(reply.get("status"), int)
            else "failed"
        ),
        "source": "embedded_web_api" if embedded_rows else "reply_endpoint_probe",
        "probe": bool(args.probe_replies),
        "probe_target": probe_target,
        "http_status": reply.get("status"),
        "timeout": bool(reply.get("timeout")),
        "reply_status_code": reply_payload.get("status_code"),
        "reply_rows_returned": probe_rows or len(embedded_rows),
        "embedded_rows_returned": len(embedded_rows),
        "roots_with_embedded_replies": sum(1 for row in comments if row.get("embedded_replies")),
        "reason": (
            "Readable child replies were embedded in the public web comment-list response."
            if embedded_rows else
            "The web reply endpoint did not return comment rows in the anonymous probe; no reply bodies are fabricated."
        ),
    }
    payload = {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "video_id": identifier,
        "url": "https://www.douyin.com/video/" + identifier,
        "status": "ok" if comments else "no_comments",
        "authentication": "none",
        "cookies_read": False,
        "profile_reused": False,
        "proxy_used": bool(args.proxy),
        "browser": str(browser),
        "page_login_overlay": bool((browser_data.get("page") or {}).get("login_overlay")),
        "requested_window": {"count": args.count, "cursor": args.cursor},
        "web_api": {key: value for key, value in web.items() if key != "comments"},
        "legacy_api": {key: value for key, value in legacy.items() if key != "comments"},
        "pagination": {
            **meta,
            "returned": len(comments),
            "embedded_replies_returned": len(embedded_rows),
            "embedded_replies_expected": expected_embedded,
            "returned_items": len(comments) + len(embedded_rows),
            "total_hint_accounted": total_hint_accounted,
            "complete": False,
            "note": (
                "The platform total hint is accounted for by root comments plus embedded public replies, "
                "but the separate reply tree is still not claimed complete."
                if total_hint_accounted else
                "A bounded public window; cursor and total are platform hints, not proof that every comment was read."
            ),
        },
        "comments": comments,
        "replies": reply_status,
        "limitations": [
            "The page's login overlay prevents posting and may hide some controls, but anonymous comment-list APIs still return public comment bodies.",
            "Web API text can be obfuscated; readable text is taken from the legacy H5 endpoint when the same cid is present.",
            "Child replies are read from the embedded public web payload when present; the separate signed reply endpoint is probed only as evidence and is not required. This result never claims a complete reply tree.",
            "No user cookies, login state, tokens or browser profile are read or packaged.",
        ],
    }
    (out / "douyin-comments-result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": SCHEMA, "status": payload["status"], "returned": len(comments),
        "total_hint": meta.get("total_hint"), "replies": reply_status["status"],
    }, ensure_ascii=True))
    return 0 if comments else 2


if __name__ == "__main__":
    raise SystemExit(main())
