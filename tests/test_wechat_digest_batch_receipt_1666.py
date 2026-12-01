"""Bundled live receipt checks for batch WeChat digest reading."""
from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1]/'assets'/'live-receipts-1.6.266'
def test_wechat_digest_batch_receipt():
 raw=(B/'wechat-message-digest-batch-1666'/'wechat-message-digest-result.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='a67c98cec6eddfec33bc19ac24ba95f867831d69f063a33fdaa1508672fcedcb'
 d=json.loads(raw)
 assert d['articles_read']==12 and d['digest_rows']==484
 assert d['quoted_rows']==11 and len(d['quoted_messages'])==11
 assert d['complete'] is False and d['cookies_read'] is False
 assert d['captcha_solved'] is False and d['paid_calls']==0
 assert d['source_route'].startswith('existing public WeChat index-body receipt')
 assert '阅读原文' not in [x['text'] for x in d['quoted_messages']]
