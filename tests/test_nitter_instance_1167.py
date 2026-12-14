"""1.6.167 Nitter instance recovery receipts."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/live-receipts-1.6.167/nitter-kareem-1177'
S=D/'nitter-recovery-summary-1177.json'
def test_receipt():
 assert hashlib.sha256(S.read_bytes()).hexdigest()=='3e384d067083a5ef09b33fc6479c9474bdeb22965dce4bbe7d0e5f37d9c5d4f9'
 d=json.loads(S.read_text('utf-8'))
 assert d['timeline']['items']==20 and d['timeline']['previous_timeline_items']==17
 assert d['timeline']['new_vs_all_packaged_assets']==['2123899406550528422']
 assert d['search']['status']==503 and d['status_page']['stop_reason']=='ACCESS_DENIED'
 assert d['complete'] is False and d['constraints']['no_cookies_or_profile'] is True
 t=json.loads((D/'timeline-result.json').read_text('utf-8'))
 assert t['instance']=='nitter.kareem.one' and len(t['items'])==20 and t['complete'] is False
 instances=(_paths.find_script(ROOT, "scripts/research_nitter_instances.py")).read_text('utf-8')
 assert 'nitter.kareem.one' in instances
