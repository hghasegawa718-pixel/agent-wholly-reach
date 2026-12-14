"""Plan per-platform searches and read three narrow public metadata/embed APIs.

No credentials, browser/session import, automatic redirects, retries, or social
writes. Planning does not dispatch tools. Public reads use a fresh consent check
and produce separate receipts; they are not the runtime's web dispatch adapter.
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
from contextlib import closing
from html import unescape
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

import research_community as community

INDEX_DOMAINS = {
    'douyin': 'douyin.com', 'xiaohongshu': 'xiaohongshu.com',
    'tieba': 'tieba.baidu.com', 'bilibili': 'bilibili.com', 'weibo': 'weibo.com',
    'x': 'x.com', 'youtube': 'youtube.com', 'tiktok': 'tiktok.com',
    'tumblr': 'tumblr.com', 'instagram': 'instagram.com',
    'facebook': 'facebook.com', 'reddit': 'reddit.com',
}
READERS = {'bilibili': 'bilibili_video_info', 'youtube': 'youtube_oembed', 'x': 'x_oembed'}
BLOCKED = {'login_required', 'captcha', 'unavailable'}
MAX_BYTES = 1024 * 1024

def digest(raw): return hashlib.sha256(raw).hexdigest()

def state_from_db(path):
    p = Path(path).resolve(strict=True)
    with closing(sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute('SELECT value FROM state WHERE id=1').fetchone()
    if not row: raise ValueError('Missing research state')
    return json.loads(row[0])

def gate(state, run_id, question_sha256, prompt_id, platform=None):
    if community.ensure_state(state):
        raise ValueError('Initialize and explicitly answer the research community selection first')
    community.check_binding(state, run_id, question_sha256, prompt_id)
    g = state['community']
    if g.get('status') != 'accepted': raise ValueError('Community selection is not accepted')
    if platform is not None:
        if platform not in g.get('selected_platforms', []): raise ValueError('Platform not selected')
        if g.get('access', {}).get(platform, {}).get('status') in BLOCKED:
            raise ValueError('Platform requires authorized handoff or another source')
    return g

def build_plan(state, run_id, question_sha256, prompt_id, terms, focus='', stage='discovery'):
    g = gate(state, run_id, question_sha256, prompt_id)
    if stage not in ('discovery', 'expand'): raise ValueError('Unknown search stage')
    if not isinstance(terms, dict) or set(terms) - set(INDEX_DOMAINS): raise ValueError('Unknown platform term key')
    if not isinstance(focus, str) or re.search(r'site\s*:|https?://', focus, re.I):
        raise ValueError('Supply topic terms, not a second site operator or URL')
    result = []
    for platform in g['selected_platforms']:
        if platform not in INDEX_DOMAINS: raise ValueError('Unsupported selected platform')
        if g.get('access', {}).get(platform, {}).get('status') in BLOCKED:
            result.append({'platform': platform, 'status': 'handoff_or_alternative', 'action': None})
            continue
        words = terms.get(platform, [])
        if not isinstance(words, list) or any(not isinstance(x, str) or not x.strip() for x in words):
            raise ValueError('Terms must be nonempty strings')
        words = list(dict.fromkeys(x.strip() for x in words))
        if any(re.search(r'site\s*:|https?://', x, re.I) for x in words):
            raise ValueError('Supply aliases, not a second site operator or URL')
        if not words:
            result.append({'platform': platform, 'status': 'needs_terms', 'action': None})
            continue
        chosen = words[:1] if stage == 'discovery' else words[1:3]
        if not chosen:
            result.append({'platform': platform, 'status': 'needs_new_alias_or_language', 'action': None})
            continue
        queries = []
        for word in chosen:
            q = f'site:{INDEX_DOMAINS[platform]} {word}'
            if focus.strip(): q += ' ' + focus.strip()
            if platform == 'tiktok': q += ' -site:shop.tiktok.com -site:ads.tiktok.com'
            queries.append({'q': q})
        action = {'kind': 'search', 'capability': 'web', 'community_platforms': [platform],
                  'payload': {'search_query': queries, 'response_length': 'long'}}
        admission = community.admission(state, action)
        if not admission['allowed']: raise ValueError(admission['reason'])
        result.append({'platform': platform, 'status': 'planned_not_executed', 'stage': stage,
                       'action': action, 'public_reader': READERS.get(platform)})
    return {'schema': 'social-search-plan-v1', 'run_id': run_id, 'question_sha256': question_sha256,
            'prompt_id': prompt_id, 'routes': result,
            'scope': 'One platform per tool call; aliases within that platform only. Index output remains discovery until original content and authorship are checked.'}

def canonical_source(value):
    if not isinstance(value, str) or community._url_details(value)['unsafe']:
        raise ValueError('An unambiguous public URL is required')
    u = urlsplit(value)
    if u.scheme != 'https' or u.username is not None or u.password is not None or u.port not in (None, 443):
        raise ValueError('A normal public HTTPS URL is required')
    if any(re.search(r'token|secret|session|cookie|pass(?:word|wd)|signature|(?:api|access).?key|auth|bearer|csrf|xsrf|jwt', k, re.I) for k in parse_qs(u.query, keep_blank_values=True)):
        raise ValueError('Do not supply authentication parameters')
    host = (u.hostname or '').lower()
    if host in ('bilibili.com', 'www.bilibili.com'):
        m = re.fullmatch(r'/video/(BV[A-Za-z0-9]{10})/?', u.path)
        if not m: raise ValueError('Use a canonical Bilibili video URL')
        return 'bilibili', f'https://www.bilibili.com/video/{m[1]}/', m[1]
    if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'):
        v = u.path.strip('/') if host == 'youtu.be' else parse_qs(u.query).get('v', [''])[0]
        if host != 'youtu.be' and u.path != '/watch': raise ValueError('Use a watch URL')
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', v): raise ValueError('Invalid public video ID')
        return 'youtube', 'https://www.youtube.com/watch?v=' + v, v
    if host in ('x.com', 'www.x.com', 'twitter.com', 'www.twitter.com'):
        m = re.fullmatch(r'/([A-Za-z0-9_]{1,15})/status/([0-9]{1,25})/?', u.path)
        if not m: raise ValueError('Use a canonical public post URL')
        return 'x', f'https://x.com/{m[1]}/status/{m[2]}', m[2]
    raise ValueError('No anonymous reader for this URL; use an authorized connector or indexed original')

def filter_candidates(state, run_id, question_sha256, prompt_id, platform, candidates):
    """Filter discovery URLs, not page bodies or semantic relevance."""
    gate(state, run_id, question_sha256, prompt_id, platform)
    if not isinstance(candidates, list): raise ValueError('Expected candidate objects')
    allowed_query = {'youtube': {'v','list','t'}, 'bilibili': {'p'}, 'weibo': {'id'},
                     'tieba': {'topic_id'}, 'facebook': {'id','story_fbid','fbid'}}
    rows=[];seen=set()
    for i,row in enumerate(candidates):
        item={'input_index':i, 'evidence_level':'discovery_only', 'semantic_relevance':'not_evaluated'}
        if not isinstance(row,dict) or not isinstance(row.get('url'),str):
            rows.append({**item,'status':'invalid_url'});continue
        value=row['url'];details=community._url_details(value)
        try:
            u=urlsplit(value)
            if details['unsafe'] or u.scheme!='https' or u.port not in (None,443): raise ValueError()
            if any(re.search(r'token|secret|session|cookie|pass(?:word|wd)|signature|(?:api|access).?key|auth|bearer|csrf|xsrf|jwt',k,re.I)
                   for k in parse_qs(u.query,keep_blank_values=True)): raise ValueError()
        except (ValueError,UnicodeError):
            rows.append({**item,'status':'invalid_or_secret_url'});continue
        if details['platform']!=platform:
            rows.append({**item,'status':'off_platform_domain'});continue
        host=details['host'];path=u.path
        query=urlencode([(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if k in allowed_query.get(platform,set())])
        canonical=urlunsplit(('https',host,path,query,''))
        item.update(url=canonical,title=str(row.get('title',''))[:300])
        if canonical in seen:
            rows.append({**item,'status':'duplicate_url'});continue
        seen.add(canonical)
        commercial = any(host == h or host.endswith('.'+h) for h in ('shop.tiktok.com','ads.tiktok.com','business.tiktok.com'))
        if platform=='tiktok' and (commercial or '/pdp/' in path):
            rows.append({**item,'status':'excluded_non_discussion','page_type':'commerce_or_marketing'});continue
        if (platform=='bilibili' and u.netloc in ('bilibili.com','www.bilibili.com')
                and not u.query and not u.fragment and re.fullmatch(r'/opus/[1-9][0-9]*/?',path)):
            rows.append({**item,'status':'needs_original_read','page_type':'text_dynamic_permalink',
                         'read_route':'host_public_text_or_normal_browser','public_reader':None})
            continue
        patterns={
            'douyin':r'/(?:m/)?video/[0-9]+', 'xiaohongshu':r'^/(?:explore|discovery/item|search_result)/[0-9A-Fa-f]{24}/?$',
            'tieba':r'/p/[0-9]+', 'bilibili':r'/video/BV[A-Za-z0-9]{10}',
            'weibo':r'/(?:[0-9]+/[A-Za-z0-9]+|detail/[A-Za-z0-9]+|ttarticle/p/show)(?:/|$)',
            'x':r'/[A-Za-z0-9_]+/status/[0-9]+', 'tiktok':r'/@[^/]+/video/[0-9]+',
            'tumblr':r'/(?:post/[0-9]+|[^/]+/[0-9]+)', 'instagram':r'/(?:p|reel)/[A-Za-z0-9_-]+',
            'facebook':r'/(?:.+/posts/|.+/permalink/|permalink\.php|story\.php)',
            'reddit':r'/(?:r|user|u)/[^/]+/comments/[A-Za-z0-9]+',
        }
        if platform=='youtube':
            permalink=(path=='/watch' and bool(parse_qs(query).get('v'))) or (host=='youtu.be' and bool(path.strip('/')))
        else:permalink=bool(re.search(patterns.get(platform,r'(?!)'),path))
        if permalink:
            rows.append({**item,'status':'needs_original_read','page_type':'content_permalink'})
        else:
            rows.append({**item,'status':'needs_content_permalink','page_type':'profile_topic_search_or_other'})
    return {'schema':'social-candidate-filter-v1','platform':platform,'run_id':run_id,
            'question_sha256':question_sha256,'prompt_id':prompt_id,'results':rows,
            'scope':'URL type and duplicate checks only; returned title/snippet, relevance, authorship and content completeness still require reading.'}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None

def transport(url):
    request = Request(url, headers={'User-Agent': 'DeepResearchLoop-public-reader/1.2.8', 'Accept': 'application/json'})
    opener = build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(MAX_BYTES + 1)
            return response.status, response.headers.get('Content-Type', ''), raw
    except HTTPError as error:
        # Rejections and redirects are status/hash records; do not retain their text.
        return error.code, error.headers.get('Content-Type', ''), error.read(MAX_BYTES + 1)

class EmbedParagraphs(HTMLParser):
    def __init__(self):
        super().__init__(); self.level = 0; self.parts = []; self.quote = 0; self.done = False
    def handle_starttag(self, tag, attrs):
        if tag == 'blockquote':
            if self.quote: self.quote += 1
            elif not self.done and 'twitter-tweet' in (dict(attrs).get('class') or '').split(): self.quote = 1
        if tag == 'p' and self.quote == 1 and not self.done: self.level = 1
        if tag == 'br' and self.level: self.parts.append('\n')
    def handle_endtag(self, tag):
        if tag == 'p' and self.level: self.level = 0; self.done = True
        if tag == 'blockquote' and self.quote: self.quote -= 1
    def handle_data(self, data):
        if self.level and self.quote == 1: self.parts.append(data)

def public_read(state_loader, run_id, question_sha256, prompt_id, source_url, fetch=transport):
    platform, canonical, identifier = canonical_source(source_url)
    state = state_loader()
    gate(state, run_id, question_sha256, prompt_id, platform)
    if platform == 'bilibili':
        endpoint = 'https://api.bilibili.com/x/web-interface/view?' + urlencode({'bvid': identifier})
    elif platform == 'youtube':
        endpoint = 'https://www.youtube.com/oembed?' + urlencode({'url': canonical, 'format': 'json'})
    else:
        endpoint = 'https://publish.x.com/oembed?' + urlencode({'url': canonical, 'omit_script': 'true'})
    receipt = {'schema': 'social-public-read-v1', 'platform': platform, 'source_url': canonical,
               'reader': READERS[platform], 'observed_at': time.time(), 'run_id': run_id,
               'question_sha256': question_sha256, 'prompt_id': prompt_id,
               'transport_attempts': 0, 'comments': 'not_requested', 'transcript': 'not_requested',
               'completeness': 'unknown', 'authentication': 'none',
               'scope': 'Separate read-only helper receipt, not a runtime web-tool dispatch receipt.'}
    try:
        receipt['transport_attempts'] = 1
        status, content_type, raw = fetch(endpoint)
    except (URLError, TimeoutError, OSError):
        return {**receipt, 'status': 'network_unavailable', 'evidence_level': 'none'}
    receipt.update(http_status=status, response_bytes=len(raw), response_sha256=digest(raw))
    if len(raw) > MAX_BYTES: return {**receipt, 'status': 'response_too_large', 'evidence_level': 'none'}
    if 300 <= status < 400: return {**receipt, 'status': 'redirect_not_followed', 'evidence_level': 'none'}
    if status != 200: return {**receipt, 'status': 'access_rejected', 'evidence_level': 'none'}
    if 'json' not in content_type.lower():
        return {**receipt, 'status': 'unexpected_content_type', 'evidence_level': 'none'}
    try: data = json.loads(raw)
    except (ValueError, UnicodeError): return {**receipt, 'status': 'invalid_json', 'evidence_level': 'none'}
    if not isinstance(data, dict): return {**receipt, 'status': 'invalid_payload', 'evidence_level': 'none'}
    if 'error' in data or 'errors' in data:
        return {**receipt, 'status': 'api_rejected', 'evidence_level': 'none'}
    if platform == 'bilibili':
        if type(data.get('code')) is not int:
            return {**receipt, 'status': 'invalid_payload', 'evidence_level': 'none'}
        if data.get('code') != 0: return {**receipt, 'status': 'api_rejected', 'api_code': data.get('code'), 'evidence_level': 'none'}
        d = data.get('data')
        if not isinstance(d, dict) or d.get('bvid') != identifier or not d.get('title'):
            return {**receipt, 'status': 'missing_or_mismatched_content', 'evidence_level': 'none'}
        owner=d.get('owner') if isinstance(d.get('owner'), dict) else {}
        pages=d.get('pages') if isinstance(d.get('pages'), list) else []
        content={'title': d['title'], 'description': d.get('desc', ''), 'author': owner.get('name'),
                 'published_unix': d.get('pubdate'),
                 'parts': [{k:p.get(k) for k in ('page','part','cid','duration')} for p in pages if isinstance(p,dict)]}
        return {**receipt, 'status':'ok', 'evidence_level':'video_metadata', 'content':content}
    if platform == 'youtube':
        if data.get('type') != 'video' or not data.get('title'):
            return {**receipt, 'status':'missing_content', 'evidence_level':'none'}
        return {**receipt, 'status':'ok', 'evidence_level':'video_metadata',
                'content':{k:data.get(k) for k in ('title','author_name','author_url','provider_name')}}
    if data.get('type') != 'rich' or not isinstance(data.get('url'), str):
        return {**receipt,'status':'missing_or_mismatched_content','evidence_level':'none'}
    try: returned_platform, _, returned_id = canonical_source(data['url'])
    except ValueError: return {**receipt,'status':'missing_or_mismatched_content','evidence_level':'none'}
    if returned_platform != 'x' or returned_id != identifier:
        return {**receipt,'status':'missing_or_mismatched_content','evidence_level':'none'}
    markup=data.get('html')
    if not isinstance(markup,str): return {**receipt,'status':'missing_content','evidence_level':'none'}
    parser=EmbedParagraphs();parser.feed(markup)
    text=unescape(''.join(parser.parts)).strip()
    if not text: return {**receipt,'status':'embed_without_post_text','evidence_level':'none'}
    return {**receipt,'status':'ok','evidence_level':'public_embed_text',
            'content':{'text':text,'author_name':data.get('author_name'),'author_url':data.get('author_url')},
            'scope':'Public embed text only; media, replies, thread expansion and full-message completeness unverified.'}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db',required=True);ap.add_argument('--run-id',required=True)
    ap.add_argument('--question-sha256',required=True);ap.add_argument('--prompt-id',required=True)
    sub=ap.add_subparsers(dest='command',required=True)
    plan=sub.add_parser('plan');plan.add_argument('--terms',required=True);plan.add_argument('--focus',default='')
    plan.add_argument('--stage',choices=('discovery','expand'),default='discovery')
    read=sub.add_parser('read-public');read.add_argument('--url',required=True)
    filt=sub.add_parser('filter-results');filt.add_argument('--platform',choices=tuple(INDEX_DOMAINS),required=True)
    filt.add_argument('--input',required=True)
    args=ap.parse_args()
    if args.command=='plan':
        terms=json.loads(Path(args.terms).read_text(encoding='utf-8-sig'))
        result=build_plan(state_from_db(args.db),args.run_id,args.question_sha256,args.prompt_id,terms,args.focus,args.stage)
    elif args.command=='read-public':
        result=public_read(lambda:state_from_db(args.db),args.run_id,args.question_sha256,args.prompt_id,args.url)
    else:
        result=filter_candidates(state_from_db(args.db),args.run_id,args.question_sha256,args.prompt_id,
                                 args.platform,json.loads(Path(args.input).read_text(encoding='utf-8-sig')))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,sqlite3.Error,OSError) as exc:
        print(json.dumps({'status':'stopped','error_type':type(exc).__name__,'message':'Check research binding, platform consent, public URL or local input; no request replayed.'},ensure_ascii=False))
        raise SystemExit(2)
