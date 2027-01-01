"""Public Instagram account search, profile and dated post window. Index leads stay separate."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from bs4 import BeautifulSoup

sys.path[:0]=[str(Path(__file__).parent),str(Path(__file__).resolve().parents[2]/'runtime')]
import research_public_window as window
from research_instagram_search import parse_results, RESERVED
from research_instagram_profile import project_profile

BASE='https://www.instagram.com'


def handle(name):
    name=name.lower().lstrip('@')
    if (not re.fullmatch(r'[a-z0-9_][a-z0-9_.]{0,29}',name) or '..' in name
            or name in RESERVED or name in {'accounts','explore','direct','login','about','stories','challenge','web'}):
        raise ValueError('BAD_INPUT')
    return name


def account(user):
    h=handle(user['username'])
    return dict(id=h,kind='profile',username=h,author=h,url=f'{BASE}/{h}/',title=user.get('full_name') or h,
                text=user.get('biography') or '',account_id=user.get('pk') or user.get('id'),
                verified=user.get('is_verified'),private=user.get('is_private'),followers=user.get('follower_count'),
                following=user.get('following_count'),posts=user.get('media_count'),avatar=user.get('profile_pic_url'))


def users(raw):
    if raw.lstrip().startswith('{'):
        document=json.loads(raw)
        window.check(200,str(document.get('message','')))
        if document.get('status')=='fail':
            raise window.Stop('PLATFORM_BLOCKED')
        out=[]
        for result in document.get('users',[]):
            try:
                out.append(account(result['user']))
            except (KeyError,ValueError,AttributeError,TypeError):
                continue
        return out
    out=[]
    for link in BeautifulSoup(raw,'html.parser').select('[role=listbox] a[href], main [role=search] [role=listitem] a[href]'):
        if re.fullmatch(r'/[\w.]+/?',link['href']):
            try:
                out.append(account({'username':link['href'].strip('/'),'full_name':link.get_text(' ',strip=True)}))
            except ValueError:
                continue
    return out


def profile_page(raw,h,posts=False):
    doc=BeautifulSoup(raw,'html.parser')
    def attr(sel,key='content'):
        node=doc.select_one(sel)
        return node.get(key,'') if node else ''
    canonical=attr('link[rel=canonical]','href') or attr('meta[property="og:url"]')
    title=attr('meta[property="og:title"]') or (doc.title.get_text(strip=True) if doc.title else '')
    match=re.search(r'@([\w.]+)',title)
    if canonical:
        parsed=urlsplit(canonical)
        if parsed.hostname not in ('instagram.com','www.instagram.com') or parsed.path.strip('/').lower()!=h:
            raise ValueError('IDENTITY_MISMATCH')
    if match and match[1].lower()!=h:
        raise ValueError('IDENTITY_MISMATCH')
    if not (canonical or match):
        return []
    if posts and re.search('this account is private|此账户为私密账户',doc.get_text(' ',strip=True),re.I):
        raise window.Stop('ACCESS_DENIED')
    if not posts:
        desc=attr('meta[property="og:description"]') or attr('meta[name=description]')
        data=project_profile(dict(title=title,description=desc,canonical=canonical,body=doc.get_text('\n',strip=True)),h)
        if not (data['exists'] or desc):
            return []
        data.pop('source',None)
        # Display suffixes are rounded estimates; never treat 104M as 104 people.
        for key in ('followers','following','posts'):
            count=re.search(r'([0-9][0-9,.]*)\s*([KMB万亿]?)\s+'+key+r'\b',desc,re.I)
            if count:
                unit=count[2].upper()
                scale={'K':1000,'M':1000000,'B':1000000000,'万':10000,'亿':100000000}.get(unit,1)
                try:
                    value=int(float(count[1].replace(',',''))*scale)
                except (OverflowError,ValueError):
                    continue
                data[key+'_text']=count[0]
                data[key+'_approximate']=bool(unit)
                data[key]=value
        data.update(id=h,kind='profile',author=h,username=h,title=data['name'] or title or h,
                    text=data['bio'] or desc,url=f'{BASE}/{h}/',avatar=attr('meta[property="og:image"]'))
        return [data]
    out=[]
    for a in doc.select('main a[href], article a[href]'):
        m=re.fullmatch(r'/(?:([\w.]+)/)?(p|reel)/([\w-]+)/?',a['href'].split('?')[0])
        if not m or (m[1] and m[1].lower()!=h):
            continue
        image=a.select_one('img');stamp=a.select_one('time[datetime]')
        label=image.get('alt','') if image else ''
        out.append(dict(id=m[3],kind='post',title=label[:160] or m[3],text=a.get_text(' ',strip=True),
                        author=h,shortcode=m[3],url=f'{BASE}/{m[2]}/{m[3]}/',image_alt=label,
                        image_url=image.get('src') if image else None,created_at=stamp['datetime'] if stamp else None))
    return out


def plan(a):
    if a.action=='search':
        q=a.query.strip()
        url=BASE+'/web/search/topsearch/?'+urlencode({'context':'user','query':q})
        def index(t):
            raw=window.get('https://search.yahoo.com/search?'+urlencode({'p':'site:instagram.com '+q}),t)
            rows=[]
            for hit in parse_results(raw,True,a.limit):
                try:
                    h=handle(hit['handle'])
                except (ValueError,AttributeError):
                    continue
                rows.append(dict(hit,id=h,author=h,username=h,text=hit.get('snippet','')))
            return rows
        # Public account cards are distinct from index leads. Do not retry a login wall.
        page=BASE+'/explore/search/keyword/?'+urlencode({'q':q})
        direct=('instagram_search_page','site',lambda t:users(window.get(page,t,True))) if a.render else ('instagram_accounts','site',lambda t:users(window.get(url,t)))
        if a.source=='direct' and not a.render:
            # The legacy JSON route may be retired. Only a missing endpoint
            # warrants consulting the public search page, never an access wall.
            def accounts(t):
                import time
                deadline=time.monotonic()+t
                try:
                    return users(window.get(url,t))
                except ValueError as exc:
                    if str(exc) not in ('HTTP_404','HTTP_410'):
                        raise
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    raise TimeoutError()
                raw=window.get(page,remaining)
                rows=users(raw)
                if not rows and '<html' in raw.lower():
                    raise ValueError('SEARCH_SHELL')
                return rows
            return [('instagram_accounts_or_page','site',accounts)]
        providers=[direct]
        try:
            name=handle(q)
        except ValueError:
            pass
        else:
            # This is exact-name verification, not ranked keyword coverage.
            def exact(t):
                page=window.get(f'{BASE}/{name}/',t)
                return [dict(row,match_type='exact_username') for row in profile_page(page,name)]
            providers.append(('instagram_exact_profile','exact',exact))
        return [*providers,('yahoo_public_index','index',index)]
    h=handle(a.username)
    return [('instagram_profile_page','site',lambda t:profile_page(window.get(f'{BASE}/{h}/',t,a.render),h,a.action=='posts'))]


def saved(a,data):
    schema=data.get('schema')
    if a.action=='search' and schema=='research-instagram-search-v1' and data.get('query')==a.query:
        out=[]
        for r in data['items']:
            if r.get('kind')=='profile':
                h=handle(r['handle'])
                out.append(dict(id=h,username=h,kind='profile',author=h,url=f'{BASE}/{h}/',title=r.get('title') or h,
                                text=r.get('snippet'),followers_text=r.get('followers_text'),index_only=True))
        return out
    h=handle(a.username or '')
    if a.action=='posts' and schema=='research-instagram-public-posts-v1' and handle(data['username'])==h:
        out=[]
        for post in data['posts']:
            code=post.get('shortcode')
            if not isinstance(code,str) or not re.fullmatch('[A-Za-z0-9_-]{1,80}',code):
                continue
            out.append(dict(id=code,kind='post',author=h,shortcode=code,title=(post.get('caption') or code)[:160],
                text=post.get('caption'),url=f'{BASE}/p/{code}/',created_at=post.get('taken_at'),
                **{k:post.get(k) for k in ('like_count','comment_count','view_count','media_type','carousel_count','location')}))
        return out
    if a.action=='profile' and schema=='research-instagram-profile-v1' and handle(data['input_username'])==h:
        row=data['profile']
        if handle(row['username'])==h and row.get('exists'):
            return [dict(id=h,author=h,username=h,kind='profile',url=f'{BASE}/{h}/',title=row.get('name') or h,
                         text=row.get('bio') or row.get('description'),**{k:row.get(k) for k in ('followers','following','posts')})]
    return []


if __name__=='__main__':
    raise SystemExit(window.run('instagram',('search','profile','posts'),plan,project=saved))
