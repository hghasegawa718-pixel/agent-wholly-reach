"""Bundled live receipt checks for Douban rexxar comment trees."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'assets'/'live-receipts-1.6.269'
def test_first_douban_rexxar_tree():
 raw=(B/'douban-rexxar-tree'/'douban-rexxar-tree-result.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='1cf7ecb9ef184a3517e3d9f816f6c748d5d2b89d98d854d7b7099399164d7bfd'
 d=json.loads(raw)
 assert d['schema']=='research-douban-rexxar-tree-v1' and d['api_root_total']==258
 assert d['unique_comment_nodes']==307 and d['explicit_reply_fetches']==30
 cs=d['comments']
 assert sum(1 for c in cs if c['parent_comment_id'] is None)==258
 assert sum(1 for c in cs if c['parent_comment_id'])==49
 assert d['complete'] is False and d['cookies_read'] is False and d['tokens_read'] is False
 assert d['browser_profile_read'] is False and d['challenge_solved'] is False
 assert d['identity_rotated'] is False and d['automatic_retries']==0

def test_second_douban_rexxar_tree():
 raw=(B/'douban-rexxar-tree-2'/'douban-rexxar-tree-result.json').read_bytes()
 assert hashlib.sha256(raw).hexdigest()=='06fca4fa81cdb1897753e7db06697313f5c6ba799daa9b77cb42c6931721d21c'
 d=json.loads(raw)
 assert d['api_root_total']==40 and d['unique_comment_nodes']==61
 cs=d['comments']
 assert sum(1 for c in cs if c['parent_comment_id'] is None)==40
 assert sum(1 for c in cs if c['parent_comment_id'])==21
 assert d['complete'] is False

def test_script_does_not_read_session_state():
 s=(_paths.find_script(ROOT / "scripts", "research_douban_rexxar_tree.py")).read_text(encoding='utf-8')
 assert '"nested": 1' in s and '/replies?' in s
 assert 'cookies_read": False' in s and 'automatic_retries": 0' in s
