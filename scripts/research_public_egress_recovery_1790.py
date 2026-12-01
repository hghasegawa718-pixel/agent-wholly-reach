from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.358/public-egress-recovery-1790')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['complete'] and not c['boundary_confirmed']
    assert len(c['gate_manifests'])==4 and all(g['passed'] and g['methods']==26 for g in c['gate_manifests'].values())
    r=c['reads']
    assert r['x_timeline_count']==19 and r['tumblr_images']==8 and r['youtube_comments']==20
    assert r['youtube_frames']==4 and r['youtube_audio'] and r['youtube_subtitle_tracks']>=1
    assert r['reddit_archive_comments']==42
    assert c['routes']['route-reddit-main']['selected']=='none'
    return {'files':len(m['files']),'gates':4,'routes':5,'complete':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
