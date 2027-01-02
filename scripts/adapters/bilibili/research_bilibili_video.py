"""Anonymous Bilibili video descriptions, first-page popular videos and one subtitle track.

Public API mapping adapted from Agent Reach 1.6.3 channels/bilibili.py (MIT).
No account-dependent backend. A missing public track does not establish absence.
"""
import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'runtime'))
from research_public_json import NoRedirect, fetch

API = 'https://api.bilibili.com'
VIDEO = 'https://www.bilibili.com/video/'
BV = r'BV[0-9A-Za-z]{10}'
ID = rf'(?:{BV}|av[1-9][0-9]{{0,18}})'
SUB_HOSTS = {'aisubtitle.hdslb.com', 'subtitle.bilibili.com', 'i0.hdslb.com',
             'i1.hdslb.com', 'i2.hdslb.com'}


class Stop(Exception):
    """A fixed diagnostic, never a raw server message or caption URL."""


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise Stop('TIMEOUT')
    return seconds


def target(value, deadline, allow_short=True):
    if re.fullmatch(ID, value):
        return value, 1
    if re.search(r'[\x00-\x20\\]', value):
        raise Stop('BAD_INPUT')
    try:
        p = urlsplit(value)
        if p.scheme != 'https' or p.username is not None or p.port not in (443, None):
            raise Stop('BAD_INPUT')
    except ValueError:
        raise Stop('BAD_INPUT') from None
    if allow_short and p.hostname == 'b23.tv' and re.fullmatch('/[0-9A-Za-z_-]{1,64}/?', p.path):
        # Inspect one Location without visiting it. Rebuild the API URL from the ID only.
        req = Request('https://b23.tv' + p.path, method='HEAD')
        try:
            with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=remaining(deadline)):
                raise Stop('INVALID_RESPONSE')
        except HTTPError as exc:
            with exc:
                if exc.code not in (301, 302, 303, 307, 308):
                    raise Stop({401: 'LOGIN_REQUIRED', 403: 'ACCESS_DENIED', 412: 'PLATFORM_BLOCKED',
                                429: 'RATE_LIMITED'}.get(exc.code, f'HTTP_{exc.code}'))
                return target(exc.headers.get('Location', ''), deadline, False)
    match = re.fullmatch(rf'/video/({ID})/?', p.path)
    pages = parse_qs(p.query, keep_blank_values=True).get('p', ['1'])
    if (p.hostname not in {'www.bilibili.com', 'bilibili.com', 'm.bilibili.com'} or not match
            or len(pages) != 1 or not re.fullmatch('[1-9][0-9]{0,4}', pages[0])):
        raise Stop('BAD_INPUT')
    return match[1], int(pages[0])


def get_json(base, path, deadline):
    status, body, err = fetch(base, path, remaining(deadline), cap=4_000_000)
    if status == 412 or (status and 300 <= status < 400):
        raise Stop('PLATFORM_BLOCKED')
    if err:
        raise Stop('TIMEOUT' if err == 'TimeoutError' else err)
    if not isinstance(body, dict):
        raise Stop('INVALID_RESPONSE')
    if base != API:
        return body
    code = body.get('code')
    data = body.get('data')
    if code != 0:
        raise Stop({-101: 'LOGIN_REQUIRED', -403: 'ACCESS_DENIED', -404: 'NOT_FOUND',
                    -352: 'PLATFORM_BLOCKED', -412: 'PLATFORM_BLOCKED', -509: 'RATE_LIMITED',
                    -799: 'RATE_LIMITED', 62002: 'NOT_FOUND', 62004: 'ACCESS_DENIED'}
                   .get(code, 'UPSTREAM_ERROR'))
    if not isinstance(data, dict):
        raise Stop('INVALID_RESPONSE')
    if data.get('v_voucher') or data.get('gaia_vtoken'):
        raise Stop('PLATFORM_BLOCKED')
    if data.get('need_login') or data.get('need_login_subtitle'):
        raise Stop('LOGIN_REQUIRED')
    return data


def video(row):
    bvid = row.get('bvid') or ''
    if not re.fullmatch(BV, bvid) or not isinstance(row.get('title'), str) or not row['title'].strip():
        raise Stop('INVALID_RESPONSE')
    stat = row.get('stat') or {}
    return dict(id=bvid, kind='video', url=VIDEO + bvid, title=row['title'],
                text=row.get('desc') or '', author=(row.get('owner') or {}).get('name'),
                aid=row.get('aid'), cid=row.get('cid'), duration=row.get('duration'),
                published_at=row.get('pubdate'), category=row.get('tname'),
                stat={k: stat[k] for k in ('view', 'like', 'reply', 'danmaku', 'favorite', 'coin', 'share') if k in stat})


