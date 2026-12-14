from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'assets/live-receipts-1.6.321/qq-channel-coverage'
SCRIPT = _paths.find_script(ROOT, "scripts/research_qq_channel_replies.py")
CASES = (
    ('main-post', 13, 52, 65, 11),
    ('embedded-post', 3, 4, 7, 0),
)


def test_qq_channel_public_counts_include_replies_and_close():
    for name, roots, replies, hint, next_pages in CASES:
        path = BASE / name / 'qq-channel-replies-result.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        assert data['authentication'] == 'none'
        assert data['cookies_read'] is False
        assert data['tokens_read'] is False
        assert data['browser_profile_read'] is False
        assert data['roots_read'] == roots
        assert data['replies_read'] == replies
        assert data['comment_count_hint'] == hint
        assert data['nodes_read'] == roots + replies == hint
        assert len(data['reply_pages']) == next_pages
        assert data['is_finish'] in (True, 1)
        assert data['per_root_reply_hints_matched'] is True
        assert data['coverage_closed'] is True
        # Exact public-count closure is reported as complete for this post.
        assert data['complete'] is True
        assert data['complete_basis'].startswith('coverage_closed')
        for row in data['per_root_reply_hints']:
            assert row['matched'] is True
        for receipt in data['receipts']:
            raw = path.parent / receipt['raw_file']
            assert hashlib.sha256(raw.read_bytes()).hexdigest() == receipt['sha256']


def test_embedded_only_posts_are_not_failed_and_adapter_stays_anonymous():
    source = SCRIPT.read_text(encoding='utf-8')
    assert 'if payloads and (not guild_id or not feed_id)' in source
    assert 'evaluate_next_pages(payloads' in source
    assert 'coverage_closed' in source
    assert 'hints.get("is_finish") in (True, 1)' in source
    assert 'ctx.cookies' not in source
    assert 'uint32_service_type:1' in source
