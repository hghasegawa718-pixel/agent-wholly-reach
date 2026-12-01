"""1.6.172 Mafengwo anonymous POI comment receipts."""
import hashlib, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'assets/live-receipts-1.6.172/mafengwo-poi-comments-1184'
EXP = {
    'endpoint-probe.json': '10dd60192dad6451680b4917e96402dc4f4451e9e8a653fb51fcff8b7109f044',
    'shallow-result.json': 'e16dfe2ddccedc3b675cfa6910972c4b1c4928ddd6e42f00b184455d996bcd06',
    'deep-result.json': 'db55eeec66c34ac5b00ed94d9c2e4cf7a901d3a729a6c9b9f2784edf3bec6da2',
}
def test_mafengwo_receipts():
    for n, h in EXP.items():
        assert hashlib.sha256((D/n).read_bytes()).hexdigest() == h, n
    d = json.loads((D/'deep-result.json').read_text('utf-8'))
    assert d['poi_id'] == '3474' and d['unique_reviews'] == 75
    assert d['embedded_replies'] == 94 and d['hinted_total'] == 11978
    assert d['hinted_pages'] == 5 and d['pages_fetched'] == 7
    assert [p.get('new_unique') for p in d['pages'][:7]] == [15,15,15,15,15,0,0]
    assert d['complete'] is False and d['authentication'] == 'none'
    assert d['cookies_read'] is False and d['credential_values_persisted'] is False
    assert d['no_captcha_bypass'] is True and d['automatic_retries'] == 0
    assert all(r['reviewId'].isdigit() for r in d['reviews'][:5])
    probe = json.loads((D/'endpoint-probe.json').read_text('utf-8'))
    ok = [r for r in probe['results'] if r.get('host') == 'pagelet.mafengwo.cn' and r.get('status') == 200]
    assert ok and probe['cookies_read'] is False
def test_no_credentials():
    patterns = [r'(?i)authorization\s*[:=]', r'(?i)cookie\s*[:=]', r'(?i)bearer\s+[A-Za-z0-9._-]{20,}',
                r'(?i)x-sec-token\s*[:=]', r'(?i)api[_-]?key\s*[:=]\s*["\'][^"\']{12,}']
    for p in D.iterdir():
        text = p.read_text('utf-8')
        for pattern in patterns:
            assert not re.search(pattern, text), (p.name, pattern)
