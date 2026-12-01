"""Bundled live receipt checks for WeChat embedded media extraction."""
from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1]/'assets'/'live-receipts-1.6.264'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def test_wechat_media_live_receipt():
 raw=(B/'wechat-media-live-1664'/'wechat-index-body-result.json').read_bytes()
 assert sha(raw)=='8ff654e977547bf7f6a25513269c887d7597b9860daefd58f5169c4ce2526a67'
 d=json.loads(raw)
 assert d['sogou_results']==10 and d['articles_with_body']==10
 assert d['media_url_count']==128 and d['complete'] is False
 assert d['authentication']=='none' and d['cookies_read'] is False
 assert all(row.get('media_url_count',0)>0 for row in d['results'])
def test_wechat_media_files_present():
 root=B/'wechat-media-live-1664'/'articles'
 files=list(root.glob('*.media.json'))
 assert len(files)==10
 total=0
 for f in files:
  d=json.loads(f.read_text(encoding='utf-8'))
  assert d['schema']=='wechat-article-media-v1' and d['complete'] is False
  assert all('token=' not in u and 'signature=' not in u for u in d['urls'])
  total+=d['count']
 assert total==128
