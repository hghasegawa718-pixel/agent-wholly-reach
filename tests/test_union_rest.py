"""Offline public adapter contracts: drive the CLI through a bounded fake HTTPS handler."""
import base64
import io
import json
import urllib.request
from urllib.parse import parse_qs, urlsplit

import pytest

import research_github as gh
import research_reddit_public as reddit
import research_v2ex as v2ex
import research_xueqiu as stock


@pytest.fixture
def wire(monkeypatch):
    calls, replies = [], []

    def send(handler, request):
        assert request.get_method() == 'GET'
        assert not {'cookie', 'authorization', 'proxy-authorization'} & {
            k.lower() for k, _ in request.header_items()}
        calls.append(request.full_url)
        reply = replies.pop(0)
        code, data = reply if isinstance(reply, tuple) else (200, reply)
        response = io.BytesIO(data if isinstance(data, bytes) else json.dumps(data).encode())
        response.code = response.status = code
        response.msg = 'fixture'
        response.info = lambda: {'location': 'https://example.invalid/login'}
        return response

    monkeypatch.setattr(urllib.request.HTTPSHandler, 'https_open', send)
    monkeypatch.setattr(urllib.request.HTTPHandler, 'http_open', lambda *a: pytest.fail('plain HTTP'))
    return calls, replies


def run(module, out, *args, code=0):
    argv = [*args, '--output-dir', str(out)]
    if module is gh:
        with pytest.raises(SystemExit) as exc:
            module.run(module.build_parser().parse_args(argv))
        assert exc.value.code == code
    else:
        assert module.main(argv) == code
    name = 'reddit-public-result.json' if module is reddit else 'result.json'
    receipt = json.loads((out / name).read_text(encoding='utf8'))
    assert receipt['schema'] == module.SCHEMA and receipt['access_mode'] == 'anonymous'
    assert not receipt['complete']
    return receipt


POST = dict(id='abc12', title='Python packaging', author='writer', selftext='A question',
            subreddit='Python', score=123, num_comments=1, created_utc=1700000000,
            permalink='/r/Python/comments/abc12/python_packaging/')


def listing(*rows):
    return {'data': {'children': [{'data': row} for row in rows]}}


@pytest.mark.parametrize('flag,target', [('--url', 'abc12'), ('--post-id', 'ABC12'),
    ('--url', 'https://redd.it/abc12?share=ignored'), ('--url', 'redd.it/abc12/'),
    ('--url', 'https://reddit.com/comments/abc12/'),
    ('--url', 'https://old.reddit.com/r/Python/comments/abc12/python_packaging/')])
def test_reddit_read_post_and_embedded_comments(tmp_path, wire, flag, target):
    calls, replies = wire
    comments = listing(dict(id='c1', author='r', body='one', replies=listing(dict(id='c2', body='two'))))
    comments['data']['children'].append({'kind': 'more', 'data': {'count': 42}})
    replies.append([listing(POST), comments])
    out = run(reddit, tmp_path, flag, target, '--sort', 'top')
    assert len(calls) == 1 and calls[0].startswith('https://www.reddit.com/')
    assert 'share' not in calls[0] and 'sort=top' in calls[0]
    assert '/comments/abc12' in calls[0]
    assert out['item']['text'] == 'A question' and out['comments_returned'] == 1
    assert out['comments'][0]['replies'][0]['text'] == 'two'
    assert [v['kind'] for v in out['items']] == ['post', 'comment']


@pytest.mark.parametrize('reply,reason', [((429, {}), 'RATE_LIMITED'), ((302, {}), 'VISITOR_REDIRECT'),
    (b'<html>Login required</html>', 'LOGIN_REQUIRED'), ([None, {}], 'INVALID_UPSTREAM_RESPONSE'),
    ([listing(dict(POST, id='other')), listing()], 'IDENTITY_MISMATCH')])
