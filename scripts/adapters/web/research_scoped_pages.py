"""Anonymous site HTML plus scoped Exa/Jina (Agent Reach 1.6.3 public_web.py, MIT).

Listings are candidates only. Only the explicit --url mode reads a detail page.
"""
import argparse
import datetime
import http.client
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit

import research_web_public as web
import research_public_window as window


def scoped_path(url, domain):
    if not isinstance(url, str) or re.search(r'[\s\x00-\x1f\x7f\\]', url):
        raise ValueError('BAD_INPUT')
    p = urlsplit(url)
    host = p.hostname or ''
    if (p.scheme != 'https' or not (host == domain or host.endswith('.' + domain))
            or p.port not in (None, 443) or p.username is not None):
        raise ValueError('BAD_INPUT')
    return p.path


def text(node, selectors):
    for selector in selectors.split(','):
        match = node.select_one(selector.strip())
        if match:
            value = match.get_text(' ', strip=True) or match.get('content', '').strip()
            if value:
                return value
    return ''


def linked(anchor, base, canonical):
    try:
        return canonical(urljoin(base, anchor['href']))
    except (KeyError, TypeError, ValueError):
        return None


def _check_boundary(title, body):
    # Apply the same platform-specific signals to site HTML and reader responses.
    opening = (title + ' ' + body[:2400]).strip()
    window.check(200, opening)
    if (re.search(r'log in to (?:facebook|continue|see)|sign in to (?:linkedin|view)|'
                  r'you must log in|log into facebook|登录(?:或注册|以查看|后才能)|请登录|登录领英', opening, re.I)
            or re.match(r'^(?:login|log in|sign in|登录)(?:\s|$|[-|：:])', title, re.I)
            or re.fullmatch(r'login|log in|sign in|登录', opening, re.I)):
        raise window.Stop('LOGIN_REQUIRED')
    if re.search(r'安全检测|环境(?:存在)?异常|请完成安全|访问受限|拒绝访问|验证码|'
                 r'verify you are human|just a moment|security check|^forbidden\b', opening, re.I):
        raise window.Stop('PLATFORM_BLOCKED')
    if re.search(r'请求过于频繁|访问过于频繁|rate limit exceeded', opening, re.I):
        raise window.Stop('RATE_LIMITED')
    if re.search(r'付费阅读|订阅后阅读|subscribe to read', opening, re.I):
        raise window.Stop('PAYWALL')


def _page(raw):
    from bs4 import BeautifulSoup
    page = BeautifulSoup(raw, 'html.parser')
    _check_boundary(text(page, 'title'), page.get_text(' ', strip=True))
    return page


def _reader(url, timeout):
    row = web.read(url, timeout)
    _check_boundary(row.get('title') or '', row.get('text') or '')
    return [row]


def _job_nodes(data):
    if isinstance(data, list):
        for node in data:
            yield from _job_nodes(node)
    elif isinstance(data, dict):
        types = data.get('@type')
        if types == 'JobPosting' or isinstance(types, list) and 'JobPosting' in types:
            yield data
        for key in ('@graph', 'mainEntity'):
            if key in data:
                yield from _job_nodes(data[key])


def _label(value):
    if isinstance(value, list):
        return ', '.join(filter(None, map(_label, value)))
    if isinstance(value, dict):
        return _label(value.get('name'))
    return str(value).strip() if isinstance(value, (str, int, float)) else ''


def _address(place):
    if not isinstance(place, dict):
        return _label(place)
    address = place.get('address', place)
    if not isinstance(address, dict):
        return _label(address)
    parts = (_label(address.get(k)) for k in ('addressLocality', 'addressRegion', 'addressCountry'))
    return ', '.join(dict.fromkeys(filter(None, parts))) or _label(place)


def _salary(base):
    if not isinstance(base, dict):
        return _label(base)
    amount = base.get('value', base)
    if isinstance(amount, dict):
        low, high = (_label(amount.get(k)) for k in ('minValue', 'maxValue'))
        value = f'{low}–{high}' if low and high else _label(amount.get('value'))
        unit = _label(amount.get('unitText'))
    else:
        value, unit = _label(amount), ''
    return ' '.join(filter(None, (_label(base.get('currency')), value, unit))) if value else ''


def job_fields(page, url, canonical):
    """Read the requested JobPosting only, never a recommended job's LD+JSON."""
    from bs4 import BeautifulSoup
    matches, unbound = [], []
    for script in page.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.string or '')
        except (ValueError, RecursionError):
            continue
        for job in _job_nodes(data):
            if re.search(r'[\ud800-\udfff]', json.dumps(job, ensure_ascii=False)):
                continue
            if not job.get('url'):
                unbound.append(job)
            elif linked({'href': job['url']}, url, canonical) == url:
                matches.append(job)
    if not matches and len(unbound) != 1:
        return {}
    job = (matches or unbound)[0]
    places = job.get('jobLocation') or job.get('applicantLocationRequirements')
    locations = places if isinstance(places, list) else [places]
    description = BeautifulSoup(_label(job.get('description')), 'html.parser').get_text(' ', strip=True)
    return dict(title=_label(job.get('title')), company=_label(job.get('hiringOrganization')),
                location='; '.join(filter(None, map(_address, locations))), description=description,
                salary=_salary(job.get('baseSalary')), employment_type=_label(job.get('employmentType')),
                published_at=_label(job.get('datePosted')), valid_through=_label(job.get('validThrough')),
                experience=_label(job.get('experienceRequirements')), education=_label(job.get('educationRequirements')))


