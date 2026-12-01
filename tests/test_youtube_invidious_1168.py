"""1.6.168 YouTube Invidious window receipts."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/live-receipts-1.6.168/youtube-invidious-1178'
EXP={'invidious-instances-1178.json':'755baa1c5984499d85daae8190a06bb48b273ff533d9dc4e57034d58e87e7154','shallow-tree-result.json':'0c8b646347e46b05da6e8b7bd77ef5c4f726c03da6c69b4809b08af7e419e0f5','deep-tree-result.json':'0931196317a4a80d7925542a3e24c967c947e362bead0ad9ecfc352e13921d79','union-result.json':'db9c89f8490dc43c3e2e2c39c9aefc765a140264cba0d2d02e20f4d50543bba1'}
def test_invidious_window():
 for n,h in EXP.items():assert hashlib.sha256((D/n).read_bytes()).hexdigest()==h
 u=json.loads((D/'union-result.json').read_text('utf-8'))
 assert u['baseline_nodes']==901 and u['unique_nodes']==1325 and u['added_nodes']==424
 assert u['complete'] is False and u['no_login'] is True and u['no_cookies_read'] is True
 d=json.loads((D/'deep-tree-result.json').read_text('utf-8'))
 assert d['instance']=='inv.nadeko.net' and d['root_pages_fetched']==37 and d['unique_roots']==720
 assert d['reply_stop_reason']=='rate_limited' and d['complete'] is False
 assert (ROOT/'scripts/research_youtube_invidious_union.py').exists()
