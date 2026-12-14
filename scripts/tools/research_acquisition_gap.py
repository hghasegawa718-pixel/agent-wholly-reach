"""Targeted acquisition-gap adapters for info the ten-question audit could not fetch.

Commands: amap-rank, link-entity, wayback-cdx, oa-pdf.
Stdlib only. No cookies, tokens, login state or browser profile.
"""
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


import argparse, datetime, hashlib, json, re, urllib.error, urllib.parse as up, urllib.request as ur
from html.parser import HTMLParser
from pathlib import Path

class Extract(HTMLParser):
    SKIP={"script","style","noscript","svg"}
    def __init__(self): super().__init__(convert_charrefs=True); self.d=0; self.p=[]
    def handle_starttag(self,t,a):
        if t in self.SKIP: self.d+=1
    def handle_endtag(self,t):
        if t in self.SKIP and self.d: self.d-=1
    def handle_data(self,s):
        if not self.d: self.p.append(s)
    def text(self): return "\n".join(x.strip() for x in "\n".join(self.p).splitlines() if x.strip())

def get(url, proxy="", timeout=25, headers=None, extra=None):
    h={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0 Safari/537.36",
       "Accept-Language":"zh-CN,zh;q=0.9,en;q=0.8"}
    if headers: h.update(headers)
    if extra: h.update(extra)
    req=ur.Request(url, headers=h)
    op=ur.build_opener(ur.ProxyHandler({"http":proxy,"https":proxy})) if proxy else ur.build_opener()
    with op.open(req, timeout=timeout) as r:
        return r.read(), dict(status=r.status, final_url=r.geturl(),
                              content_type=r.headers.get("Content-Type",""),
                              content_length=r.headers.get("Content-Length"))