def _direct(url, timeout, canonical, listing, detail, search):
    page = _page(window.get(url, timeout))
    if search:
        return list(listing(page, url))
    for tag in page.select('link[rel~=canonical][href],meta[property="og:url"][content]'):
        target = tag.get('href') or tag.get('content')
        if target and linked({'href': target}, url, canonical) != url:
            raise ValueError('IDENTITY_MISMATCH')
    row = detail(page, url)
    if not row.get('text') or row['text'] == row.get('title'):
        return []
    return [dict(row, url=url)]


def _rows(results, canonical, target, kind, via, scope):
    for row in results:
        try:
            url = canonical(row['url'])
        except (KeyError, TypeError, ValueError):
            if target:
                raise ValueError('IDENTITY_MISMATCH') from None
            continue
        if target and url != target:
            raise ValueError('IDENTITY_MISMATCH')
        if not target and not row.get('title'):
            continue
        yield dict(row, id=url, url=url, kind=kind if target else 'search_hit',
                   via=via, scope=scope, access_mode='anonymous')


def run(platform, scope, canonical, kind, argv=None, *, search_url, listing, detail):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--query')
    mode.add_argument('--url')
    parser.add_argument('--location', '--city', default='')
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--source', choices=('union', 'direct', 'index'), default='union',
                        help='site HTML, Exa search/Jina read, or both (default)')
    a = parser.parse_args(argv)
    out = Path(a.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    marker = out / 'result.json'
    if marker.exists():
        parser.error('output_directory_already_consumed')
    items, attempts = [], []
    reason, boundary = None, False
    search = a.query is not None
    deadline = time.monotonic() + a.timeout
    try:
        if not 1 <= a.limit <= 40 or not 1 <= a.timeout <= 600:
            raise ValueError('BAD_INPUT')
        if search:
            query, location = a.query.strip(), a.location.strip()
            if not query or len(query) + len(location) > 8000:
                raise ValueError('BAD_INPUT')
            url = search_url(query, location)
            keywords = ' '.join(filter(None, (query, location)))
            secondary = ('exa_public_index', 'index', lambda t: web.search(f'({keywords}) (site:{scope})', a.limit, t))
        else:
            url = canonical(a.url)
            secondary = ('jina_reader', 'reader', lambda t: _reader(url, t))
        direct = (platform + '_html', 'site', lambda t: _direct(url, t, canonical, listing, detail, search))
        providers = {'union': [direct, secondary], 'direct': [direct], 'index': [secondary]}[a.source]
        for index, (via, source_scope, fetch) in enumerate(providers):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                reason = 'TIMEOUT'
                break
            attempt = dict(via=via, scope=source_scope, count=0)
            attempts.append(attempt)
            try:
                results = fetch(remaining / (len(providers) - index))
                fresh = list(_rows(results, canonical, None if search else url, kind, via, source_scope))
                items.extend(fresh)
                attempt.update(status='ok' if fresh else 'no_public_rows', count=len(fresh))
                if fresh:
                    boundary = False
                continue
            except window.Stop as exc:
                reason, boundary = str(exc), True
            except web.WebError as exc:
                reason = exc.reason.upper().replace('-', '_')
                boundary = exc.boundary or exc.http_status == 412
            except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError,
                    ImportError, http.client.HTTPException) as exc:
                reason = str(exc) if re.fullmatch(r'HTTP_\d{3}|IDENTITY_MISMATCH|TOO_LARGE', str(exc)) else type(exc).__name__
                boundary = reason in ('HTTP_404', 'HTTP_407', 'HTTP_410')
            attempt.update(status='blocked' if boundary else 'failed', reason=reason)
            # Keep walking the union providers: a site login/captcha wall
            # should fall through to the public index or Jina reader.
    except ValueError:
        reason = 'BAD_INPUT'
    merged = window.merge(items)
    rows = merged[:a.limit]
    if rows and not boundary and reason != 'TIMEOUT':
        reason = None
    native = sum(r['scope'] == 'site' for r in rows)
    listing_scope = 'no_rows' if not rows else 'index_only' if not native else 'mixed_listing' if native < len(rows) else 'site_listing'
    receipt = dict(schema=f'research-{platform}-public-v1', platform=platform, ok=bool(rows),
                   action='search' if search else ('profile' if kind == 'profile' else 'read'),
                   status=('partial' if reason else 'ok') if rows else ('blocked' if boundary else 'failed' if reason else 'empty'),
                   stop_reason=reason or (None if rows else 'EMPTY'), boundary=boundary, attempts=attempts,
                   unique=len(merged), rows_returned=len(rows), complete=False, access_mode='anonymous', evidence=False,
                   retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   native_rows=native, content_scope=listing_scope if search else 'page_text', items=rows)
    marker.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'items'}))
    return 0 if rows else 2
