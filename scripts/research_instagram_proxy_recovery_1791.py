from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.359/instagram-proxy-recovery-1791')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='1.6.359' and m['file_count']==len(m['files'])
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['scrapling_gate']['passed_all'] and c['scrapling_gate']['methods']==26
    assert c['anonymous_relay']['unique_comments']==2484
    assert c['anonymous_relay']['stop_reason']=='CURSOR_EXHAUSTED'
    assert c['igwatcher_public_widget']['replies']>=5
    assert c['union']['unique_nodes']>=2516
    assert c['media']['video_frames']>=4 and c['media']['audio_present']
    assert c['child_route']['result_sha256_external'] and c['egress_recheck']['direct_status_all_null']
    assert c['boundary']['anonymous_window_exhausted'] and not c['boundary']['complete']
    assert all(c['constraints'].values())
    return {'files':len(m['files']),'unique_nodes':c['union']['unique_nodes'],
            'replies':c['igwatcher_public_widget']['replies'],'boundary_confirmed':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
