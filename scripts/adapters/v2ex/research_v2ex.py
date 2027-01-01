"""V2EX public v1 API. Adapted from Agent Reach 1.6.3 channels/v2ex.py (MIT)."""
import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'runtime'))
from research_public_json import fetch

SCHEMA = 'research-v2ex-v1'
BASE = 'https://www.v2ex.com'


def get_json(path, timeout):
    # One public request with bounded retries for transient transport/5xx
    # failures. Same endpoint and no credentials; never retry a hard denial.
    deadline = time.monotonic() + timeout
    data, error = None, None
    for attempt in range(2):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        _, data, error = fetch(BASE, path, remaining)
        if not error:
            return data, None
        if error not in ('ConnectionResetError', 'SSLEOFError', 'TimeoutError', 'Timeout', 'RemoteDisconnected',
                         'IncompleteRead', 'HTTP_408', 'HTTP_500', 'HTTP_502', 'HTTP_503', 'HTTP_504'):
            break
        if attempt or deadline - time.monotonic() <= 0.5:
            break
        time.sleep(0.4)
    return data, error or 'TIMEOUT'


def target(url):
    url = url.strip()
    if url.isdecimal():
        return 'read', url
    if url.lower().startswith(('v2ex.com/', 'www.v2ex.com/')):
        url = 'https://' + url
    p = urlsplit(url)
    if (p.scheme not in ('http', 'https') or p.hostname not in {'v2ex.com', 'www.v2ex.com'}
            or p.username is not None or p.port not in (443, None)):
        raise ValueError('BAD_INPUT')
    if p.path in ('', '/') and p.query == 'tab=hot':
        return 'hot', ''
    m = re.fullmatch(r'/(go|member|t)/([\w.-]+)/?', p.path)
    if not m:
        raise ValueError('BAD_INPUT')
    return {'go': 'node', 'member': 'user', 't': 'read'}[m[1]], m[2]


def published_at(value):
    try:
        seconds = int(value)
        if seconds > 0:
            dt = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc)
            return dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    except (ValueError, TypeError, OSError, OverflowError):
        pass
    return None


def member_name(row):
    member = row.get('member')
    return member.get('username') if isinstance(member, dict) else None


def topic_item(row):
    node = row.get('node')
    return dict(id=str(row['id']), kind='topic', title=row.get('title') or '',
                url=f"{BASE}/t/{row['id']}", text=row.get('content') or '',
                author=member_name(row), created=row.get('created'),
                published_at=published_at(row.get('created')), raw=row,
                node=node.get('name') if isinstance(node, dict) else None, replies=row.get('replies'))


def collect(action, value, limit, timeout):
    if action in ('read', 'replies') and not re.fullmatch('[0-9]+', value):
        return [], 'BAD_INPUT'
    if action in ('user', 'node', 'member-topics') and (
            not re.fullmatch(r'[\w.-]{1,80}', value) or not value.strip('.')):
        return [], 'BAD_INPUT'
    paths = {
        'hot': '/api/topics/hot.json',
        'node': '/api/topics/show.json?' + urlencode(dict(node_name=value, page=1)),
        'member-topics': '/api/topics/show.json?' + urlencode(dict(username=value)),
        'user': '/api/members/show.json?' + urlencode(dict(username=value)),
        'read': '/api/topics/show.json?' + urlencode(dict(id=value)),
        'replies': '/api/replies/show.json?' + urlencode(dict(topic_id=value, page=1)),
    }
    data, err = get_json(paths[action], timeout)
    if err:
        return [], err
    if action == 'user':
        if (not isinstance(data, dict) or not data.get('id') or not isinstance(data.get('username'), str)
                or data['username'].casefold() != value.casefold()):
            return [], 'NOT_FOUND'
        username = data['username']
        fields = {key: data.get(key) for key in ('username', 'bio', 'website', 'location',
                                                 'tagline', 'github', 'twitter', 'avatar_large')}
        return [dict(kind='profile', id=str(data['id']), url=f'{BASE}/member/{username}',
                     title=username, author=username, text=data.get('bio') or '',
                     created=data.get('created'), published_at=published_at(data.get('created')),
                     raw=data, **fields)], None
    if action == 'read' and isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return [], 'INVALID_RESPONSE'
    rows = [row for row in data[:limit] if isinstance(row, dict) and str(row.get('id', '')).isdigit()]
    if action == 'replies':
        return [dict(id=f"reply:{r['id']}", kind='comment', url=f'{BASE}/t/{value}',
                     title=f'reply in {value}', author=member_name(r), text=r.get('content') or '',
                     created=r.get('created'), published_at=published_at(r.get('created')), raw=r)
                for r in rows], None
    if action != 'read':
        return [topic_item(r) for r in rows], None
    if not rows or str(rows[0]['id']) != value:
        return [], 'NOT_FOUND'
    topic = topic_item(rows[0])
    if topic['replies'] == 0:
        return [topic], None
    replies, err = collect('replies', value, limit, timeout)
    return [topic, *replies], err or ('REPLIES_UNAVAILABLE' if topic['replies'] and not replies else None)


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    for flag in ('url', 'node', 'topic-id', 'username', 'replies-of', 'user'):
        group.add_argument('--' + flag)
    p.add_argument('--limit', type=int, default=20)
    p.add_argument('--timeout', type=float, default=30)
    p.add_argument('--output-dir', required=True)
    return p


def run(args):
    action, value = 'hot', ''
    try:
        if args.url is not None:
            action, value = target(args.url)
        else:
            for key, name in [('node','node'), ('topic_id','read'), ('username','member-topics'),
                              ('replies_of','replies'), ('user','user')]:
                if getattr(args, key) is not None:
                    action, value = name, getattr(args, key)
        if not 1 <= args.limit <= 100 or not 0 < args.timeout <= 600:
            raise ValueError('BAD_INPUT')
        items, error = collect(action, value, args.limit, args.timeout)
    except ValueError:
        items, error = [], 'BAD_INPUT'
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    query = dict(node='', topic_id='', username='', replies_of='', user='')
    key = {'node': 'node', 'read': 'topic_id', 'member-topics': 'username',
           'replies': 'replies_of', 'user': 'user'}.get(action)
    if key and error != 'BAD_INPUT':
        query[key] = value
    receipt = dict(schema=SCHEMA, platform='v2ex', access_mode='anonymous', action=action,
                   query=query, limitations=['First page of the anonymous public API only.'],
                   retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   ok=bool(items), status=('partial' if error else 'ok') if items else ('failed' if error else 'empty'),
                   items=items, rows_returned=len(items), complete=False, stop_reason=error or (None if items else 'EMPTY'))
    if error:
        receipt['note'] = error
    for name in ('result.json', 'run-summary.json'):
        (out / name).write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({k:v for k,v in receipt.items() if k != 'items'}))
    return 0 if items else 2


def main(argv=None):
    return run(build_parser().parse_args(argv))


if __name__ == '__main__':
    raise SystemExit(main())
