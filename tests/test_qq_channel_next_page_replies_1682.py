import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT / 'assets/live-receipts-1.6.282/qq-channel-next-page-replies/qq-channel-replies-result.json'
SCRIPT = _paths.find_script(ROOT, "scripts/research_qq_channel_replies.py")


def test_live_qq_next_page_reply_tree_is_honestly_bounded():
    data = json.loads(RESULT.read_text(encoding='utf-8'))
    assert data['schema'] == 'research-qq-channel-replies-v1'
    assert data['authentication'] == 'none'
    assert data['complete'] is False
    assert data['roots_read'] == 13
    assert data['roots_with_next_page'] == 7
    assert data['replies_read'] == 52
    assert data['comment_count_hint'] == 65
    assert len(data['reply_pages']) == 11
    for comment in data['comments']:
        assert len(comment['replies']) == (comment.get('reply_count_hint') or 0)
    for receipt in data['receipts']:
        raw = RESULT.parent / receipt['raw_file']
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == receipt['sha256']


def test_adapter_keeps_anonymous_contract():
    source = SCRIPT.read_text(encoding='utf-8')
    assert 'uint32_service_type:1' in source
    assert 'GetNextPageReplies' in source
    assert 'cookies_read' in source
    assert 'ctx.cookies' not in source
    assert 'browser_profile' in source
