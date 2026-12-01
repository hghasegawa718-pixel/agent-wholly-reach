"""1.6.169 second Invidious instance window receipts."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/live-receipts-1.6.169/youtube-invidious-1179'
EXP={'invidious-instances-1179.json':'35a0c198aecb9cfbbe6f48527db8a77399854f1b900c56b35351737d76010f03','main-tree-result.json':'432f08a9a74c37bbf4d682b8c31bf7a342f67509ce64ad9ee23da6ad943f7869','rate-limit-tree-result.json':'e03696c15cbce663bb57ac52dceb9e832a181982d217acb4559a481d6ad6ca2d','union-result.json':'c54051ca328cc0a9e578e19790fcc416eeefdba119db05a3995dbce8924d9799'}
def test_invidious_second_instance():
 for n,h in EXP.items(): assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h
 u=json.loads((D/'union-result.json').read_text('utf-8'))
 assert u['baseline_nodes']==901 and u['unique_nodes']==1608 and u['added_nodes']==707
 assert u['complete'] is False and u['no_login'] is True and u['no_cookies_read'] is True and u['no_captcha_bypass'] is True
 m=json.loads((D/'main-tree-result.json').read_text('utf-8'))
 assert m['instance']=='inv.zzls.xyz' and m['root_pages_fetched']==51 and m['unique_roots']==1000
 assert m['reply_pages_fetched']==31 and m['unique_ids']==1237 and m['complete'] is False
 r=json.loads((D/'rate-limit-tree-result.json').read_text('utf-8'))
 assert r['root_stop_reason']=='rate_limited' and r['complete'] is False
 assert len(u['sources'])==5
