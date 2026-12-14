from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / 'assets/live-receipts-1.6.322/ctrip-boundary/ctrip-comments-result.json'
SCRIPT = _paths.find_script(ROOT, "scripts/research_ctrip_comments.py")


def test_ctrip_partition_union_reaches_an_interface_boundary():
    raw = RESULT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (
        '0110064ae0b13d816fdcc26d2d0d59d8a37f1d61e4a6a481e96d9ca149cf6ce6')
    data = json.loads(raw.decode('utf-8'))
    assert data['authentication'] == 'none'
    assert data['cookies_read'] is False
    assert data['boundary_confirmed'] is True
    assert data['complete'] is False
    assert data['full_window_hint'] == 6831
    assert data['unique_comments'] == 5957 < data['full_window_hint']
    assert len(data['star_types']) == 6
    assert all(w['stop_reason'] == 'empty_page' for w in data['windows'])
    ids = [c['commentId'] for c in data['comments']]
    assert len(ids) == len(set(ids))


def test_partition_hint_cannot_falsely_close_the_corpus():
    source = SCRIPT.read_text(encoding='utf-8')
    assert 'full_hints' in source
    assert 'w.get("star_type") == 0' in source
    assert 'w.get("tag_id") == 0' in source
    assert 'boundary_confirmed' in source
    assert '--star-types' in source
    assert '--tag-ids' in source
