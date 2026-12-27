"""Read public X/Twitter post video anonymously via FxTwitter metadata.

Fetches the first-party-independent public FxTwitter status JSON, selects a
public mp4 variant, downloads it and runs the mandatory media reader for
frames, contact sheet, AAC audio, local ASR and metadata. No login, cookie,
token, browser profile, captcha bypass or identity rotation is used. Signed or
token-like values are not stored in the result; raw public FxTwitter JSON and
SHA-256 receipts are kept separately. complete=false.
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
import argparse, datetime, hashlib, json, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
READER=_ROOT / "runtime" / "research_media_full_read.py"
SCHEMA="research-x-video-media-v1"
API="https://api.fxtwitter.com/status/"
ID_RE=re.compile(r"(?:status/|statuses/)(\d+)")

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def status_id(value):
    m=ID_RE.search(value or "")
    candidate=m.group(1) if m else (value or "").strip()
    if not candidate.isdigit(): raise ValueError("x_status_id_required")
    return candidate

def fetch_json(url,proxy,timeout):
    handlers=[] if not proxy else [ProxyHandler({"http":proxy,"https":proxy})]
    opener=build_opener(*handlers)
    req=Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"})
    with opener.open(req,timeout=min(timeout,60)) as r:
        return r.read(4_000_001),r.status,r.headers.get("content-type","")

def videos(payload):
    media=payload.get("tweet",{}).get("media") or {}
    rows=[]
    for v in (media.get("videos") or [])+(media.get("all") or []):
        if not isinstance(v,dict) or v.get("type") not in (None,"video","gif"):
            continue
        for src in (v.get("variants") or [])+(v.get("formats") or []):
            if not isinstance(src,dict): continue
            url=src.get("url")
            ct=(src.get("content_type") or src.get("container") or "").lower()
            if not isinstance(url,str) or not url.startswith("http"): continue
            if "mp4" not in ct and not url.split("?")[0].lower().endswith(".mp4"): continue
            w=v.get("width") or 0; h=v.get("height") or 0
            m=re.search(r"/(\d+)x(\d+)/",url)
            if m: w,h=int(m.group(1)),int(m.group(2))
            rows.append({"url":url,"width":w,"height":h,"bitrate":src.get("bitrate"),
                         "duration":v.get("duration"),"format":ct,
                         "thumbnail_url":v.get("thumbnail_url")})
    seen=set(); out=[]
    for r in rows:
        k=(r["width"],r["height"],r["bitrate"],r["url"].split("?")[0])
        if k in seen: continue
        seen.add(k); out.append(r)
    return out

def choose(candidates,max_width):
    mp4=[x for x in candidates if (x["width"] or 0)<=max_width]
    pool=mp4 or candidates
    return max(pool,key=lambda x:(x["width"] or 0,x["height"] or 0,x["bitrate"] or 0)) if pool else None

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url",required=True)
    ap.add_argument("--output-dir",required=True)
    ap.add_argument("--proxy",default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout",type=int,default=120)
    ap.add_argument("--max-width",type=int,default=1280)
    ap.add_argument("--frame-count",type=int,default=6)
    ap.add_argument("--asr-seconds",type=int,default=45)
    a=ap.parse_args(argv)
    sid=status_id(a.url)
    out=Path(a.output_dir).resolve(); marker=out/"x-video-media-result.json"
    if marker.exists():
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"output_directory_already_consumed"})); return 2
    out.mkdir(parents=True,exist_ok=True)
    raw,status,ct=fetch_json(API+sid,a.proxy,a.timeout)
    (out/"fxtwitter-status.json").write_bytes(raw)
    payload=json.loads(raw.decode("utf-8"))
    if payload.get("code")!=200 or not payload.get("tweet"):
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"public_status_unavailable","code":payload.get("code")})); return 2
    candidates=videos(payload)
    if not candidates:
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"no_public_video","status_id":sid})); return 2
    selected=choose(candidates,a.max_width)
    cmd=[sys.executable,str(READER),"--url",selected["url"],"--output-dir",str(out/"video-read"),
         "--proxy",a.proxy,"--timeout",str(a.timeout),"--frame-count",str(a.frame_count),
         "--asr-seconds",str(a.asr_seconds)]
    proc=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=a.timeout+300)
    rpath=out/"video-read/media-full-read-result.json"
    if not rpath.is_file():
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"media_read_failed","stderr":proc.stderr[-300:]})); return 2
    rd=json.loads(rpath.read_text(encoding="utf-8"))
    tweet=payload["tweet"]
    author=tweet.get("author") or {}
    result={"schema":SCHEMA,"retrieved_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "status_id":sid,"source_url_sha256":hashlib.sha256(a.url.encode()).hexdigest(),
            "api_receipt":"fxtwitter-status.json","api_sha256":sha(out/"fxtwitter-status.json"),
            "tweet":{"text":tweet.get("text"),"created_at":tweet.get("created_at"),
                     "author_name":author.get("name"),"author_screen_name":author.get("screen_name"),
                     "likes":tweet.get("likes"),"retweets":tweet.get("retweets"),"replies":tweet.get("replies")},
            "selected_media":{"host":urlsplit(selected["url"]).netloc,
                              "url_sha256":hashlib.sha256(selected["url"].encode()).hexdigest(),
                              "width":selected["width"],"height":selected["height"],
                              "bitrate":selected["bitrate"],"duration":selected["duration"],
                              "candidates":len(candidates)},
            "media_read":{"receipt":"video-read/media-full-read-result.json","receipt_sha256":sha(rpath),
                          "frames":len(rd.get("frames") or []),
                          "visual_review_paths":[x.get("absolute_path") for x in (rd.get("visual_review") or {}).get("images",[])],
                          "audio_sha256":(rd.get("audio") or {}).get("sha256"),
                          "transcript_sha256":(rd.get("audio") or {}).get("transcript_sha256"),
                          "media_files":rd.get("media_files")},
            "complete":False,"authentication":"none","cookies_read":False,"tokens_read":False,
            "browser_profile_read":False,"challenge_solved":False,"identity_rotated":False,
            "automatic_retries":0,
            "limitations":["FxTwitter is a public metadata mirror, not the private X API.",
                           "The downloaded mp4 is one public variant; original upload and hidden replies are not inferred.",
                           "The model must call view_image on every visual_review path before drawing conclusions."]}
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"schema":SCHEMA,"status":"ok","status_id":sid,"selected":selected["width"],
                      "frames":len(rd.get("frames") or []),"visual_review_paths":len(result["media_read"]["visual_review_paths"]),
                      "complete":False},ensure_ascii=False))
    return 0

if __name__=="__main__": raise SystemExit(main())
