"""A bounded public window: fixed-site GET, explicit rendering, receipt and field union."""
import argparse
import datetime as dt
import http.client
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit


class Stop(Exception):
    pass


def check(status, text=''):
    if status in (401, 402, 403, 412, 429, 451) or 300 <= status < 400:
        raise Stop({401:'LOGIN_REQUIRED', 402:'PAYWALL', 429:'RATE_LIMITED'}.get(status,'ACCESS_DENIED'))
    if status != 200:
        raise ValueError(f'HTTP_{status}')
    if re.search(r'login_required|login required|sign in to continue|please log in to|登录后查看|登录后搜索|请先登录|登录后可见|仅会员可见|subscribe to continue', text, re.I):
        raise Stop('LOGIN_REQUIRED')
    if re.search(r'captcha|challenge required|access denied|验证后继续|请完成验证|安全验证|too many requests', text, re.I):
        raise Stop('PLATFORM_BLOCKED')


def _request_headers(url):
    chinese = urlsplit(url).hostname == 'www.xiaohongshu.com'
    return {'User-Agent':'AWR-public-reader/1.0', 'Accept':'text/html,application/json',
            'Accept-Language':'zh-CN,zh;q=0.9' if chinese else 'en-US,en;q=0.9'}


def get(url, timeout, render=False):
    if render:
        from research_cloakbrowser import existing_browser
        from playwright.sync_api import sync_playwright
        exe = existing_browser()
        if not exe:
            raise ValueError('NEED_SETUP')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(exe), headless=True, timeout=timeout*1000)
            try:
                page = browser.new_page(service_workers='block')
                def guard(route):
                    req = route.request
                    if req.method not in ('GET','HEAD') or (req.is_navigation_request() and req.url != url):
                        route.abort()
                    else:
                        route.continue_()
                page.route('**/*', guard)
                page.on('dialog', lambda d:d.dismiss())
                response = page.goto(url, wait_until='domcontentloaded',timeout=timeout*1000)
                check(response.status if response else 0)
                page.wait_for_timeout(min(1200,timeout*150))
                if urlsplit(page.url).hostname != urlsplit(url).hostname:
                    raise Stop('ACCESS_DENIED')
                raw = page.content()
            except Stop:
                raise
            except Exception as exc:
                raise Stop('RENDER_UNAVAILABLE') from exc
            finally:
                browser.close()
    else:
        import requests
        deadline = time.monotonic() + timeout
        for attempt in range(2):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            try:
                with requests.Session() as session:
                    session.trust_env = False
                    with session.get(url, headers=_request_headers(url), timeout=remaining,
                                     allow_redirects=False, stream=True) as res:
                        code = res.status_code
                        if 300 <= code < 400:
                            path = urlsplit(res.headers.get('Location','')).path
                            if re.search(r'/(?:login|signin|authwall)(?:/|$)', path, re.I):
                                raise Stop('LOGIN_REQUIRED')
                            raise Stop('REDIRECT_NOT_FOLLOWED')
                        if attempt or code not in (408,500,502,503,504) or 'Retry-After' in res.headers:
                            check(code)
                            data = bytearray()
                            for block in res.iter_content(65536):
                                if time.monotonic() >= deadline:
                                    raise TimeoutError()
                                data.extend(block)
                                if len(data)>4_000_000:
                                    raise ValueError('TOO_LARGE')
                            raw = data.decode('utf-8','replace')
                            break
            except requests.exceptions.SSLError:
                raise
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt:
                    raise
            if deadline - time.monotonic() <= 0.45:
                raise TimeoutError()
            time.sleep(0.35)
    if len(raw)>4_000_000:
        raise ValueError('TOO_LARGE')
    if raw.lstrip().startswith(('{','[')):
        try:
            obj=json.loads(raw)
        except (ValueError,RecursionError):
            raise ValueError('INVALID_RESPONSE') from None
        if isinstance(obj,dict):
            check(200,' '.join(str(obj.get(k,'')) for k in ('message','error','error_type','status')))
            if obj.get('challenge') or obj.get('require_login'):
                raise Stop('PLATFORM_BLOCKED')
        return raw
    from bs4 import BeautifulSoup
    page = BeautifulSoup(raw, 'html.parser')
    title = page.title.get_text(strip=True) if page.title else ''
    for hidden in page.select('script, style, noscript, template'):
        hidden.decompose()
    visible = page.get_text(' ', strip=True)
    check(200, visible[:4000])
    if (page.select_one('input[type=password], form[action*=login], .login-container, .captcha')
            or re.search(r'登录后查看|扫码登录|手机号登录', visible[:1200])
            or re.search(r'^(log in|login|sign in|登录)(?:\s|$)', title, re.I)):
        raise Stop('LOGIN_REQUIRED')
    return raw

