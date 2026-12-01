from pathlib import Path
import hashlib, json, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
B = ROOT / 'assets' / 'live-receipts-1.6.342' / 'fliggy-review-closure-1774'

def test_manifest_receipts_and_complete_coverage():
    m = json.loads((B / 'manifest.json').read_text(encoding='utf-8'))
    assert m['complete'] is True and m['boundary_confirmed'] is False
    assert m['stateless_http_boundary_confirmed'] is True
    assert m['coverage']['hinted_total'] == 197
    assert m['coverage']['unique_rate_ids'] == 197
    assert m['coverage']['duplicate_rows'] == 0
    assert len(m['pages']) if 'pages' in m else True
    for row in m['files']:
        assert hashlib.sha256((B / row['path']).read_bytes()).hexdigest() == row['sha256']
    summary = json.loads((B / 'summary.json').read_text(encoding='utf-8'))
    assert len(summary['reviews']) == 197
    assert len({r['rateId'] for r in summary['reviews']}) == 197
    assert summary['coverage']['merchant_reply_count'] == 56
    assert summary['coverage']['append_review_count'] == 59
    assert summary['coverage']['photo_entries'] == 11
    assert summary['media']['video']['probe']['format']['duration'].startswith('31.1')

def test_adapter_and_capture_script_are_packaged():
    script = ROOT / 'scripts' / 'research_fliggy_review_closure_1774.py'
    out = subprocess.run([sys.executable, str(script), '--receipts', str(B)], check=True, capture_output=True, text=True)
    data = json.loads(out.stdout)
    assert data['complete'] is True and data['coverage']['unique_rate_ids'] == 197
    node = ROOT / 'scripts' / 'capture_fliggy_reviews_1774.mjs'
    text = node.read_text(encoding='utf-8')
    assert 'queryRateList.do' in text and 'credentials:' in text
    assert 'cookie' not in text.lower()