def test_reddit_no_redirect_retry_or_unrelated_data(tmp_path, wire, reply, reason):
    calls, replies = wire
    replies.append(reply)
    out = run(reddit, tmp_path, '--url', 'https://redd.it/abc12', code=2)
    assert len(calls) == 1 and out['stop_reason'] == reason and not out['items']


@pytest.mark.parametrize('target', ['https://redd.it.evil.invalid/abc12', 'https://u@redd.it/abc12',
    'https://redd.it/abc12/extra', 'https://reddit.com/comments/abc12/%2E%2E', 'not-an-id'])
def test_reddit_rejects_bad_targets(target, wire):
    with pytest.raises(ValueError):
        reddit.canonical_url(target)
    assert not wire[0]


@pytest.mark.parametrize('args,sort', [(['--subreddit', 'r/python'], 'new'),
    (['--subreddit', 'python', '--sort', 'hot'], 'hot'),
    (['--query', 'pip & venv'], 'relevance'), (['--query', 'pip & venv', '--sort', 'comments'], 'comments')])
def test_reddit_list_sort_and_dedup(tmp_path, wire, args, sort):
    calls, replies = wire
    replies.append(listing(POST, POST))
    out = run(reddit, tmp_path, *args)
    parts = urlsplit(calls[0])
    if args[0] == '--subreddit':
        assert parts.path == f'/r/python/{sort}.json'
    else:
        params = parse_qs(parts.query)
        assert params['q'] == ['pip & venv'] and params['sort'] == [sort]
    assert out['sort'] == sort and len(out['items']) == 1 and out['items'][0]['score'] == 123


def test_v2ex_profile_not_member_topics(tmp_path, wire):
    calls, replies = wire
    profile = dict(id=17, username='Alice', bio='developer', location='Shanghai',
                   created=1700000000, website='https://example.org', avatar_large='//cdn.example.org/a')
    replies.extend([profile, [dict(id=10, title='Discussion', member=profile)]])
    out = run(v2ex, tmp_path / 'profile', '--user', 'alice')
    row, = out['items']
    assert row['kind'] == 'profile' and row['published_at'] == '2023-11-14T22:13:20Z'
    assert row['raw'] == profile and row['location'] == 'Shanghai' and row['text'] == 'developer'
    out = run(v2ex, tmp_path / 'topics', '--username', 'Alice')
    assert out['items'][0]['kind'] == 'topic' and out['query']['username'] == 'Alice'
    assert calls == ['https://www.v2ex.com/api/members/show.json?username=alice',
                     'https://www.v2ex.com/api/topics/show.json?username=Alice']


@pytest.mark.parametrize('target', ['v2ex.com/t/12', 'http://www.v2ex.com/t/12#reply2', '12'])
def test_v2ex_topic_and_replies(tmp_path, wire, target):
    calls, replies = wire
    replies.extend([dict(id=12, title='Packaging', replies=1, content='Question'),
                    [dict(id=99, content='Answer', created=1700000000, member={'username': 'A'})]])
    out = run(v2ex, tmp_path, '--url', target)
    topic, reply = out['items']
    assert topic['text'] == 'Question' and reply['text'] == 'Answer' and reply['author'] == 'A'
    assert out['query']['topic_id'] == '12' and reply['title'] == 'reply in 12'
    assert calls[1].endswith('/api/replies/show.json?topic_id=12&page=1')


def test_v2ex_reply_boundary_retains_only_topic(tmp_path, wire):
    calls, replies = wire
    replies.extend([[dict(id=12, title='Question', replies=2)], (401, {})])
    out = run(v2ex, tmp_path, '--topic-id', '12')
    assert len(calls) == 2 and len(out['items']) == 1
    assert out['status'] == 'partial' and out['stop_reason'] == 'LOGIN_REQUIRED'