def merge(rows):
    combined = {}
    for item in rows:
        key = (item['kind'],str(item['id']))
        result = combined.setdefault(key, {'sources':[], 'field_sources':{}})
        via = item['via']
        if via not in result['sources']:
            result['sources'].append(via)
        for field,value in item.items():
            if field in ('sources','field_sources','alternates') or value in (None,'',[],{}):
                continue
            if field not in result:
                result[field] = value
                result['field_sources'][field] = via
            elif result[field] != value and field not in ('via','scope'):
                result.setdefault('alternates',{}).setdefault(field,[]).append({'via':via,'value':value})
    return list(combined.values())


def timestamp(value):
    from email.utils import parsedate_to_datetime
    try:
        if str(value).isdigit():
            return int(value)/(1000 if int(value)>10**12 else 1)
        try:
            date = dt.datetime.fromisoformat(value)
        except ValueError:
            date = parsedate_to_datetime(value)
        return (date if date.tzinfo else date.replace(tzinfo=dt.timezone.utc)).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return 0


def _saved(path, a, project):
    import hashlib
    if not path.is_file() or path.stat().st_size>8_000_000:
        raise ValueError('INVALID_RECEIPT')
    raw=path.read_bytes()
    data=json.loads(raw)
    if (not isinstance(data,dict) or data.get('status')!='ok' or data.get('boundary')
            or data.get('loginWall') or data.get('securityBlock') or data.get('profile_reused')
            or data.get('access_mode','anonymous')!='anonymous' or data.get('cookies_read')
            or data.get('stop_reason') not in (None,'OK') or data.get('error')):
        raise ValueError('INVALID_RECEIPT')
    stamp=data.get('retrieved_at')
    items=project(a,data)
    if not items:
        raise ValueError('RECEIPT_MISMATCH')
    via='saved:'+data['schema']+':'+hashlib.sha256(raw).hexdigest()[:16]
    return [dict(row,scope='historical',via=via) for row in items],dict(via=via,scope='historical',retrieved_at=stamp,count=len(items),status='ok')


