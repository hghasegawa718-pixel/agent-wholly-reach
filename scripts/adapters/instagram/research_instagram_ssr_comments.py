"""Read anonymous Instagram comments embedded in the logged-out post SSR payload.

The public post page ships a Relay __bbox script containing comments_connection
edges. This adapter opens the URL in a fresh non-persistent browser context,
parses those server-rendered comment nodes, and records the page_info cursor.
No user cookie, token, browser profile or login state is read. The standalone
/api/v1 and GraphQL comment endpoints still return the logged-out boundary, so
this is a bounded SSR sample, never a complete thread.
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

import argparse, datetime, hashlib, json, re, subprocess, sys
from pathlib import Path
from typing import Any
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from _browser_runtime import MissingRuntime, node_browser_env
PW_MJS = _SKILL_ROOT / "assets/browser-bridge/pw.mjs"
SCHEMA="research-instagram-ssr-comments-v1"

EXTRACT_JS=r'''(()=>{
 const found=[], seen=new Set(), comments=[];
 const norm=(n)=>({id:n.pk||n.id||null,text:n.text||null,
   author:n.user?.username||null,author_id:n.user?.id||n.user?.pk||null,
   created_at:n.created_at??null,likes:n.comment_like_count??null,
   parent_id:n.parent_comment_id||null,child_count:n.child_comment_count??null});
 const walk=(o,script)=>{if(!o||typeof o!=='object')return;
  if(o.comments_connection&&Array.isArray(o.comments_connection.edges)){
   const c=o.comments_connection;
   found.push({script,edges:c.edges.length,page_info:c.page_info||null});
   for(const e of c.edges){const n=e.node;if(!n)continue;const row=norm(n);
    const key=row.id||JSON.stringify(row);if(seen.has(key))continue;seen.add(key);comments.push(row);}
  }
  for(const k of Object.keys(o))walk(o[k],script);
 };
 [...document.querySelectorAll('script')].forEach((s,i)=>{const t=s.textContent||'';
  if(!t.trim().startsWith('{'))return;try{walk(JSON.parse(t),i);}catch(e){}});
 return JSON.stringify({url:location.href,title:document.title,comments,
   connections:found,login_wall:/登录|Log in|Sign up/.test(document.body.innerText.slice(0,600)),
   text_hint:document.body.innerText.slice(0,300)});
})()'''

def utc_now()->str:return datetime.datetime.now(datetime.timezone.utc).isoformat()

def run_browser(url:str,proxy:str|None,wait_ms:int,timeout_ms:int)->dict[str,Any]:
 try:node,env=node_browser_env()
 except MissingRuntime as exc:return {"error":str(exc)}
 task={"url":url,"persist":False,"headless":True,"waitUntil":"domcontentloaded",
       "timeout":timeout_ms,"executablePath":env["RESEARCH_PUBLIC_BROWSER_EXE"],
       "actions":[{"type":"wait","ms":wait_ms},{"type":"evaluate","js":EXTRACT_JS,"label":"ssr"}],
       "extract":{"title":True,"url":True,"text":False}}
 if proxy:task["proxy"]=proxy
 env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE",None)
 p=subprocess.run([node,str(PW_MJS)],input=json.dumps(task,ensure_ascii=False),text=True,
                  encoding="utf-8",errors="replace",capture_output=True,timeout=timeout_ms//1000+60,env=env)
 try:browser=json.loads(p.stdout.strip()) if p.stdout.strip() else {}
 except ValueError:browser={}
 if not isinstance(browser,dict) or browser.get("ok") is not True:return {"error":"browser_bridge_failed"}
 for row in browser.get("results") or []:
  if row.get("label")=="ssr":
   v=row.get("value")
   try:return json.loads(v) if isinstance(v,str) else v
   except ValueError:return {"error":"ssr_value_unparseable"}
 return {"error":"ssr_action_missing","stderr":p.stderr[-1000:]}

def main()->int:
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument("--url",required=True)
 ap.add_argument("--output-dir",required=True)
 ap.add_argument("--proxy")
 ap.add_argument("--wait-ms",type=int,default=9000)
 ap.add_argument("--timeout-ms",type=int,default=90000)
 a=ap.parse_args()
 if not re.search(r"https://(?:www\.)?instagram\.com/(?:p|reel|reels)/[^/\s]+",a.url):
  print(json.dumps({"schema":SCHEMA,"status":"failed","error":"public_instagram_post_url_required"}))
  return 2
 out=Path(a.output_dir).resolve();marker=out/"instagram-ssr-result.json"
 if marker.exists():
  print(json.dumps({"schema":SCHEMA,"status":"failed","error":"output_directory_already_consumed"}));return 2
 raw=run_browser(a.url,a.proxy,a.wait_ms,a.timeout_ms)
 out.mkdir(parents=True,exist_ok=True)
 raw_file=out/"instagram-ssr-raw.json"
 raw_file.write_text(json.dumps(raw,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 comments=raw.get("comments") or []
 result={"schema":SCHEMA,"retrieved_at":utc_now(),"status":"ok" if comments else "failed",
  "url":a.url,"error":raw.get("error"),"comments":comments,"comments_returned":len(comments),
  "connections":raw.get("connections") or [],"login_wall_visible":bool(raw.get("login_wall")),
  "proxy_used":bool(a.proxy),"complete":False,
  "cookies_read":False,"cookie_values_persisted":False,"automatic_retries":0,
  "limitations":["SSR payload is a bounded logged-out comment window; page_info cursor and GraphQL pagination require a logged-out query that returns code 1675002.",
                 "No user cookie, token, login state or browser profile is used."],
  "files":[{"relative_path":raw_file.name,"bytes":raw_file.stat().st_size,
            "sha256":hashlib.sha256(raw_file.read_bytes()).hexdigest()}]}
 marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print(json.dumps({k:result.get(k) for k in ("schema","status","url","comments_returned","login_wall_visible","error")},ensure_ascii=True))
 return 0 if result["status"]=="ok" else 2

if __name__=="__main__":raise SystemExit(main())
