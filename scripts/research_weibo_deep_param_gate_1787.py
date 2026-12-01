from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.355/weibo-deep-param-gate-1787')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['gate_passed'] and c['gate_methods']==26 and c['boundary_confirmed'] and not c['complete']
    assert c['probe_count']==15 and c['max_rows']==20 and c['max_unique_ids']==20
    assert c['public_mirror_status']==401 and c['paid_actor_token_required'] and not c['cookie_values_persisted']
    assert c['continuation_codes']==[-100] and c['pc_codes']==[0]
    return {'files':len(m['files']),'gate_passed':True,'probe_count':15,'boundary_confirmed':True,'complete':False}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
