from pathlib import Path
import hashlib, json, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
B = ROOT / 'assets' / 'live-receipts-1.6.343' / 'mafengwo-wxapp-closure-1775'

def test_receipt_coverage_and_hashes():
    m = json.loads((B / 'manifest.json').read_text(encoding='utf-8'))
    s = json.loads((B / 'summary.json').read_text(encoding='utf-8'))
    assert m['complete'] is True and m['boundary_confirmed'] is False
    assert s['coverage']['wxapp_unique_comments'] == 2230
    assert s['coverage']['pagelet_only_reviews'] == 66
    assert s['coverage']['union_all_text_nodes'] == 2394
    assert s['coverage']['hinted_counter_is_coverage'] is False
    assert s['coverage']['reply_tree_complete'] is False
    assert s['media']['sheets_actually_viewed'] == 25
    for row in m['files']:
        assert hashlib.sha256((B / row['path']).read_bytes()).hexdigest() == row['sha256']

def test_adapter_is_packaged_and_terminal_contract():
    sys.path.insert(0, str(ROOT / 'scripts'))
    import research_mafengwo_wxapp_closure_1775 as a
    url = a.build_url('3474', 3, 7)
    assert 'comment_list' in url and '"tag":3' in url and '"no":7' in url
    result = json.loads((B / 'wxapp-closure-result.json').read_text(encoding='utf-8'))
    assert result['complete'] is True and result['unique_comments'] == 2230
    assert all(w['terminal'] == 'next_false' for w in result['windows'])
    assert result['cookies_read'] is False and result['captcha_bypass'] is False
    assert result['credential_values_persisted'] is False
