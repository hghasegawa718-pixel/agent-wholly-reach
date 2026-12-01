from pathlib import Path
import hashlib,json
base=(Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.363/wechat-comment-token-boundary-1795')
def load():
    m=json.loads((base/'manifest.json').read_text(encoding='utf-8'))
    assert m['version']=='1.6.363' and m['file_count']==len(m['files'])
    for row in m['files']:
        raw=(base/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
        assert b'127.0.0.1' not in raw,row['path']
    c=json.loads((base/'conclusion.json').read_text(encoding='utf-8'))
    assert c['scrapling_gate']['passed'] and c['scrapling_gate']['methods']==26
    assert all(v['ret']==-3 and v['comments_read']==0 for v in c['variants'])
    assert c['token_slots']['pass_ticket_value_persisted'] is False
    assert c['boundary']['boundary_confirmed'] and not c['boundary']['complete']
    assert c['constraints']['no_login'] and c['constraints']['no_user_cookie']
    assert c['constraints']['no_token_value_persisted'] and c['constraints']['no_browser_profile']
    assert not c['constraints']['captcha_bypass'] and not c['constraints']['identity_rotation']
    return {'files':len(m['files']),'variants':len(c['variants']),'boundary_confirmed':True}
if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
