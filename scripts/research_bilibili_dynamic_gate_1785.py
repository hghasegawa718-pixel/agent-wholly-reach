from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.353/bilibili-dynamic-gate-1785')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['gate_passed'] and c['gate_methods']==26 and c['boundary_confirmed'] and not c['complete']
    assert c['probe_count']==20 and c['max_reply_count']==20 and c['support_mode']==[2,3]
    assert c['hinted_count']==2125 and c['prior_anonymous_unique_ids']==1783 and c['hint_minus_visible']==342
    assert c['media']['attempted'] and c['media']['bytes']>0
    return {'files':len(m['files']),'gate_passed':True,'probe_count':20,'boundary_confirmed':True,'complete':False}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