def save(out, name, raw, meta):
    out.mkdir(parents=True, exist_ok=True)
    (out/(name+".bin")).write_bytes(raw)
    meta.update({"file":name+".bin","bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                 "retrieved_at":datetime.datetime.now(datetime.timezone.utc).isoformat()})
    return meta

def amap_rank(a):
    a.output_dir.mkdir(parents=True, exist_ok=True)
    url="https://ranks.amap.com/ranking/"+"/".join(up.quote(x,safe="") for x in [a.category,a.city,a.kind])
    try:
        raw,meta=get(url,a.proxy,a.timeout)
        p=Extract(); p.feed(raw.decode("utf-8",errors="replace")); text=p.text()
        (a.output_dir/"rank.txt").write_text(text,encoding="utf-8")
        rec=save(a.output_dir,"rank",raw,meta); rec.update(url=url,text_chars=len(text),status="ok")
    except Exception as e:
        rec={"url":url,"status":"error","error":type(e).__name__,"detail":str(e)[:300]}
    (a.output_dir/"result.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(rec,ensure_ascii=False))

def entity_kind(head):
    if head.startswith(b"PK\x03\x04"): return "zip_file"
    if head.startswith(b"Rar!"): return "rar_file"
    if head.startswith(b"7z\xbc\xaf\x27\x1c"): return "sevenzip_file"
    if head[:4] in (b"\x1f\x8b\x08\x00",): return "gzip_file"
    if head.lstrip()[:5].lower().startswith(b"<!doc") or head.lstrip()[:5].lower().startswith(b"<html"): return "html_landing"
    return "binary_or_unknown"

def link_entity(a):
    urls=json.loads(Path(a.input).read_text(encoding="utf-8"))
    if isinstance(urls,dict): urls=urls.get("urls",[])
    rows=[]
    for raw_url in urls:
        url=raw_url
        q=up.urlparse(url)
        if q.netloc.endswith("tieba.baidu.com") and q.path=="/mo/q/checkurl":
            inner=up.parse_qs(q.query).get("url",[])
            if inner: url=inner[0]
        rec={"input_url":raw_url,"probed_url":url}
        try:
            raw,meta=get(url,a.proxy,a.timeout,extra={"Range":"bytes=0-2047"})
            rec.update(meta)
            rec["kind"]=entity_kind(raw[:256]); rec["first_bytes"]=raw[:32].hex()
            rec["sha256_first_chunk"]=hashlib.sha256(raw).hexdigest()
            rec["status"]="probed"
        except Exception as e:
            rec.update(status="error",error=type(e).__name__,detail=str(e)[:250])
        rows.append(rec)
    out=a.output_dir; out.mkdir(parents=True,exist_ok=True)
    (out/"link-entity.json").write_text(json.dumps({"schema":"link-entity-v1","rows":rows},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"count":len(rows),"kinds":{k:sum(1 for r in rows if r.get("kind")==k) for k in sorted({r.get("kind") for r in rows if r.get("kind")})}},ensure_ascii=False))

def wayback(a):
    params={"url":a.url,"output":"json","fl":"timestamp,original,statuscode,digest,mimetype",
            "filter":"statuscode:200","collapse":"digest","limit":str(a.limit)}
    if a.from_year: params["from"]=a.from_year
    if a.to_year: params["to"]=a.to_year
    if a.match_type!="exact": params["matchType"]=a.match_type
    api="https://web.archive.org/cdx/search/cdx?"+up.urlencode(params)
    out=a.output_dir; out.mkdir(parents=True,exist_ok=True)
    rec={"schema":"wayback-cdx-v1","api":api,"url":a.url,"match_type":a.match_type}
    try:
        raw,meta=get(api,a.proxy,a.timeout)
        data=json.loads(raw.decode("utf-8",errors="replace"))
        cols=data[0] if data else []
        rows=[dict(zip(cols,r)) for r in data[1:]]
        rec.update(status="ok",count=len(rows),rows=rows)
        (out/"cdx.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if a.fetch_snapshots:
            snaps=[]
            for r in rows[:a.fetch_snapshots]:
                snap=f"https://web.archive.org/web/{r['timestamp']}id_/{r['original']}"
                try:
                    body,sm=get(snap,a.proxy,a.timeout)
                    name="snapshot-"+r["timestamp"]+".html"
                    (out/name).write_bytes(body)
                    ex=Extract(); ex.feed(body.decode("utf-8",errors="replace"))
                    (out/(name+".txt")).write_text(ex.text(),encoding="utf-8")
                    snaps.append({"timestamp":r["timestamp"],"url":snap,"bytes":len(body),
                                  "sha256":hashlib.sha256(body).hexdigest(),"text_chars":len(ex.text())})
                except Exception as e:
                    snaps.append({"timestamp":r["timestamp"],"url":snap,"error":type(e).__name__})
            rec["snapshots"]=snaps
            (out/"snapshots.json").write_text(json.dumps(snaps,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    except Exception as e:
        rec.update(status="error",error=type(e).__name__,detail=str(e)[:300])
        (out/"cdx.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":rec.get("status"),"count":rec.get("count")},ensure_ascii=False))

def oa_pdf(a):
    out=a.output_dir; out.mkdir(parents=True,exist_ok=True)
    rec={"schema":"oa-pdf-v1","doi":a.doi,"title":a.title}
    try:
        if a.doi:
            url="https://api.openalex.org/works/doi:"+up.quote(a.doi,safe="")
        else:
            url="https://api.openalex.org/works?search="+up.quote(a.title or "")+"&per-page=3"
        raw,meta=get(url,a.proxy,a.timeout)
        data=json.loads(raw.decode("utf-8",errors="replace"))
        work=data["results"][0] if "results" in data else data
        rec.update(title=work.get("title"),year=work.get("publication_year"),
                   open_access=work.get("open_access"),license=work.get("license"))
        loc=work.get("best_oa_location") or {}
        pdf=loc.get("pdf_url") or next((l.get("pdf_url") for l in (work.get("locations") or []) if l.get("pdf_url")), None)
        rec["pdf_url"]=pdf
        if not pdf and a.doi:
            try:
                un,_=get("https://api.unpaywall.org/v2/"+up.quote(a.doi,safe="")+"?email=research@example.com",a.proxy,a.timeout)
                ud=json.loads(un.decode("utf-8",errors="replace"))
                pdf=ud.get("best_oa_location",{}).get("url_for_pdf") or pdf
                rec["unpaywall_is_oa"]=ud.get("is_oa")
            except Exception: pass
        if not pdf and a.doi:
            cr,_=get("https://api.crossref.org/works/"+up.quote(a.doi,safe=""),a.proxy,a.timeout)
            links=json.loads(cr.decode("utf-8",errors="replace"))["message"].get("link",[])
            pdf=next((l.get("URL") for l in links if l.get("content-type","").endswith("pdf")),None)
            rec["pdf_url"]=pdf
        if pdf and a.download:
            body,pm=get(pdf,a.proxy,a.timeout)
            if body[:4]==b"%PDF":
                f=save(out,"paper",body,pm); rec.update(pdf_saved=f,pages_hint=body.count(b"/Type /Page"))
            else: rec.update(pdf_status="not_pdf",first_bytes=body[:24].hex())
        rec["status"]="ok"
    except Exception as e:
        rec.update(status="error",error=type(e).__name__,detail=str(e)[:300])
    (out/"oa-pdf.json").write_text(json.dumps(rec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:rec.get(k) for k in ("status","title","pdf_url","pdf_saved")},ensure_ascii=False))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("amap-rank"); p.add_argument("--category",required=True); p.add_argument("--city",required=True)
    p.add_argument("--kind",default="游客"); p.add_argument("--output-dir",required=True); p.add_argument("--proxy",default="")
    p.add_argument("--timeout",type=float,default=25); p.set_defaults(fn=amap_rank)
    p=sub.add_parser("link-entity"); p.add_argument("--input",required=True); p.add_argument("--output-dir",required=True)
    p.add_argument("--proxy",default=""); p.add_argument("--timeout",type=float,default=20); p.set_defaults(fn=link_entity)
    p=sub.add_parser("wayback-cdx"); p.add_argument("--url",required=True); p.add_argument("--match-type",default="exact")
    p.add_argument("--from-year",default=""); p.add_argument("--to-year",default=""); p.add_argument("--limit",type=int,default=50)
    p.add_argument("--fetch-snapshots",type=int,default=0); p.add_argument("--output-dir",required=True)
    p.add_argument("--proxy",default=""); p.add_argument("--timeout",type=float,default=30); p.set_defaults(fn=wayback)
    p=sub.add_parser("oa-pdf"); p.add_argument("--doi",default=""); p.add_argument("--title",default="")
    p.add_argument("--download",action="store_true"); p.add_argument("--output-dir",required=True)
    p.add_argument("--proxy",default=""); p.add_argument("--timeout",type=float,default=30); p.set_defaults(fn=oa_pdf)
    args=ap.parse_args(); args.output_dir=Path(args.output_dir); args.fn(args)
if __name__=="__main__": main()
