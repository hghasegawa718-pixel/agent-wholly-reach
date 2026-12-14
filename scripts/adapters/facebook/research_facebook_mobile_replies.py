"""Read public Facebook reply bodies from the anonymous mobile page.

The desktop permalink redirects to login, but m.facebook.com renders public
comment threads with reply bodies in a fresh anonymous browser context. This
adapter reads only that rendered page; it never imports cookies, tokens or a
user browser profile, and it never claims a complete tree.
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
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

HERE = Path(__file__).resolve().parent
SKILL_ROOT = _SKILL_ROOT
sys.path.insert(0, str(HERE))
PW_MJS = SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"
SCHEMA = "research-facebook-mobile-replies-v1"
TIME_RE = re.compile(r"^(刚刚|\d+\s*(秒|分钟|小时|天|周|月|年前?))")


def normalize_url(value: str, comment_id: str | None = None) -> str:
    value = (value or "").strip()
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host.endswith("facebook.com"):
        raise ValueError("public_facebook_https_url_required")
    if parts.username or parts.password:
        raise ValueError("credential_free_url_required")
    path = parts.path
    if path.startswith("/") and len(path.split("/")) >= 4:
        pieces = path.split("/")
        if pieces[1] in ("permalink.php", "story.php", "photo.php"):
            pass
        else:
            path = "/" + "/".join(pieces[1:4])
    query = {}
    if comment_id:
        query["comment_id"] = str(comment_id).strip()
    return urlunsplit(("https", "m.facebook.com", path,
                       "&".join(f"{k}={v}" for k, v in query.items()), ""))


def extract_js() -> str:
    return r"""(() => {
const rows=[], roots=[];
const hrefOf=(el)=>el.getAttribute('href')||'';
const blockOf=(el)=>{let cur=el;for(let i=0;i<7 && cur;i++){cur=cur.parentElement;const t=(cur&&cur.innerText||'').trim();if(t && t.length>20 && t.includes('\n'))return t.slice(0,1200);}return '';};
for(const a of document.querySelectorAll('a[href*="reply_comment_id"]')){
 const u=new URL(hrefOf(a),location.href);
 const reply_id=u.searchParams.get('reply_comment_id');
 const parent=u.searchParams.get('comment_id');
 if(!reply_id)continue;
 rows.push({reply_id,parent,text:blockOf(a)});
}
for(const a of document.querySelectorAll('a[href*="comment_id"]')){
 const u=new URL(hrefOf(a),location.href);
 const raw=u.searchParams.get('comment_id')||'';
 let id='';
 if(/^\d+$/.test(raw)){ id=raw; }
 else {
  let decoded='';try{decoded=decodeURIComponent(escape(atob(raw.replace(/-/g,'+').replace(/_/g,'/'))));}catch(e){decoded='';}
  if(decoded.startsWith('comment:')) id=decoded.split('_').slice(1).join('_');
 }
 if(!id)continue;
 roots.push({id,text:blockOf(a)});
}
return JSON.stringify({url:location.href,replies:rows,roots:roots,text:(document.body.innerText||'').slice(0,60000)});
})()"""


def expand_reply_js() -> str:
    """Click bounded public 'view replies' controls in the rendered page.

    Only visible controls are clicked. Each handled element is marked so a
    later pass cannot collapse it. No hidden state, login prompt or challenge
    is touched; the returned counts are evidence, not a completeness claim.
    """
    return r"""(() => {
const re=/^(?:全部|查看)\s*\d+\s*条回复$|^(?:View|See)\s+(?:all\s+)?\d+\s+repl(?:y|ies)$/i;
let matched=0, clicked=0;
for(const el of document.querySelectorAll('a,div,span,button')){
 const t=(el.innerText||'').trim();
 if(!re.test(t)) continue;
 matched++;
 if(el.getAttribute('data-drl-fb-reply-expanded')==='1') continue;
 el.setAttribute('data-drl-fb-reply-expanded','1');
 try{el.click();clicked++;}catch(e){}
}
return JSON.stringify({matched:matched,clicked:clicked});
})()"""


def parse_block(text: str) -> dict:
    lines = [re.sub(r"\s+", " ", row.replace("\ufeff", "").replace("\u200b", "")).strip()
             for row in (text or "").splitlines()]
    lines = [row for row in lines if row and row not in ("回复", "展开", "赞")]
    if not lines:
        return {"author": None, "body": None, "time_hint": None}
    author = lines[0]
    body, time_hint = [], None
    for row in lines[1:]:
        if TIME_RE.match(row):
            time_hint = row
            break
        if row.startswith(("查看 ", "全部", "最相关", "最新发布")):
            break
        body.append(row)
    return {"author": author[:120], "body": "\n".join(body)[:4000] or None,
            "time_hint": time_hint}


def browser_runtime():
    from research_douyin_comments import _browser_runtime
    return _browser_runtime()


def root_ids(args) -> list[str]:
    raw = args.comment_id or []
    if not isinstance(raw, (list, tuple)):
        raw = [raw]
    ids: list[str] = []
    for value in raw:
        for item in str(value).split(","):
            item = item.strip()
            if item and item not in ids:
                ids.append(item)
    return ids


def comment_ids_from_url(value: str) -> list[str]:
    """Read a root comment id from a pasted public permalink query."""
    query = parse_qs(urlsplit((value or "").strip()).query)
    ids: list[str] = []
    for item in query.get("comment_id") or []:
        for part in str(item).split(","):
            part = part.strip()
            if part.isdigit() and part not in ids:
                ids.append(part)
    return ids


def resolve_targets(targets: list[dict], replies: list[dict]) -> list[dict]:
    """Mark a requested id that actually resolved to a reply's parent thread."""
    by_id = {row["id"]: row for row in replies}
    out = []
    for target in targets:
        row = dict(target)
        match = by_id.get(str(row.get("id") or ""))
        if match:
            row["requested_id_is_reply"] = True
            row["resolved_root_id"] = match.get("parent_hint")
        else:
            row["requested_id_is_reply"] = False
            row["resolved_root_id"] = row.get("id")
        out.append(row)
    return out


