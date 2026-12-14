"""Read public B站 danmaku through the anonymous segmented protobuf endpoint.

The legacy XML endpoint exposes only a bounded window. This adapter opens a
fresh non-persistent public video page and asks the page's own fetch client for
dm/web/seg.so segments, stopping after two empty responses. Each raw segment
is hashed in the browser and only its digest, size and decoded text rows are
kept. No login, cookie value, token or browser profile is read or persisted.
All results are complete=false: hidden and deleted danmaku are not proven.
Basis: https://github.com/Jk969/bilibili-API-collect/blob/HEAD/docs/danmaku/danmaku_proto.md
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
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_tumblr_notes import bridge_path, node_executable, playwright_modules  # noqa: E402

SCHEMA = "research-bilibili-danmaku-segments-v1"
BV_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
EVALUATE_JS = r'''
(async () => {
  function varint(b, i) { let v=0,s=0; while(i<b.length){const x=b[i++];v+=(x&127)*Math.pow(2,s);if(!(x&128))return [v,i];s+=7;} throw new Error('varint'); }
  function fields(b) { let i=0,out=[]; try { while(i<b.length){ const [k,j]=varint(b,i); i=j; const n=k>>>3,w=k&7; let v; if(w===0){const [val,jj]=varint(b,i);i=jj;v=val;} else if(w===2){const [len,jj]=varint(b,i);i=jj;v=b.slice(i,i+len);i+=len;} else if(w===5){v=b.slice(i,i+4);i+=4;} else if(w===1){v=b.slice(i,i+8);i+=8;} else throw new Error('wire'); out.push([n,v]); } } catch(e){} return out; }
  function utf8(v) { try { return new TextDecoder('utf-8').decode(v); } catch(e) { return ''; } }
  const segs=[], all=[], samples=[]; let empty=0, stop=0;
  for (let i=1;i<=120;i++) {
    let r,a;
    try { r=await fetch('https://api.bilibili.com/x/v2/dm/web/seg.so?type=1&oid=__OID__&segment_index='+i,{credentials:'include'}); a=new Uint8Array(await r.arrayBuffer()); }
    catch(e) { segs.push({index:i,error:String(e).slice(0,120)}); break; }
    let digest=''; try { digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a))).map(x=>x.toString(16).padStart(2,'0')).join(''); } catch(e){}
    const msgs=fields(a).filter(f=>f[0]===1 && f[1] instanceof Uint8Array).map(f=>f[1]);
    const texts=[];
    for(const m of msgs){ for(const f of fields(m)){ if((f[0]===3||f[0]===7) && f[1] instanceof Uint8Array){ const t=utf8(f[1]); if(t) texts.push(t); } } }
    segs.push({index:i,status:r.status,bytes:a.byteLength,sha256:digest,messages:msgs.length,texts:texts.length});
    for(const t of texts){ all.push(t); if(samples.length<20 && !samples.includes(t)) samples.push(t); }
    if(texts.length===0){ empty++; if(empty>=2){stop=i;break;} } else empty=0;
    await new Promise(res=>setTimeout(res,250));
  }
  return {texts:all,segments:segs,total_messages:segs.reduce((s,x)=>s+(x.messages||0),0),unique_texts:new Set(all).size,text_count:all.length,samples,stop,complete:false};
})()
'''

def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalize_text(value: str) -> str:
    """B站 field 7 may carry a JSON attribute array whose slot 4 is the text."""
    if value.startswith("["):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list) and len(parsed) > 4 and isinstance(parsed[4], str):
                return parsed[4]
        except (ValueError, TypeError):
            pass
    return value


def run_browser(bvid: str, oid: str, timeout: int, proxy: str | None = None) -> dict[str, Any]:
    script = EVALUATE_JS.replace("__BVID__", bvid).replace("__OID__", oid)
    task = {
        **({"proxy": proxy} if proxy else {}),
        "url": f"https://www.bilibili.com/video/{bvid}/",
        "persist": False,
        "headless": True,
        "waitUntil": "domcontentloaded",
        "timeout": timeout * 1000,
        "actions": [
            {"type": "wait", "ms": 4000},
            {"type": "evaluate", "label": "segments", "js": script},
        ],
        "extract": {"text": False, "html": False, "title": True, "url": True},
    }
    env = os.environ.copy()
    env["PLAYWRIGHT_NODE_MODULES"] = str(playwright_modules())
    process = subprocess.run(
        [node_executable(), str(bridge_path())],
        input=json.dumps(task, ensure_ascii=False),
        text=True, encoding="utf-8", errors="replace",
        capture_output=True, timeout=timeout + 30, check=False, env=env,
    )
    lines = [line for line in process.stdout.splitlines() if line.strip().startswith("{")]
    for line in reversed(lines):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if not value.get("results"):
            continue
        for item in value["results"]:
            if item.get("label") == "segments" and isinstance(item.get("value"), dict):
                return item["value"]
        return {"error": "segments_action_missing", "bridge": value}
    return {"error": "bridge_unparseable", "returncode": process.returncode,
            "stderr": process.stderr[-1000:]}


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "danmaku-segments-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}))
        return 2
    oid = str(args.oid or "")
    bvid = args.bvid
    if not oid:
        out.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps({"schema": SCHEMA, "status": "failed",
            "error": "oid_unavailable", "browser": {"error": "oid_unavailable"}},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"schema": SCHEMA, "status": "failed", "error": "oid_unavailable"}))
        return 2
    raw = run_browser(bvid, oid, args.timeout)
    out.mkdir(parents=True, exist_ok=True)
    receipt = out / "danmaku-segments-raw.json"
    receipt.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if raw.get("error"):
        result = {"schema": SCHEMA, "status": "failed", "error": raw["error"],
                  "complete": False, "cookies_read": False,
                  "cookie_values_persisted": False, "automatic_retries": 0}
    else:
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        for value in raw.get("texts") or []:
            text = normalize_text(str(value))
            if not text or text in seen:
                continue
            seen.add(text)
            rows.append({"text": text})
            if len(rows) >= args.max_nodes:
                break
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "ok" if rows else "failed",
            "bvid": bvid,
            "oid": oid,
            "page_url": f"https://www.bilibili.com/video/{bvid}/",
            "endpoint": "https://api.bilibili.com/x/v2/dm/web/seg.so",
            "segments": raw.get("segments") or [],
            "segments_read": len(raw.get("segments") or []),
            "messages_returned": raw.get("total_messages", 0),
            "texts_returned": raw.get("text_count", 0),
            "unique_texts_reported": raw.get("unique_texts", 0),
            "danmaku_returned": len(rows),
            "danmaku": rows,
            "complete": False,
            "cookies_read": False,
            "cookie_values_persisted": False,
            "automatic_retries": 0,
            "tool": {"name": "bili-anonymous-danmaku-segments", "read_only": True},
            "files": [{"relative_path": receipt.name, "bytes": receipt.stat().st_size,
                       "sha256": sha256_bytes(receipt.read_bytes())}],
            "limitations": [
                "The segmented protobuf endpoint exposes a bounded anonymous window; hidden or deleted danmaku are not proven.",
                "Each segment digest is computed in the browser over response bytes; binary bodies are not persisted.",
                "The in-page client uses site-issued anonymous state; no user cookie, login, token or browser profile is read.",
            ],
        }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result.get(k) for k in
                      ("schema", "status", "segments_read", "messages_returned",
                       "danmaku_returned", "error")}, ensure_ascii=False))
    return 0 if result.get("status") == "ok" else 2


def _bv_to_oid(bvid: str, timeout: float = 20.0) -> str:
    """Resolve a BV id to its numeric aid via Bilibili's public view endpoint."""
    import json as _json
    import ssl as _ssl
    import urllib.parse as _parse
    import urllib.request as _req

    url = ("https://api.bilibili.com/x/web-interface/view?"
           + _parse.urlencode({"bvid": bvid}))
    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
        "Referer": "https://www.bilibili.com/",
        "Accept": "application/json",
    }
    opener = _req.build_opener(_req.HTTPSHandler(context=_ssl.create_default_context()))
    try:
        with opener.open(_req.Request(url, headers=headers), timeout=timeout) as resp:
            data = _json.loads(resp.read(1_000_000).decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return ""
    body = data.get("data") if isinstance(data, dict) else None
    if isinstance(body, dict):
        aid = body.get("aid")
        return str(aid) if aid else ""
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bvid", required=True)
    parser.add_argument("--oid", default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--max-nodes", type=int, default=20000)
    args = parser.parse_args(argv)
    # --bvid alone is not enough: the danmaku endpoints key on the numeric oid, and a user
    # pasting a bilibili link only has the BV form. Resolve it here.
    if getattr(args, "bvid", "") and not getattr(args, "oid", ""):
        resolved = _bv_to_oid(args.bvid, getattr(args, "timeout", 20))
        if resolved:
            args.oid = resolved
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
