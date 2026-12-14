"""Record WeChat comment endpoint boundary with empty site-issued token variants.

The public article HTML contains pass_ticket/appmsg_token slots, but on an
anonymous /s/<id> URL both are empty. This adapter extracts the public article
identifiers, sends two ordinary getcomment query shapes that explicitly carry
the empty token slots, and records only response metadata and hashes.
No login, cookie, token value, browser profile, captcha bypass or rotation.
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

import argparse,datetime,hashlib,json,re,urllib.parse,urllib.request
from pathlib import Path

SCHEMA="research-wechat-comment-token-variants-v1"
UA=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1")

def sha(raw: bytes)->str: return hashlib.sha256(raw).hexdigest()
def now()->str: return datetime.datetime.now(datetime.timezone.utc).isoformat()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url",required=True)
    ap.add_argument("--output-dir",required=True)
    ap.add_argument("--proxy")
    ap.add_argument("--timeout",type=int,default=30)
    a=ap.parse_args()
    out=Path(a.output_dir).resolve()
    assert not out.exists(),"output_directory_already_consumed"
    out.mkdir(parents=True)
    handlers=[]
    if a.proxy:
        handlers.append(urllib.request.ProxyHandler({"http":a.proxy,"https":a.proxy}))
    op=urllib.request.build_opener(*handlers)
    headers={"User-Agent":UA,"Referer":a.url,"x-requested-with":"XMLHttpRequest"}
    raw=op.open(urllib.request.Request(a.url,headers=headers),timeout=a.timeout).read()
    text=raw.decode("utf-8","replace")
    def var(name,default=""):
        m=re.search(r"var\s+"+name+r"\s*=\s*[\"']([^\"']*)[\"']",text)
        return m.group(1) if m else default
    cm=re.search(r"comment_id:\s*[\"'](\d+)[\"']",text)
    ids={"biz":var("biz"),"appmsgid":var("appmsgid"),"idx":var("idx","1"),"comment_id":cm.group(1) if cm else ""}
    slots={"pass_ticket_slot_present":"pass_ticket" in text,
           "appmsg_token_slot_present":"appmsg_token" in text,
           "pass_ticket_value_persisted":False,"appmsg_token_value_persisted":False}
    base="https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment"
    common={"__biz":ids["biz"],"appmsgid":ids["appmsgid"],"idx":ids["idx"],
            "comment_id":ids["comment_id"],"offset":0,"limit":30,"f":"json"}
    variants=[dict(common,pass_ticket="",appmsg_token="",scene=0),
              dict(common,pass_ticket="",appmsg_token="",sessionid="")]
    rows=[]
    for v in variants:
        u=base+"&"+urllib.parse.urlencode(v)
        got=op.open(urllib.request.Request(u,headers=headers),timeout=a.timeout).read()
        try:
            p=json.loads(got.decode("utf-8","replace"))
        except Exception:
            p={}
        br=p.get("base_resp") or {}
        rows.append({"query_keys":sorted(v),"http_status":200,"raw_bytes":len(got),
                     "raw_sha256":sha(got),"ret":p.get("ret"),"errmsg":p.get("errmsg"),
                     "cookie_count":br.get("cookie_count"),"comments_read":0})
    result={"schema":SCHEMA,"created_at":now(),"article_url":a.url,
            "article_bytes":len(raw),"article_sha256":sha(raw),
            "article_identifiers":ids,"token_slots":slots,"variants":rows,
            "proxy_endpoint_sha256":sha(a.proxy.encode("utf-8")) if a.proxy else None,
            "no_login":True,"no_user_cookie":True,"no_token_value_persisted":True,
            "no_browser_profile":True,"captcha_bypass":False,"identity_rotation":False,
            "automatic_retries":0,"complete":False}
    (out/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":"ok","variants":len(rows),"rets":[r["ret"] for r in rows],"complete":False},ensure_ascii=False))

if __name__=="__main__": main()