def subtitle(item, data, page, langs, deadline):
    # A view response can already expose a public track for part 1. Otherwise
    # request the part's player metadata exactly once, without a signed request.
    tracks = (data.get('subtitle') or {}).get('list') if page == 1 else None
    if not tracks:
        cid = item['cid']
        if not re.fullmatch('[1-9][0-9]{0,18}', str(cid)):
            raise Stop('SUBTITLE_UNAVAILABLE')
        path = '/x/player/v2?' + urlencode(dict(bvid=item['id'], cid=cid))
        player = get_json(API, path, deadline)
        if str(player.get('cid', cid)) != str(cid) or player.get('bvid', item['id']) != item['id']:
            raise Stop('IDENTITY_MISMATCH')
        tracks = (player.get('subtitle') or {}).get('subtitles')
    choices = [t for t in tracks or [] if isinstance(t, dict) and t.get('subtitle_url')]
    if langs:
        choices = [t for lang in langs for t in choices if (t.get('lan') or '').lower() == lang]
    if not choices:
        raise Stop('SUBTITLE_UNAVAILABLE')
    item['tracks_available'] = [t.get('lan') for t in tracks if isinstance(t,dict) and t.get('lan')]
    track = choices[0]
    url = track['subtitle_url']
    p = urlsplit('https:' + url if url.startswith('//') else url)
    if (p.scheme != 'https' or p.netloc not in SUB_HOSTS or p.fragment
            or not p.path.startswith('/') or re.search(r'[\x00-\x20\\]', url)):
        raise Stop('INVALID_SUBTITLE_URL')
    payload = get_json('https://' + p.netloc, p.path + ('?' + p.query if p.query else ''), deadline)
    text = '\n'.join(r['content'].strip() for r in payload.get('body') or []
                     if isinstance(r, dict) and isinstance(r.get('content'), str) and r['content'].strip())
    if not text:
        raise Stop('SUBTITLE_UNAVAILABLE')
    segments = []
    for row in payload.get('body') or []:
        if not isinstance(row,dict) or not isinstance(row.get('content'),str) or not row['content'].strip():
            continue
        start, end = row.get('from'), row.get('to')
        if type(start) not in (int,float) or type(end) not in (int,float) or not 0<=start<=end<10**8:
            continue
        suffix = '&' if '?' in item['url'] else '?'
        segments.append(dict(start_seconds=start,end_seconds=end,text=row['content'].strip(),
                             locator_url=item['url']+suffix+'t='+str(int(start))))
    item['segments'] = segments
    item.update(id=f"bilibili-subtitle:{item['id']}:{item['cid']}", kind='document', text=text,
                language_code=track.get('lan'), automatic=bool(track.get('ai_type') or
                                                              str(track.get('lan')).startswith('ai-')))
    return item


