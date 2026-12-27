"""Read public Tumblr post images from the canonical path, anonymously.

An ephemeral cloak browser opens a public canonical post and reads only public
DOM image sources. No cookies, tokens, profile, captcha bypass or identity
rotation is used. Images are downloaded, passed through the mandatory media
reader, and emitted as model-ready visual_review paths. Results are bounded
and complete=false.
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

import argparse, datetime, hashlib, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, ProxyHandler, build_opener
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
import research_xhs_browser as xb
READER=_ROOT / "runtime" / "research_media_full_read.py"
SCHEMA="research-tumblr-post-media-v1"

def _resolve_browser_bridge():
    if xb.PW_MJS.is_file(): return
    env_drl = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    for base in ([Path(env_drl)] if env_drl else []) + [HERE.parent.parent / "deep-research-loop", Path.home()/".codex/skills/deep-research-loop", Path.home()/".codex/plugins/deep-research-loop/skills/deep-research-loop"]:
        cand=base/"assets"/"browser-bridge"/"pw.mjs"
        if cand.is_file(): xb.PW_MJS=cand; return

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def post_id(value):
    m=re.search(r"/(?:post/)?(\d+)",value)
    if not m: raise ValueError("tumblr_post_id_required")
    return m.group(1)

MEDIA_JS=r"""(() => {
  const out={url:location.href,title:document.title,body:(document.body.innerText||'').slice(0,8000)};
  const imgs=[...document.querySelectorAll('img')].map(x=>({src:x.currentSrc||x.src||'',alt:(x.alt||'').slice(0,300),w:x.naturalWidth,h:x.naturalHeight}));
  out.images=imgs.filter(x=>x.src.includes('media.tumblr.com') && !/avatar|badge|default_avatar|s64x64|s96x96|s40x40|s30x30/i.test(x.src)).slice(0,50);
  out.videos=[...document.querySelectorAll('video')].map(x=>({src:x.currentSrc||x.src||'',poster:x.poster||''}));
  return JSON.stringify(out);
})()"""

def variants(src):
    out=[]
    for size in ("s2048x2048","s1280x1280","s640x640"):
        v=re.sub(r"/s\d+x\d+(?:_\d+)?/",f"/{size}/",src)
        if v!=src: out.append(v)
    out.append(src)
    seen=set(); return [x for x in out if not (x in seen or seen.add(x))]

def fetch_image(url,proxy,timeout,limit):
    opener=build_opener(ProxyHandler({"http":proxy,"https":proxy})) if proxy else build_opener()
    req=Request(url,headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.tumblr.com/"})
    with opener.open(req,timeout=min(timeout,90)) as r:
        return r.read(limit+1)[:limit],r.headers.get("content-type","")

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url",required=True)
    ap.add_argument("--output-dir",required=True)
    ap.add_argument("--proxy",default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout",type=int,default=120)
    ap.add_argument("--wait-ms",type=int,default=7000)
    ap.add_argument("--max-images",type=int,default=20)
    ap.add_argument("--max-image-mb",type=int,default=30)
    a=ap.parse_args(argv)
    pid=post_id(a.url)
    out=Path(a.output_dir).resolve(); marker=out/"tumblr-post-media-result.json"
    if marker.exists():
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"output_directory_already_consumed"})); return 2
    out.mkdir(parents=True,exist_ok=True); _resolve_browser_bridge()
    task={"url":a.url,"persist":False,"headless":True,"waitUntil":"domcontentloaded","timeout":a.timeout*1000,
          "proxy":a.proxy,"executablePath":str(xb._cloak_exe()),
          "actions":[{"type":"wait","ms":a.wait_ms},{"type":"evaluate","js":MEDIA_JS,"label":"tumblr_media"}],
          "extract":{"title":True,"url":True,"text":False}}
    env=os.environ.copy(); env["PLAYWRIGHT_NODE_MODULES"]=str(xb._node_modules()); env.pop("RESEARCH_PUBLIC_BROWSER_PROFILE",None)
    proc=subprocess.run([xb._node_exe(),str(xb.PW_MJS)],input=json.dumps(task,ensure_ascii=False),text=True,
                        encoding="utf-8",errors="replace",capture_output=True,timeout=a.timeout+90,env=env)
    (out/"browser-bridge-stdout.json").write_text(proc.stdout,encoding="utf-8",errors="replace")
    (out/"browser-bridge-stderr.txt").write_text(proc.stderr,encoding="utf-8",errors="replace")
    b=json.loads(proc.stdout) if proc.stdout.strip() else {}
    row=next((r for r in b.get("results",[]) if r.get("label")=="tumblr_media"),{})
    if not isinstance(row.get("value"),str):
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"browser_media_unavailable"})); return 2
    dom=json.loads(row["value"])
    items=[]
    for idx,img in enumerate((dom.get("images") or [])[:max(0,a.max_images)]):
        entry={"index":idx,"alt":img.get("alt"),"natural_size":[img.get("w"),img.get("h")],
               "status":"failed","host":urlsplit(img["src"]).netloc,
               "url_sha256":hashlib.sha256(img["src"].encode()).hexdigest()}
        for url in variants(img["src"]):
            try:
                raw,ct=fetch_image(url,a.proxy,a.timeout,a.max_image_mb*1024*1024)
            except Exception as exc:
                entry["last_error"]=type(exc).__name__; continue
            source=out/f"image-{idx}.bin"; source.write_bytes(raw)
            rdir=out/f"read-{idx}"; rdir.mkdir(exist_ok=True)
            suffix=".png" if "png" in ct.lower() else ".gif" if "gif" in ct.lower() else ".webp" if "webp" in ct.lower() else ".jpg"
            cmd=[sys.executable,str(READER),"--url","https://local.invalid/image"+suffix,"--local-file",str(source),
                 "--output-dir",str(rdir),"--proxy",a.proxy,"--timeout",str(a.timeout)]
            rproc=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=a.timeout+180)
            rpath=rdir/"media-full-read-result.json"
            entry.update({"status":"ok" if rpath.is_file() else "media_read_error",
                          "bytes":len(raw),"sha256":sha(source),"content_type":ct,
                          "selected_url_sha256":hashlib.sha256(url.encode()).hexdigest(),
                          "media_read_receipt":str(rpath.relative_to(out)) if rpath.is_file() else None,
                          "media_read_receipt_sha256":sha(rpath) if rpath.is_file() else None,
                          "stderr":None if rpath.is_file() else rproc.stderr[-300:]})
            if rpath.is_file():
                rd=json.loads(rpath.read_text(encoding="utf-8"))
                entry["visual_review_paths"]=[x.get("absolute_path") for x in (rd.get("visual_review") or {}).get("images",[])]
            break
        items.append(entry)
    result={"schema":SCHEMA,"retrieved_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "post_id":pid,"url_sha256":hashlib.sha256(a.url.encode()).hexdigest(),
            "browser_url":b.get("url"),"browser_title":b.get("title"),
            "post_body":(dom.get("body") or "")[:8000],
            "media_found":{"images":len(dom.get("images") or []),"videos":len(dom.get("videos") or [])},
            "items":items,"complete":False,"authentication":"none","cookies_read":False,"tokens_read":False,
            "browser_profile_read":False,"challenge_solved":False,"identity_rotated":False,
            "automatic_retries":0,
            "limitations":["Only public images present in canonical SSR DOM are read.",
                           "Tumblr may expose only a thumbnail variant; failed larger variants are not fabricated.",
                           "The model must call view_image on every visual_review path before drawing conclusions."]}
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"schema":SCHEMA,"status":"ok","post_id":pid,"images":len(items),
                      "visual_review_paths":sum(len(x.get("visual_review_paths") or []) for x in items),
                      "complete":False},ensure_ascii=False))
    return 0

if __name__=="__main__": raise SystemExit(main())
