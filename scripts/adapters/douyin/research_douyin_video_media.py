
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

from pathlib import Path
import argparse, datetime, hashlib, json, subprocess, sys
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path: sys.path.insert(0,str(HERE))
SCHEMA='research-douyin-video-media-v1'
VIDEO=HERE/'research_douyin_video.py'
READER=_ROOT / "runtime" / "research_media_full_read.py"

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url',required=True)
    p.add_argument('--output-dir',required=True)
    p.add_argument('--proxy')
    p.add_argument('--max-bytes',type=int,default=80000000)
    p.add_argument('--wait-ms',type=int,default=12000)
    p.add_argument('--timeout',type=int,default=120)
    p.add_argument('--frame-count',type=int,default=6)
    p.add_argument('--asr-seconds',type=int,default=30)
    a=p.parse_args(argv)
    out=Path(a.output_dir).resolve(); marker=out/'douyin-video-media-result.json'
    if marker.exists():
        print(json.dumps({'schema':SCHEMA,'status':'failed','error':'output_directory_already_consumed'},ensure_ascii=True)); return 2
    out.mkdir(parents=True,exist_ok=True)
    vdir=out/'video'; vdir.mkdir(exist_ok=True)
    cmd=[sys.executable,str(VIDEO),'--url',a.url,'--output-dir',str(vdir),'--max-bytes',str(a.max_bytes),'--wait-ms',str(a.wait_ms),'--timeout',str(a.timeout)]
    if a.proxy: cmd += ['--proxy',a.proxy]
    proc=subprocess.run(cmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=a.timeout+120)
    if proc.returncode!=0: raise SystemExit('video_download_failed:'+proc.stderr[-300:])
    vres=vdir/'douyin-video-result.json'; v=json.loads(vres.read_text(encoding='utf-8'))
    if v.get('status')!='ok' or not (v.get('media') or {}).get('file'):
        raise SystemExit('no_public_media_file')
    media_path=vdir/v['media']['file']
    rdir=out/'media'
    rcmd=[sys.executable,str(READER),'--url','https://local.invalid/video.mp4','--local-file',str(media_path),
          '--output-dir',str(rdir),'--frame-count',str(a.frame_count),'--asr-seconds',str(a.asr_seconds),'--timeout',str(a.timeout)]
    rproc=subprocess.run(rcmd,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=a.timeout+120)
    if rproc.returncode!=0: raise SystemExit('media_read_failed:'+rproc.stderr[-300:])
    rpath=rdir/'media-full-read-result.json'; r=json.loads(rpath.read_text(encoding='utf-8'))
    audio=r.get('audio') or {}
    result={'schema':SCHEMA,'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'platform':'Douyin','url_sha256':hashlib.sha256(a.url.encode('utf-8')).hexdigest(),
      'title':v.get('title'),'description':v.get('description'),
      'source_receipts':[{'kind':'douyin_video','file':str(vres.relative_to(out)),'sha256':sha(vres)},
                         {'kind':'media_full_read','file':str(rpath.relative_to(out)),'sha256':sha(rpath)}],
      'selected_media':{'host':v.get('selected_source_host'),'bytes':v['media']['bytes'],'sha256':v['media']['sha256'],
                        'http_status':v['media'].get('http_status')},
      'frames':len(r.get('frames',[])),'frame_ocr_ok':sum(1 for x in r.get('frame_ocr',[]) if x.get('status')=='ok'),
      'visual_review_images':len((r.get('visual_review') or {}).get('images',[])),
      'audio':{'file':audio.get('file'),'bytes':audio.get('bytes'),'sha256':audio.get('sha256'),
               'asr_model':audio.get('asr_model'),'asr_seconds':audio.get('asr_seconds'),
               'transcript_sha256':audio.get('transcript_sha256')},
      'subtitles':len(r.get('subtitles',[])),
      'comments':{'login_required':(v.get('comments') or {}).get('login_required'),'items':len((v.get('comments') or {}).get('items',[]))},
      'complete':False,'authentication':'none','cookies_read':False,'profile_reused':False,
      'captcha_bypass':False,'identity_rotated':False,'automatic_retries':0,
      'limitations':['Signed media URL can expire; only host and SHA-256 are retained.','Frames and ASR are bounded samples; the model must inspect visual_review paths directly.','Comment bodies are login-gated in this anonymous browser window.']}
    marker.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'schema':SCHEMA,'status':'ok','bytes':result['selected_media']['bytes'],
                      'frames':result['frames'],'visual_review_images':result['visual_review_images'],'complete':False},ensure_ascii=True))
    return 0

if __name__=='__main__': raise SystemExit(main())
