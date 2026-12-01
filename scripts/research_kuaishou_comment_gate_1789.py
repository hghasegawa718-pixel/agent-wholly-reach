from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.357/kuaishou-comment-gate-1789')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['gate_passed'] and c['gate_methods']==26 and c['complete']
    assert c['service_hint']==52 and c['root_rows']+c['child_rows']==52 and c['unique_total']==50
    assert c['amagi_cursor']=='no_more' and c['tesla_exhausted'] and c['media_downloaded_and_read']
    return {'files':len(m['files']),'gate_passed':True,'hint':52,'complete':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
