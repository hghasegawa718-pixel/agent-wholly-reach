"""Bundled live receipt checks for Zhihu question SSR hot comments."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'assets'/'live-receipts-1.6.268'/'zhihu-question-hot-comments'
def test_zhihu_question_hot_comment_receipt():
 raw=(B/'result.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='4cceb7ff3f57199f52627415caf7748e7baf8784450bc72be33aee8068937d73'
 d=json.loads(raw)
 assert d['schema']=='research-zhihu-question-hot-comments-v1'
 assert d['http_status']==403 and d['comment_label']==64
 assert d['initial_data_bytes']==89599
 assert d['initial_data_sha256']=='96130c40fbd57935aca4e57239b7498bc521109609a20c79c6d5114f43f64a0c'
 assert d['unique_comments']==2 and len(d['comments'])==2
 assert {c['id'] for c in d['comments']}=={'11434797051','11435154956'}
 assert all(c['content'] and c['like_count'] is not None for c in d['comments'])
 assert d['complete'] is False and d['cookies_read'] is False and d['tokens_read'] is False
 assert d['browser_profile_read'] is False and d['challenge_solved'] is False
 assert d['identity_rotated'] is False and d['automatic_retries']==0
 assert 'session' not in d and 'redirect' not in d

def test_runner_does_not_persist_session_values():
 source=_paths.find_script(ROOT / 'scripts', 'research_zhihu_question_hot_comments.mjs').read_text(encoding='utf-8')
 assert 'redirect:' not in source and 'session:' not in source
 assert 'hotComment' in source and 'js-initialData' in source
 assert 'challenge_solved: false' in source and 'cookies_read: false' in source


def test_second_question_hot_comment_receipt():
 raw=(B.parent/'zhihu-question-hot-comments-2'/'result.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='0c1e9f5134cdebea8633d2e7cd9c03786a200da9004487afcf65af437911c5c5'
 d=json.loads(raw)
 assert d['http_status']==403 and d['comment_label']==63
 assert d['unique_comments']==1 and d['comments'][0]['id']=='11566259299'
 assert d['complete'] is False and d['cookies_read'] is False
