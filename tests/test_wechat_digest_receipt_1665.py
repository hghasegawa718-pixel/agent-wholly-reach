"""Bundled live receipt checks for the WeChat 留言回复汇总 digest route."""
from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1]/'assets'/'live-receipts-1.6.265'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def test_wechat_digest_live_receipt():
 raw=(B/'wechat-message-digest-1665'/'wechat-message-digest-result.json').read_bytes()
 assert sha(raw)=='e295e97aa0a8e7195df73cd4e5bde53f0884c31cfee3238b7c3b791e63dbf0f6'
 d=json.loads(raw)
 assert d['articles_read']==7 and d['digest_rows']==484
 assert d['complete'] is False and d['cookies_read'] is False
 assert d['captcha_solved'] is False and d['paid_calls']==0
 assert d['source_route'].startswith('existing public WeChat index-body receipt')
 assert len(d['digests'])==484
 assert all(x['source_url'].startswith('https://mp.weixin.qq.com/') for x in d['digests'])
 assert all(x['question'] and x['answer'] for x in d['digests'])
