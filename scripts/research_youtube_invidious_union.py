"""Union saved anonymous YouTube comment receipts by comment id."""
from __future__ import annotations
import argparse,datetime,hashlib,json
from pathlib import Path

def sha(raw: bytes)->str:return hashlib.sha256(raw).hexdigest()
def nodes_of(payload):
 for key in ('nodes','comments','items'):
  v=payload.get(key)
  if isinstance(v,list):return v
 return []

def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--sources',nargs='+',required=True,help='receipt JSON files; the first is the baseline')
 ap.add_argument('--output-dir',required=True)
 args=ap.parse_args(argv)
 out=Path(args.output_dir).resolve()
 if out.exists() and any(out.iterdir()):ap.error('--output-dir must be empty')
 out.mkdir(parents=True,exist_ok=True)
 merged={};sources=[];baseline=None
 for path in args.sources:
  p=Path(path);raw=p.read_bytes();payload=json.loads(raw)
  rows=nodes_of(payload)
  ids=[str(x['id']) for x in rows if isinstance(x,dict) and x.get('id') is not None]
  if baseline is None:baseline=set(ids)
  new=[x for x in ids if x not in merged]
  for cid in new:
   row=next(r for r in rows if str(r.get('id'))==cid)
   merged[cid]={'id':cid,'text':row.get('text'),'author':row.get('author'),'source':payload.get('schema') or p.name}
  sources.append({'path':p.name,'sha256':sha(raw),'nodes':len(ids),'new_to_union':len(new),'hint':payload.get('comment_count_hint')})
 result={'schema':'research-youtube-invidious-union-v1','retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
  'status':'ok','baseline_nodes':len(baseline),'unique_nodes':len(merged),'added_nodes':len(merged)-len(baseline),
  'sources':sources,'comment_count_hint':max([s['hint'] or 0 for s in sources]),
  'new_ids':sorted(set(merged)-baseline)[:500],'complete':False,'no_login':True,
  'no_cookies_read':True,'no_captcha_bypass':True,'limitations':[
   'Sources are bounded anonymous windows; hints are not proof of coverage.',
   'Rate-limited runs stop before the public window is exhausted.']}
 p=out/'youtube-invidious-union-result.json'
 p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'result':str(p),'sha256':sha(p.read_bytes()),'baseline':result['baseline_nodes'],'union':result['unique_nodes'],'added':result['added_nodes'],'complete':False},ensure_ascii=False))
 return 0

if __name__=='__main__':raise SystemExit(main())