def run(args) -> dict:
    node, modules, browser = browser_runtime()
    ids = root_ids(args) or comment_ids_from_url(args.url)
    pages = ids or [None]
    first_url = normalize_url(args.url, ids[0] if ids else None)
    actions: list[dict] = []
    labels: list[str] = []
    expansion_labels: list[str] = []
    for index, root in enumerate(pages):
        if index:
            actions.append({"type": "goto", "url": normalize_url(args.url, root),
                            "waitUntil": "domcontentloaded"})
        actions.append({"type": "wait", "ms": 6000 if index == 0 else 4500})
        for _ in range(args.scrolls):
            actions += [{"type": "scroll", "y": 1300}, {"type": "wait", "ms": 900}]
        if not args.no_expand:
            for pass_no in range(args.expand_passes):
                label = f"expand_{index}_{pass_no}"
                expansion_labels.append(label)
                actions += [
                    {"type": "evaluate", "js": expand_reply_js(), "label": label},
                    {"type": "wait", "ms": 1500},
                ]
        label = f"fb_{index}"
        labels.append(label)
        actions.append({"type": "evaluate", "js": extract_js(), "label": label})
    task = {"url": first_url, "persist": False, "headless": True,
            "timeout": args.timeout * 1000, "executablePath": str(browser),
            "waitUntil": "domcontentloaded", "actions": actions,
            "extract": {"title": False, "url": False, "text": False}}
    if args.proxy:
        task["proxy"] = args.proxy
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(modules)
    env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE", None)
    proc = subprocess.run([node, str(PW_MJS)], input=json.dumps(task, ensure_ascii=False),
                          text=True, encoding="utf-8", errors="replace",
                          capture_output=True, timeout=args.timeout * 2, env=env)
    observations: dict[str, dict] = {}
    expansion: dict[str, dict] = {}
    try:
        result = json.loads(proc.stdout.strip())
        for row in result.get("results") or []:
            label = row.get("label")
            if label in labels and isinstance(row.get("value"), str):
                try:
                    observations[label] = json.loads(row["value"])
                except (ValueError, TypeError):
                    pass
            if label in expansion_labels and isinstance(row.get("value"), str):
                try:
                    expansion[label] = json.loads(row["value"])
                except (ValueError, TypeError):
                    pass
    except (ValueError, TypeError):
        pass
    replies, reply_seen = [], set()
    visible, visible_seen = [], set()
    targets, texts = [], []
    for index, root in enumerate(pages):
        parsed = observations.get(f"fb_{index}") or {}
        text = parsed.get("text") or ""
        texts.append(text)
        for row in parsed.get("replies") or []:
            rid = str(row.get("reply_id") or "")
            if not rid or rid in reply_seen:
                continue
            info = parse_block(row.get("text") or "")
            if not info["body"]:
                continue
            reply_seen.add(rid)
            replies.append({"id": rid,
                            "parent_hint": str(row.get("parent") or root or ""), **info})
        for row in parsed.get("roots") or []:
            rid = str(row.get("id") or "")
            if not rid or rid in visible_seen:
                continue
            info = parse_block(row.get("text") or "")
            if not info["body"]:
                continue
            visible_seen.add(rid)
            visible.append({"id": rid, **info})
        target = {"id": root, "author": None, "body": None, "time_hint": None}
        if root and "\u6700\u76f8\u5173" in text:
            target.update(parse_block(text.split("\u6700\u76f8\u5173", 1)[1][:900]))
        if target["body"]:
            targets.append(target)
    reply_ids = {row["id"] for row in replies}
    targets = resolve_targets(targets, replies)
    other = [row for row in visible if row["id"] not in reply_ids]
    source_urls = [normalize_url(args.url, root) for root in pages]
    return {
        "schema": SCHEMA,
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok" if (targets or replies or other) else "no_comments",
        "source_url": first_url, "source_urls": source_urls,
        "requested_comment_ids": ids,
        "authentication": "none", "cookies_read": False, "profile_reused": False,
        "proxy_used": bool(args.proxy), "browser": str(browser),
        "page_text_sha256": hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest(),
        "page_text_chars": sum(len(text) for text in texts),
        "target_root": targets[0] if targets else {"id": ids[0] if ids else None,
                                                   "author": None, "body": None, "time_hint": None},
        "target_roots": targets, "replies": replies, "other_visible_comments": other,
        "returned": {"target_roots": len(targets), "replies": len(replies),
                     "other_visible": len(other)},
        "reply_expansion": {
            "enabled": not args.no_expand,
            "passes": 0 if args.no_expand else args.expand_passes,
            "clicks": sum(int(v.get("clicked") or 0) for v in expansion.values()),
            "per_page": [
                {"page": index,
                 "passes": [
                     expansion.get(f"expand_{index}_{pass_no}", {})
                     for pass_no in range(0 if args.no_expand else args.expand_passes)
                 ]}
                for index in range(len(pages))
            ],
        },
        "complete": False,
        "limitations": [
            "Rendered public mobile pages are bounded anonymous samples; reply_count and page totals are hints.",
            "A reply's parent_hint comes from the public permalink query, not from a verified server parent id.",
            "The target root body is parsed from rendered thread text after the most-relevant marker.",
            "No login state, cookie, token or browser profile is read or packaged; no challenge is bypassed.",
        ],
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True, help="public Facebook post URL")
    p.add_argument("--comment-id", action="append",
                   help="numeric root comment id; repeat or comma-separate for a bounded batch")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--proxy", help="optional local proxy URL")
    p.add_argument("--scrolls", type=int, default=4)
    p.add_argument("--expand-passes", type=int, default=2,
                   help="bounded passes over visible 'view replies' controls")
    p.add_argument("--no-expand", action="store_true",
                   help="skip the visible reply expansion step")
    p.add_argument("--timeout", type=int, default=90)
    args = p.parse_args(argv)
    if args.expand_passes < 0 or args.expand_passes > 5:
        p.error("--expand-passes must be between 0 and 5")
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    payload = run(args)
    (out / "facebook-mobile-replies-result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": payload["status"],
                      "root_ids": payload["requested_comment_ids"],
                      "target_roots": payload["returned"]["target_roots"],
                      "replies": payload["returned"]["replies"],
                      "other_visible": payload["returned"]["other_visible"]}, ensure_ascii=True))
    return 0 if payload["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
