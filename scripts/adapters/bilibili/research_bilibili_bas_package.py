"""Read B站 BAS/command danmaku from a public special-danmaku package.

The regular segmented danmaku endpoint does not contain BAS packages. The
public DmWebViewReply metadata exposes special_danmaku_urls. This adapter reads
one such published .bin per run, decodes its protobuf DmSegMobileReply entries
and extracts BAS script text without login, cookie, token or browser profile.
All results remain complete=false; hidden/deleted entries are not inferred.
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

import argparse, datetime, hashlib, json, re, urllib.parse, urllib.request
from pathlib import Path
from typing import Any
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from research_bilibili_danmaku_meta import fields, text, redact_url  # noqa: E402

SCHEMA="research-bilibili-bas-package-v1"
URL=re.compile(r"^https?://[^\s]+$")
CONTENT=re.compile(r'content\s*=\s*"((?:[^"\\]|\\.)*)"')

def utc_now()->str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def parse(raw:bytes)->dict[str,Any]:
    rows:list[dict[str,Any]]=[]
    errors:list[str]=[]
    for number,wire,value in fields(raw):
        if number!=1 or wire!=2:
            continue
        row:dict[str,Any]={}
        for n,w,v in fields(value):
            if w==0:
                row[f"field_{n}"]=v
            elif w==2:
                row[f"text_{n}"]=text(v)
        mode=row.get("field_3")
        script=row.get("text_7") or ""
        content_match=CONTENT.search(script)
        row["mode"]=mode
        row["is_command"]=mode==9
        row["bas_content"]=content_match.group(1)[:500] if content_match else None
        row["script_bytes"]=len(script.encode("utf-8"))
        rows.append(row)
    return {"entries":len(rows),"commands":[r for r in rows if r["is_command"]],
            "all_modes":sorted({r.get("mode") for r in rows if r.get("mode") is not None}),
            "parse_errors":errors}

def fetch(url:str,proxy:str|None,timeout:int)->bytes:
    handlers=[]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http":proxy,"https":proxy}))
    opener=urllib.request.build_opener(*handlers)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.bilibili.com/"})
    with opener.open(req,timeout=timeout) as response:
        return response.read(8_000_001)

def run(args:argparse.Namespace)->int:
    url=(args.url or "").strip()
    if not URL.fullmatch(url):
        raise ValueError("public_http_bas_url_required")
    out=Path(args.output_dir).resolve()
    marker=out/"bilibili-bas-package-result.json"
    if marker.exists():
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":"output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True,exist_ok=True)
    raw=fetch(url,args.proxy,args.timeout)
    (out/"bas.bin").write_bytes(raw)
    parsed=parse(raw)
    result={
        "schema":SCHEMA,"retrieved_at":utc_now(),"status":"ok" if parsed["entries"] else "failed",
        "url":redact_url(url),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
        "truncated":len(raw)>8_000_000,"parsed":parsed,"authentication":"none",
        "cookies_read":False,"automatic_retries":0,"complete":False,
        "limitations":[
            "One published special-danmaku package is a bounded anonymous window, not the complete video danmaku tree.",
            "BAS script text is preserved as published; no rendering or hidden-entry inference is performed.",
            "Signed URL query values are redacted; no login, cookie, token or profile is read.",
        ],
    }
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:result[key] for key in ("schema","status","bytes","complete")},ensure_ascii=True))
    print(json.dumps({key:parsed[key] for key in ("entries","all_modes")},ensure_ascii=True)+" command_count="+str(len(parsed["commands"])))
    return 0 if parsed["entries"] else 2

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",required=True)
    parser.add_argument("--output-dir",required=True)
    parser.add_argument("--proxy")
    parser.add_argument("--timeout",type=int,default=30)
    args=parser.parse_args()
    try:
        return run(args)
    except (ValueError,OSError,urllib.error.URLError) as exc:
        print(json.dumps({"schema":SCHEMA,"status":"failed","error":type(exc).__name__}))
        return 2

if __name__=="__main__":
    raise SystemExit(main())
