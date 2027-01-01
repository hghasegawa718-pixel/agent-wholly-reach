"""Anonymous public web discovery (Exa MCP) or page text (Jina Reader).

The caller must scope index results to its own platform. Neither action proves
completeness. Never send private queries or links to these public services.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
import math
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import quote, unquote, urlsplit, urlunsplit

_RUNTIME = str(Path(__file__).resolve().parents[2] / 'runtime')
if _RUNTIME not in sys.path:
    sys.path.insert(0, _RUNTIME)
import research_jina_reader as jina  # noqa: E402

_EXA = 'https://mcp.exa.ai/mcp'
_MAX_BYTES = 4_000_000
_BOUNDARIES = {'http-401', 'http-403', 'http-429', 'access-denied', 'login-required',
               'captcha', 'paywall', 'rate-limited', 'not-found', 'redirect-refused'}


class WebError(RuntimeError):
    """Stable, non-sensitive failure for callers; never echo the provider body."""

    def __init__(self, reason: str, http_status: int | None = None):
        super().__init__(reason)
        self.reason = reason
        self.http_status = http_status
        self.boundary = reason in _BOUNDARIES


def _http_error(status: int) -> WebError:
    if 300 <= status < 400:
        return WebError('redirect-refused', status)
    reason = {402: 'paywall', 404: 'not-found', 410: 'not-found', 407: 'access-denied',
              451: 'access-denied'}.get(status, f'http-{status}')
    return WebError(reason, status)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _opener(_proxy=None):
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def _public_url(value: str) -> str:
    """Only domain-based public HTTP(S) URLs, without credentials or fragments.

    No local lookup or contact with discovered hosts: only fixed providers are
    contacted. This syntactic check is not a DNS or reachability guarantee.
    """
    if (not isinstance(value, str) or not value or len(value) > 8192
            or re.search(r'[\s\x00-\x1f\x7f\\]|%(?![\da-fA-F]{2})', value)):
        raise WebError('invalid-url')
    try:
        p = urlsplit(value)
        host = (p.hostname or '').encode('idna').decode('ascii').lower().removesuffix('.')
        port = p.port
        target = unquote(p.path + '?' + p.query, errors='strict')
    except ValueError:
        raise WebError('invalid-url') from None
    labels = host.split('.')
    if (p.scheme not in ('http', 'https') or '@' in p.netloc or '[' in p.netloc or p.netloc.endswith(':')
            or port not in (None, 443 if p.scheme == 'https' else 80)
            or len(host) > 253 or len(labels) < 2
            or host.endswith(('.local', '.localhost', '.internal', '.localdomain', '.lan',
                              '.home', '.corp', '.intranet', '.arpa', '.onion', '.invalid', '.test'))
            or not re.fullmatch(r'[a-z]{2,63}|xn--[a-z0-9-]+', labels[-1])
            or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', s) for s in labels)
            or re.search(r'[\x00-\x1f\x7f\\]', target)):
        raise WebError('invalid-url')
    for field in re.split(r'[?&;]', target)[1:]:
        name = field.partition('=')[0].lower()
        if '%' in name or re.search(r'(?:token|apikey|accesskey(?:id)?|privatekey|secret(?:key)?|password|passwd|'
                                    r'credentials?|signature|authorization|cookie|sessionid|sessionkey|authticket|authkey)$'
                                    r'|^(?:auth|key|sig|pwd|pass|session|sid|jwt|oauth|code|ticket|hmac)$',
                                    re.sub('[^a-z0-9]', '', name)):
            raise WebError('invalid-url')
    safe = "/%:@!$&'()*+,;=-._~"
    return urlunsplit((p.scheme, host, quote(p.path or '/', safe=safe), quote(p.query, safe=safe + '?'), ''))


def _item(kind: str, url: str, title: str, text: str, **extra) -> dict:
    digest = hashlib.sha256(url.encode()).hexdigest()[:24]
    return {'id': f'{kind}:{digest}', 'kind': kind, 'url': url, 'title': title,
            'text': text, 'access_mode': 'anonymous', **extra}


def _provider_error(message: str, code=None) -> WebError:
    if str(code) in {'401', '402', '403', '429'}:
        return _http_error(int(code))
    if re.search(r'\b429\b|rate[ _-]?limit|too many requests|\bquota\b|(?:usage|request|daily|monthly|free)[ _-]limit'
                 r'|(?:credits?|balance).{0,40}(?:exhaust|deplet|insufficient|exceed|reach)'
                 r'|(?:out of|insufficient|exhausted).{0,20}credits?', message, re.I):
        return WebError('rate-limited')
    if re.search(r'captcha|human verification', message, re.I):
        return WebError('captcha')
    if re.search(r'\b40[13]\b|forbidden|unauthorized|access denied|authentication required|api key required', message, re.I):
        return WebError('access-denied')
    return WebError('bad-input' if str(code) == '-32602' else 'upstream-error')


def _exa_text(raw: bytes) -> str:
    try:
        data = raw.decode('utf-8-sig')
        frames = [s[5:].strip() for s in data.splitlines() if s.startswith('data:')]
        msg = next(json.loads(s) for s in reversed(frames or [data]) if s and s != '[DONE]')
    except (ValueError, StopIteration, RecursionError):
        raise WebError('invalid-response') from None
    if not isinstance(msg, dict):
        raise WebError('invalid-response')
    if 'error' in msg:
        error = msg['error']
        raise _provider_error(str(error), error.get('code') if isinstance(error, dict) else None)
    result = msg.get('result')
    if not isinstance(result, dict) or not isinstance(result.get('content'), list):
        raise WebError('invalid-response')
    text = '\n'.join(c['text'] for c in result['content'] if isinstance(c, dict)
                     and c.get('type') == 'text' and isinstance(c.get('text'), str))
    if result.get('isError'):
        raise _provider_error(text)
    if re.search(r'[\ud800-\udfff]', text):
        raise WebError('invalid-response')
    return text


def _search_items(text: str, limit: int) -> list[dict]:
    items = {}
    for block in re.split(r'(?m)(?=^Title:)', text.strip()):
        if not block.startswith('Title:'):
            continue
        fields = {}
        lines = block.splitlines()
        i = 0
        while i < len(lines):
            pair = re.fullmatch(r'(Title|URL|Published(?: Date)?|Author):\s*(.*)', lines[i])
            if not pair:
                break
            value = pair[2].strip()
            fields[pair[1]] = '' if value == 'N/A' else value
            i += 1
        try:
            url = _public_url(fields.get('URL', ''))
        except WebError:
            continue
        snippet = '\n'.join(s for s in lines[i:] if s.strip() not in ('Highlights:', 'Text:')).strip()
        if not fields['Title'] and not snippet:
            continue
        items.setdefault(url, _item('search_result', url, fields['Title'], snippet,
                                    author=fields.get('Author', ''),
                                    published_at=fields.get('Published') or fields.get('Published Date', '')))
        if len(items) == limit:
            break
    if not items:
        if not re.search(r'(?m)^Title:', text):
            raise _provider_error(text[:4096])
        raise WebError('no-usable-results')
    return list(items.values())


def search(query: str, limit: int = 5, timeout: float = 20) -> list[dict]:
    """Return at most limit public index hits, or raise WebError. No retries."""
    if (not isinstance(query, str) or not query.strip() or len(query) > 8192
            or type(limit) is not int or not 1 <= limit <= 100 or not math.isfinite(timeout) or timeout <= 0):
        raise WebError('bad-input')
    args = {'query': query, 'objective': query, 'numResults': limit}
    rpc = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
           'params': {'name': 'web_search_exa', 'arguments': args}}
    request = urllib.request.Request(_EXA, data=json.dumps(rpc).encode(), headers={
        'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json'})
    try:
        with _opener().open(request, timeout=timeout) as response:
            if response.status != 200:
                raise _http_error(response.status)
            raw = response.read(_MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        exc.close()
        raise _http_error(exc.code) from None
    except (OSError, http.client.HTTPException, OverflowError):
        raise WebError('transport-error') from None
    if len(raw) > _MAX_BYTES:
        raise WebError('response-too-large')
    return _search_items(_exa_text(raw), limit)


def _check_page(url: str, title: str, text: str, header: str) -> None:
    warning = re.search(r'(?im)^Warning: Target URL returned error (\d{3})\b', header)
    if warning:
        raise _http_error(int(warning[1]))
    first = re.sub(r'^#{1,6}\s*', '', text[:4096]).strip()
    opening = first.partition('\n')[0].strip()
    host = urlsplit(url).hostname
    if (host in ('reddit.com', 'redd.it') or host.endswith(('.reddit.com', '.redd.it'))) and re.match(
            r"you['’]ve been blocked by network security\.\s+to continue,\s+log in to your reddit account or use your developer token\b"
            r'|whoa there, pardner!\s+your request has been blocked due to a network policy\.', first, re.I):
        raise WebError('access-denied')
    if re.search(r'(?im)^Warning:.*(?:requiring captcha|requires a captcha)', header):
        raise WebError('captcha')
    for reason, pattern in (
        ('captcha', r'just a moment|(?:performing )?security verification|prove your humanity|verify you are human|captcha|安全验证|验证码'),
        ('access-denied', r'access denied|forbidden|attention required! \| cloudflare|拒绝访问|访问受限'),
        ('login-required', r'(?:please )?(?:log\s*in|sign\s*in)(?: to continue)?|join (?:now|linkedin)|(?:请)?(?:登录|登入)(?:后继续|以继续)?|注册'),
        ('paywall', r'subscribe to (?:continue|read)|付费阅读|订阅后阅读'),
        ('rate-limited', r'too many requests|rate limit exceeded|请求过于频繁'),
    ):
        if re.fullmatch(rf'(?:{pattern})[.!。！…]*(?:\s*[-|·:].*)?', title, re.I):
            raise WebError(reason)
        if reason == 'login-required':
            # A login link above a real article is not by itself a login wall.
            lines = [s.strip() for s in first.splitlines() if s.strip()]
            if lines and all(re.fullmatch(rf'(?:{pattern})[.!。！…]*', s, re.I) for s in lines):
                raise WebError(reason)
        elif re.fullmatch(rf'(?:{pattern})[.!。！…]*', opening, re.I):
            raise WebError(reason)
    if not text or (len(text) < 80 and text.casefold() == title.casefold()):
        raise WebError('insufficient-content')


def read(url: str, timeout: float = 20) -> dict:
    """Return one public page text item, or raise WebError (including on walls)."""
    url = _public_url(url)
    if not math.isfinite(timeout) or timeout <= 0:
        raise WebError('bad-input')
    # The shared reader changes mirror only for transport failures, never HTTP refusals.
    response = jina.fetch_reader(url, None, timeout, opener_factory=_opener, max_bytes=_MAX_BYTES)
    status = response.get('http_status')
    if status is not None and status != 200:
        raise _http_error(status)
    if response.get('status') != 'ok':
        raise WebError('transport-error')
    header, marker, body = response['text'].partition('Markdown Content:')
    title = re.search(r'(?m)^Title:[ \t]*(.*)$', header)
    published = re.search(r'(?m)^Published Time:[ \t]*(.*)$', header)
    title = title[1].strip() if title else ''
    text = body.strip() if marker else ('' if re.search(r'(?m)^(?:Title|URL Source|Warning):', header) else header.strip())
    _check_page(url, title, text, header)
    if response.get('truncated'):
        raise WebError('response-too-large')
    return _item('page_text', url, title, text, published_at=published[1].strip() if published else '',
                 reader=response.get('reader'))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--url')
    source.add_argument('--query')
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--limit', type=int, default=5)
    args = parser.parse_args(argv)
    searching = args.query is not None
    result = {'schema': 'research-web-public-v1', 'action': 'search' if searching else 'read',
              'provider': 'exa' if searching else 'jina', 'access_mode': 'anonymous', 'complete': False}
    try:
        items = search(args.query, args.limit, args.timeout) if searching else [read(args.url, args.timeout)]
        result.update(status='ok', stop_reason='OK', boundary=False, items=items)
    except WebError as exc:
        result.update(status='blocked' if exc.boundary else 'error', stop_reason=exc.reason,
                      boundary=exc.boundary, http_status=exc.http_status, items=[])
    result.update(ok=bool(result['items']), rows_returned=len(result['items']), evidence=False,
                  retrieved_at=datetime.now(timezone.utc).isoformat(),
                  content_scope='index_only' if searching else 'page_text')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'items'}))
    return 0 if result['items'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
