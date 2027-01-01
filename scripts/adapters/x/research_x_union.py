"""Public post windows: author-bound timelines, profiles, search and explicit reply links."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path[:0]=[str(Path(__file__).parent),str(Path(__file__).resolve().parents[2]/'runtime')]
import research_public_window as window
from research_x_syndication_timeline import BASE as TIMELINE,parse_html
from research_x_public import BASE,slim_status,slim_user


def profile(user,handle):
    if str(user.get('screen_name','')).lower()!=handle:
        return []
    return [dict(slim_user(user),account_id=user.get('id'),id=handle,kind='profile',author=handle,
                 url=f'https://x.com/{handle}',title=user.get('name') or handle,text=user.get('description') or '',
                 avatar=user.get('avatar_url'),verified=user.get('verified'),joined=user.get('joined'))]


def posts(rows,handle=None):
    out=[]
    for raw in rows:
        if not isinstance(raw,dict):
            continue
        identifier=str(raw.get('id',''))
        user=raw.get('author') or {}
        name=raw.get('author_screen_name') or user.get('screen_name') or ''
        if not re.fullmatch('[0-9]{1,22}',identifier) or not re.fullmatch('[a-zA-Z0-9_]{1,15}',name):
            continue
        if handle and name.lower()!=handle:
            continue
        hit=dict(raw) if raw.get('author_screen_name') else slim_status(raw)
        parent=raw.get('in_reply_to_status_id') or raw.get('replying_to_status') or raw.get('parent_id')
        hit.update(id=identifier,kind='post',url=f'https://x.com/{name}/status/{identifier}',
                   title=(raw.get('text') or '')[:160] or f'@{name}',author=name,
                   author_name=raw.get('author_name') or user.get('name'),parent_id=str(parent) if parent else None,
                   conversation_id=raw.get('conversation_id'),media=raw.get('media'))
        out.append(hit)
    return out


def thread(data,identifier):
    primary=posts([data.get('status')])
    if not primary or primary[0]['id']!=identifier:
        raise ValueError('IDENTITY_MISMATCH')
    out=primary[:]
    known={identifier}
    candidates=posts((data.get('replies') or [])+(data.get('thread') or []))
    # An ancestor, sibling or unrelated recommendation is not a child.
    for _ in range(30):
        before=len(known)
        for item in candidates:
            if item['id'] not in known and item.get('parent_id') in known:
                out.append(dict(item,kind='reply',root_id=identifier))
                known.add(item['id'])
        if len(known)==before:
            break
    primary[0]['unlinked_in_window']=len({r['id'] for r in candidates}-known)
    primary[0]['replies_returned_in_window']=len(out)-1
    return out


def api(path,t):
    data=json.loads(window.get(BASE+path,t))
    window.check(int(data.get('code',200)),str(data.get('message') or ''))
    return data


def plan(a):
    if a.action=='search':
        q=urlencode(dict(q=a.query,count=a.limit,feed='latest'))
        return [('fxtwitter_search','public_mirror',lambda t:posts(api('/search?'+q,t).get('results',[])))]
    if a.action=='thread':
        match=re.fullmatch(r'(?:https://(?:www\.)?(?:twitter|x)\.com/(?:[A-Za-z0-9_]{1,15}|i/web)/status/)?([0-9]{1,22})/?(?:\?[^#]*)?',a.url)
        if not match:
            raise ValueError('BAD_INPUT')
        tid=match[1]
        return [('fxtwitter_conversation','public_mirror',lambda t:thread(api('/conversation/'+tid+'?ranking_mode=recency',t),tid)),
                ('fxtwitter_thread','public_mirror',lambda t:thread(api('/thread/'+tid,t),tid))]
    handle=a.username.lstrip('@').lower()
    if not re.fullmatch('[a-z0-9_]{1,15}',handle):
        raise ValueError('BAD_INPUT')
    if a.action=='profile':
        def users(t):
            results=api('/search/users?q='+handle,t).get('results') or []
            return [row for user in results for row in profile(user,handle)]
        return [('fxtwitter_profile','public_mirror',lambda t:profile(api('/profile/'+handle,t).get('user') or {},handle)),
                ('fxtwitter_users','public_mirror',users)]
    return [('syndication_profile','site',lambda t:posts(parse_html(window.get(TIMELINE+a.username.lstrip('@')+'?showHeader=false',t))['posts'],handle)),
            ('fxtwitter_timeline','public_mirror',lambda t:posts(api(f'/profile/{handle}/statuses?count={a.limit}',t).get('results',[]),handle))]


def saved(a,data):
    if a.action!='tweets' or data.get('schema')!='research-x-syndication-timeline-v1':
        return []
    handle=a.username.lstrip('@').lower()
    if not re.fullmatch('[a-z0-9_]{1,15}',handle) or data.get('screen_name','').lower()!=handle:
        return []
    safe=('id','text','author_screen_name','author_name','created_at','favorite_count','reply_count',
          'quote_count','retweet_count','in_reply_to_status_id','conversation_id','language')
    return posts([{k:r.get(k) for k in safe} for r in data['posts']],handle)


if __name__=='__main__':
    raise SystemExit(window.run('x',('search','profile','tweets','thread'),plan,project=saved))