def collect(args):
    if not 0 < args.timeout <= 600 or not 1 <= args.limit <= 50:
        raise Stop('BAD_INPUT')
    deadline = time.monotonic() + args.timeout
    if args.action == 'search':
        from html import unescape
        if args.url or not args.query.strip() or len(args.query)>500:
            raise Stop('BAD_INPUT')
        # The unsigned search/type endpoint is 412-prone. Delegate keyword search
        # to the WBI-signed adapter with anonymous buvid cookies and all/v2 fallback.
        import tempfile, subprocess
        script = Path(__file__).with_name('research_bilibili_wbi_search.py')
        with tempfile.TemporaryDirectory(prefix='bili-wbi-') as td:
            proc = subprocess.run(
                [sys.executable, '-B', str(script), '--query', args.query.strip(),
                 '--output-dir', td, '--pages', '1', '--page-size', str(min(max(args.limit, 1), 50)),
                 '--orders', 'pubdate', '--timeout', str(min(max(int(args.timeout), 5), 120))],
                capture_output=True, text=True, encoding='utf-8', errors='replace',
                timeout=max(10, args.timeout + 15))
            receipt = Path(td) / 'bilibili-wbi-search-result.json'
            payload = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
        rows = {}
        for hit in payload.get('videos') or []:
            bv = hit.get('bvid') or ''
            title = hit.get('title') or ''
            if re.fullmatch(BV, bv) and title:
                rows.setdefault(bv, dict(id=bv, kind='video', title=title, url=VIDEO+bv,
                    via='bilibili_wbi_search', text=hit.get('description') or '',
                    author=hit.get('author'), author_id=hit.get('mid'),
                    view_count=hit.get('play'), likes=hit.get('likes'),
                    published_at=hit.get('published_at'), duration=hit.get('duration'),
                    comments=hit.get('danmaku')))
        if not rows:
            # Native WBI endpoint can answer a v_voucher/anti-bot challenge for
            # specific queries or bursty exits. Keep the native attempt recorded
            # and fall back to the public web index for bilibili.com/video links.
            try:
                import requests as _rq, urllib.parse as _up
                q = 'site:bilibili.com/video ' + args.query.strip()
                resp = _rq.get('https://search.yahoo.com/search?' + _up.urlencode({'p': q}),
                               timeout=min(max(int(args.timeout), 5), 40), headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/146.0 Safari/537.36',
                    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'})
                decoded = _up.unquote(resp.text or '')
                seen = set()
                for m in re.finditer(r'BV[0-9A-Za-z]{10}', decoded):
                    bv = m.group(0)
                    if bv in seen: continue
                    seen.add(bv)
                    rows[bv] = dict(id=bv, kind='video', title=bv, url=VIDEO + bv,
                                    via='yahoo_public_index', text='', author=None,
                                    source='yahoo_public_index')
                    if len(rows) >= args.limit: break
            except Exception:
                pass
        if not rows:
            reason = payload.get('stop_reason')
            raise Stop('PLATFORM_BLOCKED' if reason == 'anti_bot_voucher' else
                       ('UPSTREAM_ERROR' if proc.returncode else 'NO_RESULTS'))
        return list(rows.values())[:args.limit]
    if getattr(args,'query',''):
        raise Stop('BAD_INPUT')
    if args.action == 'hot':
        if args.url:
            raise Stop('BAD_INPUT')
        data = get_json(API, f'/x/web-interface/popular?ps={args.limit}&pn=1', deadline)
        if not isinstance(data.get('list'), list):
            raise Stop('INVALID_RESPONSE')
        items = {}
        for row in data['list']:
            if isinstance(row, dict) and re.fullmatch(BV, row.get('bvid') or '') and row.get('title'):
                items.setdefault(row['bvid'], video(row))
            if len(items) >= args.limit:
                break
        return list(items.values())
    vid, page = target(args.url.strip(), deadline)
    key = 'bvid' if vid.startswith('BV') else 'aid'
    value = vid if key == 'bvid' else vid[2:]
    data = get_json(API, '/x/web-interface/view?' + urlencode({key: value}), deadline)
    if str(data.get(key)) != value:
        raise Stop('IDENTITY_MISMATCH')
    item = video(data)
    parts = data.get('pages') or []
    if page != 1 or parts:
        part = next((p for p in parts if p.get('page') == page), None)
        if not part:
            raise Stop('PART_UNAVAILABLE')
        item.update(cid=part.get('cid'), part=part.get('part'), page=page)
        if page != 1:
            item['url'] += f'?p={page}'
    if args.action == 'subtitle':
        if (data.get('rights') or {}).get('pay') or data.get('is_upower_exclusive'):
            raise Stop('ACCESS_DENIED')
        langs = [x.strip().lower() for x in args.lang.split(',') if x.strip()]
        item = subtitle(item, data, page, langs, deadline)
    return [item]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--action', choices=('read', 'hot', 'subtitle', 'search'), default='read')
    parser.add_argument('--query', default='')
    parser.add_argument('--url', default='')
    parser.add_argument('--lang', default='')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    items, error = [], None
    try:
        items = collect(args)
    except Stop as exc:
        error = str(exc)
    except TimeoutError:
        error = 'TIMEOUT'
    except (OSError, EOFError):
        error = 'NETWORK_ERROR'
    except (AttributeError, TypeError, ValueError, KeyError, RecursionError):
        error = 'INVALID_RESPONSE'
    receipt = dict(schema='research-bilibili-video-v1', platform='bilibili', action=args.action,
                   access_mode='anonymous', retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   ok=bool(items), status='ok' if items else ('failed' if error else 'empty'),
                   complete=False, rows_returned=len(items), items=items, stop_reason=error or (None if items else 'EMPTY'))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name in ('result.json', 'run-summary.json'):
        (args.output_dir / name).write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'items'}))
    return 0 if items else 2


if __name__ == '__main__':
    raise SystemExit(main())
