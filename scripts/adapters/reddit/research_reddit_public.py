"""Bounded, credential-free attempt at Reddit's ordinary public JSON endpoint.

A network-security challenge is recorded as a platform boundary rather than
solved. Subreddit names follow the Agent Reach 1.6.3 public action contract.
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
import re
from research_public_json import fetch
import datetime
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


SCHEMA = "research-reddit-public-v1"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.reddit.com/",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


BASE = 'https://www.reddit.com'
POST_ID = r'[a-zA-Z0-9]{1,16}'
POST_PATH = re.compile(rf'/(?:r/([a-zA-Z0-9_]{{1,21}})/)?comments/({POST_ID})(?:/[^/]+)*/?')
SORTS = {
    'subreddit': ('new', 'hot', 'top', 'rising', 'controversial'),
    'search': ('relevance', 'hot', 'top', 'new', 'comments'),
    'read': ('best', 'confidence', 'top', 'new', 'controversial', 'old', 'qa'),
}


def canonical_url(value):
    target = str(value or '').strip()
    if re.fullmatch(POST_ID, target):
        return f'{BASE}/comments/{target.lower()}/'
    if target.lower().startswith('redd.it/'):
        target = 'https://' + target
    parsed = urlsplit(target)
    if parsed.scheme not in {'https', 'http'}:
        raise ValueError('https_reddit_post_url_required')
    if parsed.username is not None or parsed.port not in (None, 443):
        raise ValueError('reddit_host_required')
    if parsed.hostname in {'redd.it', 'www.redd.it'}:
        short = re.fullmatch(rf'/({POST_ID})/?', parsed.path)
        if not short:
            raise ValueError('reddit_post_path_required')
        # Resolve locally; never open the shortener or follow a redirect.
        return f'{BASE}/comments/{short[1].lower()}/'
    if parsed.hostname not in {'www.reddit.com', 'old.reddit.com', 'reddit.com'}:
        raise ValueError('reddit_host_required')
    if parsed.path.rstrip('/').lower().endswith('.json'):
        raise ValueError('ordinary_post_url_required')
    if not POST_PATH.fullmatch(parsed.path):
        raise ValueError('reddit_post_path_required')
    for part in parsed.path.split('/'):
        decoded = unquote(part)
        if decoded in ('.', '..') or '/' in decoded or '\\' in decoded:
            raise ValueError('reddit_post_path_required')
    return BASE + quote(parsed.path, safe='/%')


def classify(status, text):
    low = text[:200_000].lower()
    if "js_challenge" in low or "blocked by network security" in low:
        return {"code": "NETWORK_SECURITY_CHALLENGE"}
    if status in (301, 302, 303, 307, 308):
        return {"code": "VISITOR_REDIRECT"}
    if status in (401, 403):
        return {"code": "PLATFORM_BLOCKED"}
    if status == 429:
        return {"code": "RATE_LIMITED"}
    if status != 200:
        return {"code": "UPSTREAM_ERROR"}
    if not low.lstrip().startswith('['):
        if 'captcha' in low or 'verify you are human' in low:
            return {'code': 'PLATFORM_BLOCKED'}
        if 'login' in low or 'log in' in low or 'sign in' in low:
            return {'code': 'LOGIN_REQUIRED'}
    return None


def normalize_comment(row, limit):
    data = row.get("data") if isinstance(row, dict) else None
    if not isinstance(data, dict) or row.get('kind') == 'more' or not data.get('body'):
        return None
    replies = data.get('replies')
    nested = replies.get('data') if isinstance(replies, dict) else None
    children = nested.get('children') if isinstance(nested, dict) else None
    if not isinstance(children, list):
        children = []
    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "parent_id": data.get("parent_id"),
        "link_id": data.get("link_id"),
        "author": data.get("author"),
        "text": data.get("body"),
        "created_utc": data.get("created_utc"),
        "score": data.get("score"),
        "depth": data.get("depth"),
        "replies": [
            item for item in (
                normalize_comment(child, max(0, limit - 1)) for child in children[:limit]
            ) if item
        ],
    }


def post_item(row, url):
    return dict(id=row['id'], title=row.get('title'), text=row.get('selftext'),
                author=row.get('author'), url=url, subreddit=row.get('subreddit'),
                created_utc=row.get('created_utc'), score=row.get('score'),
                num_comments=row.get('num_comments'))


def listing(name, limit, timeout, query=None, sort=None):
    action = 'subreddit' if query is None else 'search'
    sort = sort or SORTS[action][0]
    if sort not in SORTS[action]:
        return [], 'BAD_INPUT'
    if query is None:
        if not re.fullmatch('[a-zA-Z0-9_]{2,21}', name):
            return [], 'BAD_INPUT'
        path = f'/r/{name}/{sort}.json?' + urlencode(dict(limit=limit, raw_json=1))
    else:
        path = '/search.json?' + urlencode(dict(q=query, limit=limit, sort=sort, raw_json=1))
    _, data, err = fetch(BASE, path, timeout)
    if err:
        return [], err
    try:
        rows = data['data']['children']
        if not isinstance(rows, list):
            return [], 'INVALID_RESPONSE'
        items = {}
        for child in rows[:limit]:
            row = child['data']
            link = row['permalink']
            match = POST_PATH.fullmatch(link)
            if not match or not match[1] or (name and match[1].lower() != name.lower()):
                continue
            if not row.get('title') or match[2].lower() != row['id']:
                continue
            items[row['id']] = dict(post_item(row, canonical_url(BASE + link)), kind='post')
        return list(items.values()), 'INVALID_RESPONSE' if rows and not items else None
    except (TypeError, KeyError, AttributeError, ValueError):
        return [], 'INVALID_RESPONSE'


def read_listing(text, url):
    try:
        listings = json.loads(text)
        posts = listings[0]['data']['children']
        replies = listings[1]['data']['children']
        if not isinstance(posts, list) or not isinstance(replies, list):
            raise ValueError
        post = posts[0]['data'] if posts else {}
        if not isinstance(post, dict):
            raise ValueError
    except (TypeError, KeyError, IndexError, ValueError, RecursionError):
        return None, [], {'code': 'INVALID_UPSTREAM_RESPONSE'}
    sub, expected = POST_PATH.fullmatch(urlsplit(url).path).groups()
    if post.get('id') != expected.lower() or (sub and post.get('subreddit') and
            str(post['subreddit']).lower() != sub.lower()):
        return None, [], {'code': 'IDENTITY_MISMATCH'}
    if not post.get('title'):
        return None, [], {'code': 'INVALID_UPSTREAM_RESPONSE'}
    return post_item(post, url), replies, None


def main(argv=None):
    parser = argparse.ArgumentParser()
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument('--url', help='Reddit post URL, redd.it short link, or post id')
    src.add_argument('--post-id')
    src.add_argument('--subreddit')
    src.add_argument('--query')
    parser.add_argument('--sort', help='; '.join(f'{k}: {", ".join(v)}' for k, v in SORTS.items()))
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--reuse-existing", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 100 or not 5 <= args.timeout <= 120:
        parser.error("limit must be 1-100 and timeout 5-120")
    output = Path(args.output_dir).resolve()
    marker = output / "reddit-public-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    action = 'search' if args.query is not None else 'subreddit' if args.subreddit is not None else 'read'
    if args.sort is not None and args.sort not in SORTS[action]:
        parser.error(f'invalid sort for {action}: choose from {", ".join(SORTS[action])}')
    if action != 'read':
        name = (args.subreddit or '').removeprefix('r/')
        if args.query is None and not re.fullmatch('[a-zA-Z0-9_]{2,21}', name):
            parser.error('invalid subreddit')
        if args.query is not None and not args.query.strip():
            parser.error('empty search')
        sort = args.sort or SORTS[action][0]
        data, error = listing(name, args.limit, args.timeout, args.query, sort)
        result = dict(schema=SCHEMA, platform='reddit', action=action, sort=sort,
                      ok=bool(data), rows_returned=len(data), automatic_retries=0,
                      status='ok' if data else ('failed' if error else 'empty'),
                      stop_reason=error or (None if data else 'EMPTY'), items=data, complete=False,
                      access_mode='anonymous', retrieved_at=utc_now())
        output.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps(result, ensure_ascii=False), encoding='utf8')
        print(json.dumps(result))
        return 0 if data else 2
    try:
        if args.post_id is not None and not re.fullmatch(POST_ID, args.post_id.strip()):
            raise ValueError('reddit_post_id_required')
        url = canonical_url(args.post_id or args.url)
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA, "status": "failed", "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    params = {'raw_json': 1, 'limit': args.limit}
    if args.sort:
        params['sort'] = 'confidence' if args.sort == 'best' else args.sort
    api_url = url.rstrip('/') + '.json?' + urlencode(params)
    raw = b""
    status = None
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect)
        with opener.open(Request(api_url, headers=HEADERS), timeout=args.timeout) as response:
            status = response.status
            raw = response.read(6_000_001)
    except HTTPError as exc:
        with exc:
            status = exc.code
            raw = exc.read(6_000_001)
    except (URLError, TimeoutError, OSError) as exc:
        result = {
            "schema": SCHEMA,
            "retrieved_at": utc_now(),
            "status": "failed",
            "url": url,
            "attempted_url": api_url,
            "error": {"code": "UPSTREAM_ERROR", "error_type": type(exc).__name__},
            "automatic_retries": 0,
            "fallback": "public_index_or_host_visible_text",
        }
        marker.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result, ensure_ascii=True))
        return 2
    raw_path = output / "reddit-public-raw.txt"
    raw_path.write_bytes(raw[:6_000_000])
    text = raw.decode("utf-8", "replace")
    problem = classify(status, text)
    item = None
    comments = []
    if not problem and len(raw) > 6_000_000:
        problem = {'code': 'RESPONSE_TOO_LARGE'}
    if not problem:
        item, rows, problem = read_listing(text, url)
        comments = [value for row in rows[:args.limit] if (value := normalize_comment(row, 5))]
    result = {
        "schema": SCHEMA, "platform": "reddit", "action": action, "sort": args.sort,
        "ok": not problem,
        "retrieved_at": utc_now(),
        "status": "ok" if problem is None else "blocked",
        "url": url,
        "attempted_url": api_url,
        "http_status": status,
        "item": item,
        "access_mode": "anonymous", "complete": False,
        "stop_reason": problem['code'] if problem else None,
        "items": ([dict(item, kind='post')] + [dict(c, kind='comment') for c in comments if c.get('id') and c.get('text')]) if item else [],
        "comments": comments,
        "comments_returned": len(comments),
        "error": problem,
        "automatic_retries": 0,
        "cookie_browser": None,
        "tool": {"name": "reddit-public-json", "read_only": True},
        "files": [{
            "relative_path": raw_path.name,
            "bytes": min(len(raw), 6_000_000),
            "sha256": file_sha256(raw_path),
        }],
        "fallback": "public_index_or_host_visible_text",
        "limitations": [
            "Only one JSON listing window is read; a complete reply tree is not claimed.",
            "Network-security challenges, redirects and rate limits stop this route immediately.",
            "No login, client token or challenge-solving attempt is performed.",
        ],
    }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if problem is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
