"""1.6.170 Piped anonymous YouTube comment window receipts."""
import hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/live-receipts-1.6.170/youtube-piped-1182'
EXP={'piped-instances-1180.json':'ebe1170b0101edfa5e11f2bc418cd0c3b11b0e349821c9a1df7a5ddb304cb4e3','piped-pagination-1180.json':'73ab157e5b90833eea6555da32e96b160b79b171fbbd021519422bcdf3b50055','piped-reply-probe-1181.json':'87e278514bdb31d1b4eb98c4d59e878b65dd8587ddb7e21bf94f33b801d0fcdd','shallow-tree-result.json':'4bcf26d1c7dffbefba3ee9cd9bc43abbf4fd2113c5093ef671e0230e3f1d76f4','deep-tree-result.json':'dd957cdff0cd9dd0fdc8b97c28b082ffbb39de644835ecf79556719dd2a92723','union-result.json':'f38d7999b74002a1f6be732503a60ec648b27bc365cf4b93dd45d24e22576ae5'}
def test_piped_receipts():
 for n,h in EXP.items(): assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h,n
 u=json.loads((D/'union-result.json').read_text('utf-8'))
 assert u['baseline_nodes']==901 and u['unique_nodes']==2423 and u['added_nodes']==1522
 assert u['complete'] is False and u['no_login'] is True and u['no_cookies_read'] is True and u['no_captcha_bypass'] is True
 assert len(u['sources'])==6
 d=json.loads((D/'deep-tree-result.json').read_text('utf-8'))
 assert d['instance']=='api.piped.private.coffee' and d['unique_roots']==24
 assert d['reply_pages_fetched']==40 and d['unique_ids']==1015 and d['parent_child_edges']==991
 assert d['root_stop_reason']=='repeated_nextpage' and d['complete'] is False
 assert d['authentication']=='none' and d['cookies_read'] is False and d['no_captcha_bypass'] is True
 assert d['automatic_retries']==0 and d['credential_values_persisted'] is False
 s=json.loads((D/'shallow-tree-result.json').read_text('utf-8'))
 assert s['unique_roots']==23 and s['unique_ids']==66 and s['complete'] is False
 inst=json.loads((D/'piped-instances-1180.json').read_text('utf-8'))
 ok=[x for x in inst['results'] if x.get('status')==200 and x.get('comments')==20]
 assert {x['host'] for x in ok}=={'api.piped.private.coffee','pipedapi.ducks.party'}
 assert inst['no_login'] is True and inst['no_cookies_read'] is True
def test_no_continuation_plaintext():
 for p in D.iterdir():
  text=p.read_text('utf-8')
  assert not re.search(r'nextpage=(?!<redacted>)[^\\\" ]{20,}',text),p.name
  assert not re.search(r'"(nextpage|repliesPage)"\s*:\s*"',text),p.name
def test_redaction():
 if not (_paths.find_script(ROOT, "scripts/research_youtube_piped_tree.py")).is_file():
  import pytest
  pytest.skip('DRL dependency scripts are not bundled in agent-wholly-reach')
 sys.path.insert(0,str(ROOT/'scripts'))
 import research_youtube_piped_tree as mod
 data={'nextpage':'A'*200,'x':[{'repliesPage':'B'*100}]}
 out=mod.redact(data)
 assert out['nextpage']['sha256']==hashlib.sha256(b'A'*200).hexdigest()
 assert out['x'][0]['repliesPage']['length']==100
 assert 'A'*200 not in json.dumps(out)