def test_github_repository_and_search_keep_metadata_and_readme(tmp_path, wire):
    calls, replies = wire
    repo = dict(full_name='owner/project', html_url='https://github.com/owner/project',
                owner={'login': 'owner'}, license={'spdx_id': 'MIT'}, topics=['test'],
                created_at='2020-01-01', updated_at='2026-01-01', archived=False, stargazers_count=42)
    replies.extend([{'items': [repo]}, repo, dict(encoding='base64', content=base64.b64encode(b'Hello').decode())])
    result = run(gh, tmp_path / 'search', '--query', 'topic:test')
    read = run(gh, tmp_path / 'read', '--url', 'owner/project.git')
    assert read['items'][0]['raw'] == result['items'][0]['raw']
    assert read['items'][0]['raw']['license'] == 'MIT' and read['items'][0]['stars'] == 42
    assert result['items'][0]['published_at'] == '2020-01-01'
    assert read['items'][1]['text'] == 'Hello' and calls[-1].endswith('/readme')


def test_github_pull_request_and_comments(tmp_path, wire):
    calls, replies = wire
    replies.extend([dict(number=42, pull_request={}, body='Change', comments=1, state='open',
                         labels=[{'name': 'review'}], created_at='2026-01-01'),
                    [dict(id=17, user={'login': 'reviewer'}, body='OK')]])
    out = run(gh, tmp_path, '--url', 'https://github.com/owner/project/pull/42')
    pr, comment = out['items']
    assert pr['kind'] == 'pull_request' and pr['raw']['is_pull_request']
    assert pr['labels'] == ['review'] and comment['author'] == 'reviewer'
    assert calls[1].endswith('/issues/42/comments?per_page=10')


def test_github_legacy_file_and_issue_list(tmp_path, wire):
    calls, replies = wire
    replies.extend([dict(encoding='base64', content=base64.b64encode(b'guide').decode()),
                    [dict(number=23, title='Bug', state='closed', comments=2)]])
    file = run(gh, tmp_path / 'file', '--mode', 'file', '--owner', 'a', '--repo', 'b',
               '--path', 'docs/quick start.md')
    issues = run(gh, tmp_path / 'issues', '--mode', 'issues', '--url', 'a/b', '--state', 'closed')
    assert file['items'][0]['text'] == 'guide' and calls[0].endswith('/contents/docs/quick%20start.md')
    assert issues['items'][0]['id'] == 'issue:23' and 'state=closed' in calls[1]


@pytest.mark.parametrize('flags,path', [([], '/api/topics/hot.json'),
    (['--node', 'python'], '/api/topics/show.json?node_name=python&page=1'),
    (['--replies-of', '17'], '/api/replies/show.json?topic_id=17&page=1')])
def test_v2ex_legacy_first_page(tmp_path, wire, flags, path):
    calls, replies = wire
    replies.append([dict(id=12, title='Question', content='text'), dict(id=13, content='more')])
    out = run(v2ex, tmp_path, *flags, '--limit', '1')
    assert calls == ['https://www.v2ex.com' + path]
    assert len(out['items']) == 1 and out['items'][0]['text'] == 'text'


def test_github_denial_stops_before_readme(tmp_path, wire):
    calls, replies = wire
    replies.append((403, {}))
    out = run(gh, tmp_path, '--owner', 'a', '--repo', 'b', code=2)
    assert len(calls) == 1 and out['stop_reason'] == 'ACCESS_DENIED'


def test_mainland_quote_optional_units_and_partial_boundary(tmp_path, wire):
    calls, replies = wire
    fields = ['1', '贵州茅台', '600519', '123', '122', '121', '5623'] + [''] * 38 + ['100.23']
    replies.extend([('v_sh600519="' + '~'.join(fields) + '";').encode('gbk'), (429, {})])
    out = run(stock, tmp_path, '--symbol', '600519,000001,AAPL')
    assert len(calls) == 2 and not out['token_bootstrapped'] and out['via'] == 'tencent'
    assert out['status'] == 'partial' and out['stop_reason'] == 'RATE_LIMITED'
    raw = out['items'][0]['raw']
    assert raw['volume'] == '5623' and raw['volume_unit'] == '手'
    assert raw['market_capital'] == '100.23' and raw['market_capital_unit'] == '亿元'
