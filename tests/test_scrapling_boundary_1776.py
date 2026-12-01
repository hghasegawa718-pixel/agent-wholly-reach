from pathlib import Path
import hashlib, json
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'assets/live-receipts-1.6.344/scrapling-full-feature-1776'
def test_receipt_and_vendor():
    m=json.loads((B/'manifest.json').read_text(encoding='utf-8'))
    assert m['boundary_confirmed'] is True and m['complete'] is False
    for row in m['files']:
        assert hashlib.sha256((B/row['path']).read_bytes()).hexdigest()==row['sha256']
    cov=json.loads((B/'method-coverage.json').read_text(encoding='utf-8'))
    assert cov['wechat']['all_no_session'] is True and cov['wechat']['network_endpoint_count']==7
    assert cov['zhihu']['api'].startswith('HTTP 403')
    assert all(v['used'] for v in cov['methods'].values())
    vend=ROOT/'vendor/scrapling-runtime'
    assert (vend/'scrapling/__init__.py').is_file()
    vm=json.loads((vend/'RUNTIME-MANIFEST.json').read_text(encoding='utf-8'))
    assert vm['version']=='0.5.1' and vm['files']>1000
def test_adapter_bootstrap_is_sandboxed():
    text=(ROOT/'scripts/research_scrapling_boundary_1776.py').read_text(encoding='utf-8')
    assert 'scrapling-runtime' in text and 'no_cookie_values_persisted' in text
    assert 'redact(' in text and 'pass_ticket' in text
