"""1.6.166 Redlib live instance and cursor boundary."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/live-receipts-1.6.166/redlib-zanity-1176'
EXP={'redlib-instances-1176.json':'593a142dc7dbf044e2af605c77ad0606be2f929473830b10bb4994d493741cf6','redlib-sorts-result.json':'f6cde19a3bc21706c4da1e99bab292b456ad3eeb92c3876ebbbe6430b3f385c8','redlib-cursor-result.json':'3eb258fcf9d1ee710c4b30f534e731e7c544bdb4e85454b6ef4cd25158d56e3d','redlib-adapter-smoke-result.json':'b50075e297d00812ad158e8ad0f91157a23d7c11a8af435c376a098a139dfde7'}
def test_receipts():
 for n,h in EXP.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h
 d=json.loads((D/'redlib-cursor-result.json').read_text('utf-8'))
 assert d['schema']=='redlib-cursor-crawl-1176' and d['post_id']=='1xtzyoo'
 assert d['pages']==6 and d['redlib_unique']==1103 and d['prior_nodes']==9072
 assert d['new_ids']==[] and d['combined_unique']==9072
 assert d['complete'] is False and d['no_login'] is True and d['no_cookies_read'] is True
 s=json.loads((D/'redlib-sorts-result.json').read_text('utf-8'))
 assert s['redlib_unique']==952 and s['new_ids']==[]
 assert (_paths.find_script(ROOT, "scripts/research_redlib_cursor.py")).exists()
