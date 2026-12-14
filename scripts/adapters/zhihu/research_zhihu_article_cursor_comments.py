"""Read Zhihu article comments via cursor-style paging, anonymously.

Earlier adapters probed numeric offsets and stopped at the first page. The
public API actually returns an opaque cursor in paging.next. This adapter
follows those cursors for score and time sorts, then reads each root's child
comments the same way. No login, Cookie, token, profile, CAPTCHA bypass or
identity rotation is used. Raw bytes are hashed but not persisted, and cursor
URLs are reduced to SHA-256 before saving. Samples remain complete=false.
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

import os
import argparse, datetime, hashlib, json, re, sys
from pathlib import Path
from urllib.parse import urlparse
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
from research_zhihu_article_comments import fetch, project
SCHEMA="research-zhihu-article-cursor-comments-v1"

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(s: str|bytes)->str:
    if isinstance(s,str): s=s.encode("utf-8")
    return hashlib.sha256(s).hexdigest()

def article_id(value: str)->str:
    m=re.search(r"/p/(\d+)",value)
    candidate=m.group(1) if m else value.strip()
    if not candidate.isdigit(): raise ValueError("article_id_required")
    return candidate

def paged(url: str, referer: str, timeout: int, proxy: str|None, max_pages: int)->tuple[list[dict], list[dict], dict|None]:
    rows=[]; requests=[]; first=None
    for i in range(max_pages):
        row=fetch(url,referer,timeout,proxy)
        requests.append({"page":i,"url_sha256":sha(row["url"]),"http_status":row.get("http_status"),
                         "raw_bytes":row.get("raw_bytes"),"raw_sha256":row.get("raw_sha256"),
                         "error":row.get("error")})
        p=row.get("payload")
        if not isinstance(p,dict): break
        if first is None: first=p
        rows.extend(p.get("data") or [])
        paging=p.get("paging") or {}
        if paging.get("is_end") or not paging.get("next"): break
        nxt=paging["next"]
        parsed=urlparse(nxt)
        if parsed.scheme!="https" or parsed.netloc!="www.zhihu.com" or not parsed.path.startswith("/api/v4/"):
            break
        url=nxt
    return rows,requests,first

def main(argv=None)->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--article-url",required=True)
    ap.add_argument("--output-dir",required=True)
    ap.add_argument("--proxy",default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout",type=int,default=20)
    ap.add_argument("--max-root-pages",type=int,default=60)
    ap.add_argument("--max-child-pages",type=int,default=20)
    a=ap.parse_args(argv)
    aid=article_id(a.article_url)
    out=Path(a.output_dir).resolve()
    marker=out/"result.json"
    if marker.exists():
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True,exist_ok=True)
    referer=f"https://zhuanlan.zhihu.com/p/{aid}"
    proxy=a.proxy or None
    comments=[]; roots=[]; seen=set(); root_hint=0
    root_requests=[]
    for order in ("score","ts"):
        url=f"https://www.zhihu.com/api/v4/comment_v5/articles/{aid}/root_comment?limit=20&order_by={order}"
        nodes,reqs,first=paged(url,referer,a.timeout,proxy,a.max_root_pages)
        root_requests.append({"order":order,"requests":reqs})
        if first: root_hint=max(root_hint,(first.get("counts") or {}).get("total_counts",0) or 0)
        for n in nodes:
            cid=str(n.get("id"))
            if cid in seen: continue
            seen.add(cid); roots.append(cid); comments.append(project(n,None))
    child_hint=0; child_requests=[]
    for rid in roots:
        url=f"https://www.zhihu.com/api/v4/comment_v5/comment/{rid}/child_comment?order_by=ts&limit=20"
        nodes,reqs,first=paged(url,referer,a.timeout,proxy,a.max_child_pages)
        child_requests.append({"root_id":rid,"requests":reqs})
        if first: child_hint+=(first.get("counts") or {}).get("total_counts",0) or 0
        for n in nodes:
            comments.append(project(n,rid))
    (out/"comments.json").write_text(json.dumps({"schema":SCHEMA,"comments":comments},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    result={"schema":SCHEMA,"retrieved_at":now(),"article_id":aid,"article_url_sha256":sha(referer),
            "root_hint":root_hint,"roots_read":len(roots),"child_hint":child_hint,
            "children_read":len(comments)-len(roots),"comments_total":len(comments),
            "root_requests":root_requests,"child_requests":child_requests,
            "complete":False,"authentication":"none","cookies_read":False,"tokens_read":False,
            "browser_profile_read":False,"challenge_solved":False,"identity_rotated":False,
            "automatic_retries":0,
            "limitations":["Cursor URLs contain site-issued opaque values; only URL SHA-256 is stored.",
                           "Score and time sorts are unioned by comment id; hidden, deleted and review-pending comments remain outside the anonymous window.",
                           "This is the public anonymous window and stays complete=false."]}
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"schema":SCHEMA,"status":"ok","root_hint":root_hint,"roots_read":len(roots),
                      "children_read":len(comments)-len(roots),"complete":False},ensure_ascii=False))
    return 0

if __name__=="__main__": raise SystemExit(main())
