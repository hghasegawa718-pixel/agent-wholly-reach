from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1]/'assets'/'live-receipts-1.6.263'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def test_wechat_cache_boundary_receipt():
 raw=(B/'wechat-cache-boundary-1663'/'wechat-comment-cache-boundary-result.json').read_bytes()
 assert sha(raw)=='293a35e86ca50cb8f634ea9f87f75631e6b05a836ad4283ed1f391c8e9779f35'
 d=json.loads(raw)
 assert d['target'].startswith('WeChat Official Account article comments')
 assert 'No login' in d['constraints'] and 'paid call' in d['constraints']
 assert len(d['documents'])==5
 assert all(x['sha256'] and x['bytes']>0 for x in d['documents'])
def test_wechat_cache_boundary_conclusion():
 raw=(B/'wechat-cache-boundary-1663'/'wechat-comment-cache-boundary-result.json').read_bytes()
 d=json.loads(raw)
 assert 'no anonymous mirror' in d['conclusion']
 assert d['archive_boundary']['common_crawl'].startswith('CC-MAIN-2026-30')
 assert 'inconclusive' in d['archive_boundary']['wayback_cdx']
 assert any(x['query'].startswith('微信公众号 文章评论') for x in d['search_outcomes'])
 assert any(x['outcome'].startswith('HTTP 429') for x in d['search_outcomes'])
