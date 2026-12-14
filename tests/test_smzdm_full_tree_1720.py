from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'assets/live-receipts-1.6.321/smzdm-full-tree'
SCRIPT = _paths.find_script(ROOT, "scripts/research_smzdm_comments.py")


def load(name):
    path = BASE / name / 'smzdm-comments-result.json'
    return json.loads(path.read_text(encoding='utf-8')), path


def test_smzdm_full_public_tree_closes_without_login():
    data, path = load('full-article')
    assert data['authentication'] == 'none'
    assert data['cookies_read'] is False
    assert data['complete'] is True
    assert data['complete_basis'].startswith('coverage_closed')
    assert data['root_hint'] == 835
    assert data['roots_read'] == 835
    assert data['reply_hint'] == 68
    assert data['replies_read'] == 68
    assert data['total_hint'] == 903
    assert data['nodes_read'] == 903
    assert data['coverage_closed'] is True
    assert sum(int(r.get('child_total') or 0) for r in data['roots']) == 68
    assert data['root_pages'] == 43
    for receipt in data['receipts']:
        raw = path.parent / receipt['file']
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == receipt['sha256']


def test_zero_comment_article_is_not_falsely_closed():
    data, _ = load('zero-comment-control')
    assert data['roots_read'] == 0
    assert data['root_hint'] == 0
    assert data['coverage_closed'] is False
    assert data['complete'] is False


def test_adapter_keeps_anonymous_contract_and_guard():
    source = SCRIPT.read_text(encoding='utf-8')
    assert 'root_hint > 0' in source
    assert 'coverage_closed' in source
    assert 'cookies_read' in source
    assert 'ctx.cookies' not in source
