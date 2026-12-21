"""Candidate Bilibili public detail and hot-comment reader; not installed.

Requires the existing 1.2.8 research_social_search/research_community modules on
sys.path. Every request rechecks their live per-run consent. No credentials,
redirects, retries, alternate endpoints, media fetches or platform writes.
Replies means the replies embedded in /x/v2/reply, not a recursive reply API.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

import research_social_search as social

MAX_BYTES = 1024 * 1024
SCHEMA = 'social-bilibili-content-candidate-v1'

def transport(url):
    request = Request(url, headers={
        'User-Agent': 'Codex-public-evidence-read/1.0',
        'Accept': 'application/json'})
    try:
        with build_opener(social.NoRedirect()).open(request, timeout=20) as response:
            return response.status, response.headers.get('Content-Type', ''), response.read(MAX_BYTES + 1)
    except HTTPError as error:
        return error.code, error.headers.get('Content-Type', ''), error.read(MAX_BYTES + 1)

def _binding_matches(value, base):
    return isinstance(value, dict) and all(value.get(k) == base[k] for k in
        ('schema', 'platform', 'source_url', 'run_id', 'question_sha256', 'prompt_id'))

def _integer(value, minimum=0):
    return type(value) is int and value >= minimum

class CommentCountMismatch(ValueError):
    pass

def _comment(row, aid, thread_root=None):
    if not isinstance(row, dict) or str(row.get('oid_str', row.get('oid'))) != str(aid):
        raise ValueError('Comment video identifier mismatch')
    identifier = row.get('rpid_str', str(row.get('rpid', '')))
    if not isinstance(identifier, str) or not identifier.isdigit() or int(identifier) <= 0:
        raise ValueError('Missing comment identifier')
    root_id = str(row.get('root_str', row.get('root', '')))
    parent_id = str(row.get('parent_str', row.get('parent', '')))
    if thread_root is None:
        if root_id != '0' or parent_id != '0':
            raise ValueError('Top-level item is not a thread root')
    elif (root_id != thread_root or not parent_id.isdigit()
          or int(parent_id) <= 0 or parent_id == identifier):
        raise ValueError('Embedded reply belongs to another root or has invalid parent')
    member = row.get('member')
    content = row.get('content')
    if (not isinstance(member, dict) or not isinstance(content, dict)
            or not isinstance(content.get('message'), str)
            or not isinstance(member.get('uname'), str)
            or not _integer(row.get('ctime'))):
        raise ValueError('Missing comment text or authorship')
    children = row.get('replies')
    if children is None:
        children = []
    if not isinstance(children, list) or (thread_root is not None and children):
        raise ValueError('Unexpected embedded reply shape')
    replies = [_comment(child, aid, thread_root=identifier) for child in children]
    count = row.get('rcount')
    count = count if _integer(count) else None
    if count is not None and count < len(replies):
        raise CommentCountMismatch('Reported reply count is smaller than embedded preview')
    thread_ids = {identifier} | {reply['id'] for reply in replies}
    for reply in replies:
        reply['parent_in_returned_thread_subset'] = reply['parent_id'] in thread_ids
    return {'id': identifier, 'author': member['uname'],
            'author_id': str(member.get('mid', '')), 'created_unix': row['ctime'],
            'text': content['message'], 'likes': row.get('like'),
            'root_id': root_id, 'parent_id': parent_id,
            'embedding_relation': 'thread_root' if thread_root is None else 'same_thread_preview_not_direct_child',
            'reported_reply_count': count, 'embedded_reply_count': len(replies),
            'embedded_subset': count is None or count > len(replies),
            'embedded_replies': replies}

def bilibili_read(state_loader, run_id, question_sha256, prompt_id, source_url,
                  operation='detail', *, video_receipt=None, page=1, page_size=5,
                  previous=None, fetch=transport):
    platform, canonical, bvid = social.canonical_source(source_url)
    if platform != 'bilibili':
        raise ValueError('Only canonical Bilibili videos are supported')
    if operation not in ('detail', 'comments'):
        raise ValueError('Only detail or comments; embedded replies are included in comments')
    if not _integer(page, 1) or page > 2 or not _integer(page_size, 1) or page_size > 5:
        raise ValueError('Candidate scope is pages 1-2, page size 1-5')
    base = {'schema': SCHEMA, 'platform': platform, 'source_url': canonical,
            'bvid': bvid, 'operation': operation, 'run_id': run_id,
            'question_sha256': question_sha256, 'prompt_id': prompt_id,
            'observed_at': time.time(), 'transport_attempts': 0,
            'authentication': 'none', 'redirects_followed': 0, 'retries': 0,
            'evidence_level': 'none', 'stop_route': False,
            'completeness': 'unknown', 'transcript': 'not_requested'}
    aid = None
    if operation == 'detail':
        if previous is not None or video_receipt is not None or page != 1:
            raise ValueError('Detail does not accept a prior page or external aid')
        endpoint = 'https://api.bilibili.com/x/web-interface/view?' + urlencode({'bvid': bvid})
    else:
        if (not _binding_matches(video_receipt, base) or video_receipt.get('operation') != 'detail'
                or video_receipt.get('status') != 'ok' or video_receipt.get('stop_route')
                or not isinstance(video_receipt.get('content'), dict)
                or video_receipt['content'].get('bvid') != bvid
                or not _integer(video_receipt['content'].get('aid'), 1)):
            raise ValueError('A successful detail receipt from this run and BV is required')
        aid = video_receipt['content']['aid']
        if page == 1 and previous is not None:
            raise ValueError('Do not replay a prior comment page')
        if page > 1:
            if (not _binding_matches(previous, base) or previous.get('operation') != 'comments'
                    or previous.get('status') != 'ok' or previous.get('stop_route')
                    or previous.get('requested_page') != page - 1
                    or previous.get('requested_page_size') != page_size
                    or previous.get('aid') != aid):
                raise ValueError('Prior page is missing, mismatched or stopped; no request issued')
        endpoint = 'https://api.bilibili.com/x/v2/reply?' + urlencode({
            'type': 1, 'oid': aid, 'sort': 2, 'pn': page, 'ps': page_size})
        base.update(aid=aid, requested_page=page, requested_page_size=page_size,
                    sort='hot', recursive_replies='not_requested')
    # Fresh consent is checked immediately before the only transport call.
    social.gate(state_loader(), run_id, question_sha256, prompt_id, 'bilibili')
    base.update(request_url=endpoint, transport_attempts=1)
    try:
        status, content_type, raw = fetch(endpoint)
    except (URLError, TimeoutError, OSError):
        return {**base, 'status': 'network_unavailable', 'stop_route': True}
    base.update(http_status=status, content_type=content_type, response_bytes=len(raw),
                response_sha256=hashlib.sha256(raw).hexdigest())
    def stop(reason, **fields):
        return {**base, **fields, 'status': reason, 'stop_route': True}
    if len(raw) > MAX_BYTES:
        return stop('response_too_large')
    if 300 <= status < 400:
        return stop('redirect_not_followed')
    if status != 200:
        return stop('access_rejected')
    if 'json' not in content_type.lower():
        return stop('unexpected_content_type')
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError):
        return stop('invalid_json')
    if not isinstance(payload, dict) or type(payload.get('code')) is not int:
        return stop('invalid_payload')
    if payload['code'] != 0:
        return stop('api_rejected', api_code=payload['code'])
    data = payload.get('data')
    if not isinstance(data, dict):
        return stop('invalid_payload', api_code=0)
    if operation == 'detail':
        owner = data.get('owner')
        if (data.get('bvid') != bvid or not _integer(data.get('aid'), 1)
                or not isinstance(data.get('title'), str) or not data['title']
                or not isinstance(owner, dict) or not isinstance(owner.get('name'), str)):
            return stop('missing_or_mismatched_content', api_code=0)
        parts = data.get('pages')
        parts = parts if isinstance(parts, list) else []
        return {**base, 'status': 'ok', 'api_code': 0, 'evidence_level': 'video_description_metadata',
                'completeness': 'description_only_video_content_not_read',
                'content': {'aid': data['aid'], 'bvid': bvid, 'title': data['title'],
                            'description': data.get('desc'), 'author': owner['name'],
                            'author_id': owner.get('mid'), 'published_unix': data.get('pubdate'),
                            'parts': [{k: item.get(k) for k in ('page', 'part', 'cid', 'duration')}
                                      for item in parts if isinstance(item, dict)]}}
    pagination = data.get('page')
    if (not isinstance(pagination, dict) or any(not _integer(pagination.get(k))
            for k in ('num', 'size', 'count', 'acount'))):
        return stop('invalid_pagination', api_code=0)
    base['page'] = {k: pagination[k] for k in ('num', 'size', 'count', 'acount')}
    if pagination['num'] != page or pagination['size'] != page_size:
        return stop('pagination_inconsistent', api_code=0)
    if previous is not None and any(pagination[k] != previous.get('page', {}).get(k)
                                    for k in ('count', 'acount')):
        return stop('pagination_counts_changed', api_code=0)
    rows = data.get('replies')
    rows = [] if rows is None else rows
    if not isinstance(rows, list):
        return stop('invalid_comment_list', api_code=0)
    try:
        comments = [_comment(row, aid) for row in rows]
    except CommentCountMismatch:
        return stop('comment_counts_inconsistent', api_code=0)
    except ValueError:
        return stop('missing_or_mismatched_comments', api_code=0)
    ids = [comment['id'] for comment in comments]
    all_ids = ids + [reply['id'] for comment in comments for reply in comment['embedded_replies']]
    if len(set(all_ids)) != len(all_ids):
        return stop('duplicate_comments', api_code=0)
    prior_ids = (previous or {}).get('seen_top_level_ids', [])
    prior_all_ids = (previous or {}).get('seen_comment_ids', [])
    if any(identifier in prior_all_ids for identifier in all_ids):
        return stop('pagination_duplicate_comments', api_code=0)
    if not comments and pagination['count'] > len(prior_ids):
        return stop('pagination_empty_before_reported_total', api_code=0)
    embedded_count = sum(c['embedded_reply_count'] for c in comments)
    return {**base, 'status': 'ok', 'api_code': 0, 'evidence_level': 'public_comment_text',
            'completeness': 'hot_page_only_global_completeness_unverified',
            'embedded_subset': any(c['embedded_subset'] for c in comments),
            'top_level_count': len(comments), 'embedded_reply_count': embedded_count,
            'seen_top_level_ids': prior_ids + ids,
            'seen_comment_ids': prior_all_ids + all_ids, 'comments': comments,
            'pagination_next': 'unverified_do_not_infer_from_count',
            'scope': 'API count is not a proven top-level total; embedded replies are a subset, not recursive coverage.'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--question-sha256', required=True)
    parser.add_argument('--prompt-id', required=True)
    parser.add_argument('--url', required=True)
    parser.add_argument('--operation', choices=('detail', 'comments'), default='detail')
    parser.add_argument('--video-receipt')
    parser.add_argument('--previous')
    parser.add_argument('--page', type=int, default=1)
    parser.add_argument('--page-size', type=int, default=5)
    args = parser.parse_args()
    load = lambda name: json.loads(Path(name).read_text(encoding='utf-8')) if name else None
    receipt = bilibili_read(lambda: social.state_from_db(args.db), args.run_id,
        args.question_sha256, args.prompt_id, args.url, args.operation,
        video_receipt=load(args.video_receipt), previous=load(args.previous),
        page=args.page, page_size=args.page_size)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, sqlite3.Error) as exc:
        print(json.dumps({'schema': SCHEMA, 'status': 'stopped', 'stop_route': True,
                          'error_type': type(exc).__name__,
                          'message': 'Check current consent, binding, canonical BV and previous receipts; no request replayed.'}))
        raise SystemExit(2)
