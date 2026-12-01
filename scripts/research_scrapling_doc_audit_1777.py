"""Read the Scrapling full-documentation audit receipt without executing network calls."""
from pathlib import Path
import hashlib,json

def load(root=None):
    base=Path(root) if root else Path(__file__).resolve().parents[1]
    d=base/'assets/live-receipts-1.6.345/scrapling-doc-full-audit-1777'
    m=json.loads((d/'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        p=d/row['path']; raw=p.read_bytes()
        assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
    cov=json.loads((d/'method-coverage-1777.json').read_text(encoding='utf-8'))
    assert cov['mcp_server']['tool_count']==17
    assert cov['live_results']['wechat_comment_json']=='ret=-3 no session cookie_count=0'
    assert cov['live_results']['complete'] is False and cov['live_results']['boundary_confirmed'] is True
    return {'directory':str(d),'files':len(m['files']),'tool_count':17,'complete':False,'boundary_confirmed':True}

if __name__=='__main__': print(json.dumps(load(),ensure_ascii=False,indent=2))
