from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1]/'assets'/'live-receipts-1.6.262'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def test_awr_js_audit():
 raw=(B/'wechat-js-audit-1661'/'js-audit-result.json').read_bytes()
 assert sha(raw)=='ca090b3ba55916435cf10cf425d1f58138a060e6ca76a6b550e2085e0c3ad1e6'
 d=json.loads(raw)
 assert d['assets_discovered']==137 and d['assets_fetched']==137
def test_awr_wechat_comment_alternatives():
 a=json.loads((B/'getcommentreply-1661'/'getcommentreply-result.json').read_bytes())
 b=json.loads((B/'getappmsgext-1661'/'getappmsgext-result.json').read_bytes())
 c=json.loads((B/'preload-comment-1661'/'preload-comment-result.json').read_bytes())
 assert a['json_variant_no_session'] is True
 assert b['response_has_comments'] is False and b['base_resp_has_appmsg_token'] is False
 assert c['preload_nonempty']==0
 assert all(x['complete'] is False for x in (a,b,c))
