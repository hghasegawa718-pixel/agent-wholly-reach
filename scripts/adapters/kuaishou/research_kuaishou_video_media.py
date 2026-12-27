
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
from pathlib import Path
import argparse, datetime, hashlib, json, subprocess, sys
from urllib.parse import urlsplit
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
import research_kuaishou_h5_photo as h5  # noqa: E402
SCHEMA='research-kuaishou-video-media-v1'
READER=_ROOT / "runtime" / "research_media_full_read.py"

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def find_key(obj,key):
    if isinstance(obj,dict):
        if key in obj: return obj[key]
        for v in obj.values():
            r=find_key(v,key)
            if r is not None: return r
    elif isinstance(obj,list):
        for v in obj:
            r=find_key(v,key)
            if r is not None: return r
    return None

def collect_urls(obj):
    out=[]
    def walk(x):
        if isinstance(x,dict):
            if isinstance(x.get('url'),str) and x['url'].startswith('http'): out.append(x['url'])
            if isinstance(x.get('mainMvUrls'),list):
                for item in x['mainMvUrls']:
                    if isinstance(item,str): out.append(item)
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj)
    return list(dict.fromkeys(out))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--photo-id')
    p.add_argument('--h5-result')
    p.add_argument('--output-dir',required=True)
    p.add_argument('--proxy',default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    p.add_argument('--timeout',type=int,default=60)
    p.add_argument('--max-filesize-mb',type=int,default=100)
    p.add_argument('--frame-count',type=int,default=6)
    p.add_argument('--asr-seconds',type=int,default=30)
    a=p.parse_args(argv)
    out=Path(a.output_dir).resolve()
    marker=out/'kuaishou-video-media-result.json'
    if marker.exists():
        print(json.dumps({'schema':SCHEMA,'status':'failed','error':'output_directory_already_consumed'},ensure_ascii=True)); return 2
    out.mkdir(parents=True,exist_ok=True)
    source_receipts=[]; raw=None; caption=None; photo_id=a.photo_id
    if a.h5_result:
        src=Path(a.h5_result).resolve(); d=json.loads(src.read_text(encoding='utf-8'))
        source_receipts.append({'kind':'h5_result','file':src.name,'sha256':sha(src)})
        photo_id=photo_id or d.get('photo_id') or d.get('photoId')
        caption=(d.get('photo') or {}).get('caption')
        raw_path=src.parent/'photo-info.json'
        if not raw_path.is_file(): raise SystemExit('h5_raw_photo_info_missing')
        raw=json.loads(raw_path.read_text(encoding='utf-8'))
        source_receipts.append({'kind':'h5_raw','file':raw_path.name,'sha256':sha(raw_path)})
    else:
        if not photo_id: raise SystemExit('photo_id_or_h5_result_required')
        info=h5.post(h5.INFO,{'photoId':photo_id},f'https://c.kuaishou.com/fw/photo/{photo_id}',a.proxy,a.timeout)
        raw_path=out/'photo-info.json'; raw_path.write_bytes(info['raw'])
        source_receipts.append({'kind':'h5_raw','file':raw_path.name,'sha256':sha(raw_path)})
        if info['error'] is not None or not info['raw']: raise SystemExit('h5_fetch_failed:'+str(info['error']))
        raw=json.loads(info['raw'].decode('utf-8'))
        caption=find_key(raw,'caption')
    urls=collect_urls(raw)
    if not urls: raise SystemExit('no_public_media_url')
    selected=urls[0]
    media_dir=out/'media'
    cmd=[sys.executable,str(READER),'--url',selected,'--output-dir',str(media_dir),'--proxy',a.proxy,
         '--max-filesize-mb',str(a.max_filesize_mb),'--frame-count',str(a.frame_count),
         '--asr-seconds',str(a.asr_seconds),'--timeout',str(max(120,a.timeout*4))]
    proc=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=max(300,a.timeout*10))
    if proc.returncode!=0:
        raise SystemExit('media_read_failed:'+proc.stderr[-300:])
    rpath=media_dir/'media-full-read-result.json'
    r=json.loads(rpath.read_text(encoding='utf-8'))
    source_receipts.append({'kind':'media_full_read','file':str(rpath.relative_to(out)),'sha256':sha(rpath)})
    audio=r.get('audio') or {}
    result={'schema':SCHEMA,'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'platform':'Kuaishou','photo_id':photo_id,'caption':caption,'source_receipts':source_receipts,
      'selected_media':{'host':urlsplit(selected).netloc,'url_sha256':hashlib.sha256(selected.encode('utf-8')).hexdigest(),
                        'bytes':r['media_files'][0]['bytes'],'sha256':r['media_files'][0]['sha256'],
                        'download_status':r.get('download_status')},
      'probe_streams':[(s.get('codec_type'),s.get('codec_name')) for s in r.get('probe',{}).get('streams',[])],
      'frames':len(r.get('frames',[])),'frame_ocr_ok':sum(1 for x in r.get('frame_ocr',[]) if x.get('status')=='ok'),
      'visual_review_images':len((r.get('visual_review') or {}).get('images',[])),
      'audio':{'file':audio.get('file'),'bytes':audio.get('bytes'),'sha256':audio.get('sha256'),
               'asr_model':audio.get('asr_model'),'asr_seconds':audio.get('asr_seconds'),
               'transcript_sha256':audio.get('transcript_sha256')},
      'subtitles':len(r.get('subtitles',[])),
      'complete':False,'cookies_read':False,'tokens_read':False,'browser_profile_read':False,
      'challenge_solved':False,'identity_rotated':False,'automatic_retries':0,
      'limitations':['Media URL can expire; only its host and SHA-256 are retained.','Frames and ASR are bounded samples; the model must inspect visual_review paths directly.','No user login, cookie, token, browser profile or CAPTCHA bypass is used.']}
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'schema':SCHEMA,'status':'ok','bytes':result['selected_media']['bytes'],'frames':result['frames'],
                      'visual_review_images':result['visual_review_images'],'complete':False},ensure_ascii=True))
    return 0

if __name__=='__main__': raise SystemExit(main())
