"""1.6.164 new candidate boundary receipts."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'assets/candidate-boundaries-1.6.164'
P=D/'candidate-boundary-1174.json'
def test_boundary_contract():
    assert hashlib.sha256(P.read_bytes()).hexdigest()=='e0b4b52d84da54d0b5688788334a294a04f54f1d3a3ab32baff0235bb38834e9'
    assert hashlib.sha256((D/'toolzer-tiktok-comments.json').read_bytes()).hexdigest()=='a9d64d8bf57771a5497f2d56c287ca11b924db5575531753e17af2efa602566a'
    d=json.loads(P.read_text('utf-8'))
    by={c['name']:c for c in d['checks']}
    assert by['toolzerhub_tiktok_comments']['result']=='no_new_nodes'
    assert (by['toolzerhub_tiktok_comments']['tool_nodes'],by['toolzerhub_tiktok_comments']['prior_nodes'],by['toolzerhub_tiktok_comments']['new_nodes'])==(2419,2419,0)
    assert by['zhihu_scraper_mcp']['result']=='login_required'
    assert by['douyin_comment_screen']['result']=='login_required'
    assert by['rednote_trending_scraper']['result']=='licensed_only'
    assert d['constraints']['no_user_cookie_token_profile'] is True and d['complete'] is False
