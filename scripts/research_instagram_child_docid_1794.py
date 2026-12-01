from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.362/instagram-child-docid-1794')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='1.6.362' and m['file_count']==len(m['files'])
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
        assert '127.0.0.1' not in raw.decode('utf-8','ignore'),row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['scrapling_gate']['passed'] and c['scrapling_gate']['methods']==26
    assert c['bundle_discovery']['new_doc_id']=='39109337345379630'
    assert c['direct_execution']['error_code']==1675002
    assert c['page_session_execution']['error_code']==1675002
    assert c['boundary']['boundary_confirmed'] and not c['boundary']['complete']
    assert all(c['constraints'].values())
    return {'files':len(m['files']),'doc_id':c['bundle_discovery']['new_doc_id'],'boundary_confirmed':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
