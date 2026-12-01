"""1.6.171 Ctrip anonymous comment window receipts."""
import hashlib, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'assets/live-receipts-1.6.171/ctrip-comments-1183'
EXP = {
    'api-probe.json': '6a0cd586ad6fd91adb17a21254835ada596992c4e482150eaa20be25c7d0bf06',
    'config-probe.json': '0f5f447e3ae67b1c94c3a64de968f8d9d371fee992e228640b465ee6b9cfc16e',
    'paging-probe.json': '079ef6d13b6650e3beabeb8ba0332b4b321364a094c1559b044cbf63802a3615',
    'alt-endpoints.json': 'd5d79371afadee1191a09d9c3a6532a0e24aa1fbaf14b40bcd77eee4bb4d73d4',
    'other-poi.json': '987ff24522e22ed93e400d140e41944520f3141c7eb03131f3f39f8730cd5d6d',
    'deep-tree-result.json': '420c02b016f097fd2d4aeed0a5d8452a44677c89a9f2b8f296e73437e8a8c17f',
}

def test_ctrip_receipts():
    for name, digest in EXP.items():
        assert hashlib.sha256((D / name).read_bytes()).hexdigest() == digest, name
    d = json.loads((D / 'deep-tree-result.json').read_text('utf-8'))
    assert d['unique_comments'] == 4494 and d['pages_fetched'] == 305
    assert d['hinted_total'] == 6831 and d['complete'] is False
    assert len(d['windows']) == 5
    assert [w['pages_fetched'] for w in d['windows']] == [61] * 5
    assert [w['unique_in_window'] for w in d['windows']] == [3050, 965, 0, 333, 146]
    assert sum(1 for c in d['comments'] if c.get('replyInfo')) == 20
    assert d['authentication'] == 'none' and d['cookies_read'] is False
    assert d['credential_values_persisted'] is False and d['no_captcha_bypass'] is True
    assert d['automatic_retries'] == 0 and d['proxy_used'] is True
    c = json.loads((D / 'config-probe.json').read_text('utf-8'))
    assert c['union_unique_ids'] == 4494 and c['cookies_read'] is False
    assert c['no_captcha_bypass'] is True and c['automatic_retries'] == 0

def test_no_credentials_in_receipts():
    patterns = [r'(?i)authorization\s*[:=]', r'(?i)cookie\s*[:=]', r'(?i)bearer\s+[A-Za-z0-9._-]{20,}',
                r'(?i)x-sec-token\s*[:=]', r'(?i)api[_-]?key\s*[:=]\s*["\'][^"\']{12,}']
    for path in D.iterdir():
        text = path.read_text('utf-8')
        for pattern in patterns:
            assert not re.search(pattern, text), (path.name, pattern)