def run(platform, actions, plan, argv=None, *, project=None):
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--action',required=True,choices=actions)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--url', '--post-id')
    group.add_argument('--query')
    group.add_argument('--username','--screen-name','--handle')
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--timeout',type=float,default=25)
    parser.add_argument('--render',action='store_true',help='explicitly render public pages in a fresh browser context')
    parser.add_argument('--source', choices=('union','direct','index','local'),default='union')
    parser.add_argument('--include-receipt',type=Path,action='append',default=[],help='merge an explicit same-object public snapshot; repeat up to 8 times')
    a=parser.parse_args(argv)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    dest=a.output_dir/'result.json'
    if dest.exists():
        parser.error('output_directory_already_consumed')
    if a.limit is None:
        a.limit=20 if a.action in ('thread','comments') else (6 if a.action=='posts' else 5)
    if a.render and (platform=='x' or a.source=='index'):
        parser.error('render not supported for this source')
    if not 0<a.timeout<=180 or not 1<=a.limit<=50:
        parser.error('limit 1..50, timeout (0,180]')
    if bool(a.query) != (a.action=='search') or bool(a.username) != (a.action in ('tweets','profile','posts')) or bool(a.url) != (a.action in ('read','comments','thread')):
        parser.error('wrong action input')
    if a.query is not None and (not a.query.strip() or len(a.query)>500):
        parser.error('bad query')
    if len(a.include_receipt)>8 or (a.source=='local' and not a.include_receipt):
        parser.error('local requires one to eight explicit paths')
    history=[]
    if a.include_receipt:
        try:
            if project is None:
                raise ValueError('unsupported')
            history=[_saved(path,a,project) for path in dict.fromkeys(a.include_receipt)]
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError,OSError):
            parser.error('invalid, unsupported or mismatched public receipt')
    deadline=time.monotonic()+a.timeout
    rows, attempts, reason, boundary = [],[],None,False
    failure_reason = None
    try:
        providers = [p for p in plan(a) if a.source=='union' or (a.source=='direct' and p[1]=='site') or (a.source=='index' and p[1]=='index')]
        if a.source=='local':
            providers=[]
        elif not providers:
            raise ValueError('BAD_INPUT')
        for i,(via,scope,fetch) in enumerate(providers):
            remaining=deadline-time.monotonic()
            if remaining<=0:
                reason='TIMEOUT'
                break
            attempt={'via':via,'scope':scope,'count':0}
            attempts.append(attempt)
            try:
                results=fetch(remaining/(len(providers)-i))
                fresh=[dict(row,via=via,scope=scope) for row in results if row.get('id') and row.get('kind')]
                rows.extend(fresh)
                attempt.update(count=len(fresh),status='ok' if fresh else 'no_public_rows')
                if fresh and not failure_reason:
                    boundary = False
            except Stop as exc:
                if failure_reason is None:
                    failure_reason=str(exc)
                if not boundary:
                    reason=str(exc)
                boundary=boundary or str(exc) not in ('RENDER_UNAVAILABLE',)
                attempt.update(status='blocked' if str(exc) not in ('RENDER_UNAVAILABLE',) else 'failed', reason=str(exc))
                # A gated provider must not cancel the remaining independent
                # index/mirror providers in the union plan.
                continue
            except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,http.client.HTTPException,ImportError) as exc:
                actual=str(exc) if re.fullmatch('HTTP_[0-9]{3}|SEARCH_SHELL|NEED_SETUP|IDENTITY_MISMATCH|INVALID_RESPONSE',str(exc)) else type(exc).__name__
                if failure_reason is None and actual not in ('HTTP_404',):
                    failure_reason=actual
                if not boundary:
                    reason=actual
                attempt.update(status='failed', reason=actual)
    except ValueError:
        reason='BAD_INPUT'
    live_rows=len(rows)
    for historic,attempt in history:
        rows.extend(historic)
        attempts.append(attempt)
    merged=merge(rows)
    scopes={step['via']:step['scope'] for step in attempts}
    for row in merged:
        for field,scope in [('native','site'),('index','index'),('exact','exact'),('mirror','public_mirror')]:
            row[field+'_matches']=sum(scopes.get(via)==scope for via in row['sources'])
    if a.action in ('tweets','posts'):
        merged.sort(key=lambda row:(timestamp(row.get('created_at')), int(row['id']) if str(row['id']).isdigit() else 0),reverse=True)
    items=merged[:1 if a.action=='profile' else a.limit + int(a.action=='thread')]
    native_rows=sum(1 for row in items if row.get('native_matches',0)>0)
    exact_rows=sum(bool(r['exact_matches']) for r in items)
    mirror_rows=sum(bool(r['mirror_matches']) for r in items)
    if live_rows and not boundary and reason!='TIMEOUT' and not failure_reason:
        reason=None
        if not native_rows and a.source=='union':
            reason='EXACT_ONLY' if exact_rows else 'MIRROR_ONLY' if mirror_rows else 'INDEX_ONLY'
    if not items and not reason:
        reason='NO_PUBLIC_ROWS'
    receipt=dict(schema=f'research-{platform}-union-v1',platform=platform,action=a.action,ok=bool(items),
                 status=('partial' if reason else 'ok') if items else ('blocked' if boundary else 'empty' if reason=='NO_PUBLIC_ROWS' else 'failed'),
                 live_rows=live_rows,native_rows=native_rows,exact_rows=exact_rows,mirror_rows=mirror_rows,historical_inputs=len(history),access_mode='anonymous',retrieved_at=dt.datetime.now(dt.timezone.utc).isoformat(),complete=False,evidence=False,
                 stop_reason=reason,boundary=boundary,items=items,attempts=attempts,unique=len(merged),rows_returned=len(items),
                 content_scope='historical_only' if items and not live_rows else 'index_only' if items and all(r['scope']=='index' for r in items) else 'public_window')
    dest.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in receipt.items() if k!='items'}))
    return 0 if items else 2
