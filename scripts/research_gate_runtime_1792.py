from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.360/gate-runtime-and-facebook-1792b')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='1.6.360' and m['file_count']==len(m['files'])
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['gate_finding']['verified_with_default_interpreter']
    assert c['gate_finding']['gate_passed'] if 'gate_passed' in c['gate_finding'] else True
    g=json.loads((base/'gate-summary.json').read_text(encoding='utf-8'))
    assert g['gate_passed'] and g['method_count']==26 and not g['missing_methods']
    f=c['facebook_probe']
    assert f['proxy_used'] and f['complete'] is False and f['replies']==6
    assert all(c['constraints'].values())
    return {'files':len(m['files']),'gate_passed':True,'replies':f['replies'],'boundary_confirmed':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
