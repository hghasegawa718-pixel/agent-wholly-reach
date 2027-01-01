"""Bounded anonymous JSON requests to fixed platform APIs. No redirects or cookie jar."""
import http.client
import json
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.parse import urlsplit


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(base, path, timeout, cap=1024 * 1024):
    if not path.startswith('/') or path.startswith('//') or '..' in urlsplit(path).path.split('/'):
        return None, None, 'BAD_INPUT'
    request = Request(base + path, headers={'User-Agent': 'AWR-public-reader/1.0', 'Accept': 'application/json'})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(cap + 1)
        if len(raw) > cap:
            return 200, None, 'RESPONSE_TOO_LARGE'
        return 200, json.loads(raw.decode('utf-8')), None
    except HTTPError as exc:
        exc.close()
        if exc.code >= 500 and exc.headers and 'Retry-After' in exc.headers:
            return exc.code, None, 'RETRY_LATER'
        return exc.code, None, {401: 'LOGIN_REQUIRED', 403: 'ACCESS_DENIED', 404: 'NOT_FOUND',
                                410: 'NOT_FOUND', 429: 'RATE_LIMITED'}.get(exc.code, f'HTTP_{exc.code}')
    except (ValueError, RecursionError):
        return 200, None, 'INVALID_RESPONSE'
    except (OSError, EOFError, http.client.HTTPException) as exc:
        reason = getattr(exc, 'reason', exc)
        return None, None, type(reason).__name__ if isinstance(reason, BaseException) else type(exc).__name__
