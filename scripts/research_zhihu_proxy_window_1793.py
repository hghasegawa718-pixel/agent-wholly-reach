from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.361/zhihu-proxy-window-1793')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='1.6.361' and m['file_count']==len(m['files'])
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['scrapling_gate']['passed'] and c['scrapling_gate']['methods']==26
    u=c['unpaced_run']
    assert u['roots']==420 and u['children']==422 and u['unique_comments']==842
    assert u['child_403_requests']>0 and not c['boundary']['complete']
    assert c['paced_run']['http_403']==4
    assert all(c['constraints'].values())
    return {'files':len(m['files']),'unique_comments':u['unique_comments'],'boundary_confirmed':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
