"""1.6.172 Ctrip reply boundary receipt."""
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'assets/live-receipts-1.6.172/ctrip-reply-boundary-1184'
H = '67bd8d229eed1e49503ac1b3bf457ad99289c3ae65a9df3ee149c8be7483b2f8'
def test_ctrip_reply_boundary():
    p = D/'reply-endpoints.json'
    assert hashlib.sha256(p.read_bytes()).hexdigest() == H
    d = json.loads(p.read_text('utf-8'))
    assert len(d['results']) == 10 and len(d['hot_tag_variants']) == 5
    assert d['authentication'] == 'none' and d['cookies_read'] is False
    assert d['no_captcha_bypass'] is True and d['automatic_retries'] == 0
    assert not [r for r in d['results'] if r.get('status') == 200 and (r.get('item_count') or 0) > 0]
    assert not [r for r in d['hot_tag_variants'] if (r.get('item_count') or 0) > 0]
    assert d['conclusion'].endswith('complete=false.')
