"""Behavior, not just routing. All transport here is replaced with local responses."""
import json
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from agent_wholly_reach import cli, registry, url_router

ROOT=Path(__file__).resolve().parents[1]
ADAPTERS=ROOT/'scripts/adapters'


def adapter(name):
    return SimpleNamespace(**runpy.run_path(str(ADAPTERS/name/('research_'+name+'_union.py'))))


def invoke(mod, action, argv, out):
    platform={'xhs':'xiaohongshu'}.get(Path(mod.__file__).parent.name,Path(mod.__file__).parent.name)
    mod.window.run(platform,[action],mod.plan,['--action',action,'--output-dir',str(out),*argv])
    return json.loads((out/'result.json').read_bytes())


def test_instagram_accounts_are_not_posts_and_index_fills_fields(monkeypatch,tmp_path):
    ig=adapter('instagram')
    def fetch(url,t):
        if url=='https://www.instagram.com/nasa/':
            return '<title>NASA (@nasa) • Instagram</title><meta name="description" content="104M Followers, 96 Following, 5,076 Posts">'
        if 'instagram.com/web' in url:
            return json.dumps({'users':[{'user':dict(username='NASA',pk=7,full_name='NASA',is_verified=True)}]})
        return ('<div class="algo"><h3><a href="https://www.instagram.com/nasa/">Space</a></h3>12 Followers</div>'
                '<div class="algo"><h3><a href="https://www.instagram.com/p/other/">a post</a></h3></div>'
                '<div class="algo"><h3><a href="https://www.instagram.com/nasajpl/">JPL</a></h3></div>')
    monkeypatch.setattr(ig.window,'get',fetch)
    d=invoke(ig,'search',['--query','nasa'],tmp_path)
    assert [r['id'] for r in d['items']]==['nasa','nasajpl']
    row=d['items'][0]
    assert row['verified'] and row['followers']==104000000 and row['followers_approximate'] and row['account_id']==7
    assert row['posts']==5076 and row['alternates']['followers_text'][0]['value']=='12'
    assert row['title']=='NASA' and row['alternates']['title'][0]['value']=='Space'
    assert row['sources']==['instagram_accounts','instagram_exact_profile','yahoo_public_index']
    assert d['items'][1]['scope']=='index'


def test_instagram_profile_and_recent_order(monkeypatch,tmp_path):
    ig=adapter('instagram')
    html='''<title>NASA (@nasa) • Instagram</title><meta name="description" content="12 Followers, 2 Following, 34 Posts">
        <main><a href="/p/old/"><time datetime="2023-01-01"></time></a>
        <a href="/nasa/reel/new/"><time datetime="2025-01-01"></time><img alt="image"></a>
        <a href="/else/p/bad/"></a></main>'''
    assert ig.profile_page(html,'nasa')[0]['followers']==12
    with pytest.raises(ValueError):ig.profile_page(html,'other')
    monkeypatch.setattr(ig.window,'get',lambda *a:html)
    d=invoke(ig,'posts',['--username','nasa','--limit','1'],tmp_path)
    assert d['items'][0]['id']=='new' and len(d['items'])==1 and d['unique']==2


@pytest.mark.parametrize('p', ['instagram','x','xhs'])
def test_wall_is_recorded_per_provider_and_later_providers_still_run(p,monkeypatch,tmp_path):
    # The new per-provider fallback must not hit a live public index in tests.
    monkeypatch.setitem(sys.modules, "research_yahoo_index",
                      SimpleNamespace(search_yahoo=lambda *a: []))
    m=adapter(p); calls=[]
    def wall(*args):
        calls.append(1);m.window.check(429)
    monkeypatch.setattr(m.window,'get',wall)
    d=invoke(m,'search',['--query','space'],tmp_path)
    assert d['boundary'] and d['stop_reason']=='RATE_LIMITED' and not d['items']
    # A Stop on one provider is recorded for that provider and does not cancel the rest.
    assert len(calls)=={'instagram':3,'x':1,'xhs':2}[p]


def test_xhs_search_detail_and_root_reply_limit(monkeypatch,tmp_path):
    x=adapter('xhs');nid='a'*24
    html='<section class="note-item"><a href="/explore/'+nid+'?ignored=1"><span class="title">coffee</span></a></section>'
    assert x.query_rows(html)[0]['url']==x.canonical(nid)
    note=dict(noteId=nid,desc='z'*2000,title='coffee',user=dict(userId='u',nickname='alias'),imageList=[dict(urlDefault='img')])
    state={'note':{'noteDetailMap':{nid:{'note':note}}}}
    raw='<script>window.__INITIAL_STATE__='+json.dumps(state)+'</script>'
    row=x.detail(raw,nid,'read')[0]
    assert len(row['text'])==2000 and row['images']==['img'] and row['author_id']=='u'
    with pytest.raises(ValueError):x.detail(raw,'b'*24,'read')
    raw+='''<div class="parent-comment"><div class="comment-item" id="comment-a"><div class="content">first</div></div>
        <div class="reply-container"><div class="comment-item" id="comment-b"><div class="content">reply</div></div></div></div>
        <div class="parent-comment"><div class="comment-item" id="comment-c"><div class="content">second</div></div></div>'''
    monkeypatch.setattr(x.window,'get',lambda *a:raw)
    d=invoke(x,'comments',['--url',x.canonical(nid),'--limit','1'],tmp_path)
    assert d['unique']==2 and len(d['items'])==1
    reply=d['items'][0]['replies'][0]
    assert reply['parent_id']=='a' and reply['text']=='reply'


def test_x_author_filter_sort_and_thread(monkeypatch,tmp_path):
    x=adapter('x')
    def tweet(i,user='me',parent=None):
        return dict(id=str(i),author=dict(screen_name=user),text='post '+str(i),parent_id=parent,created_at=i,likes=0)
    root,reply,child=tweet(1),tweet(2,'you',1),tweet(3,'me',2)
    data=dict(status=root,replies=[child,reply,tweet(9,'you',100)],thread=[reply,root])
    result=x.thread(data,'1');assert [r['id'] for r in result]==['1','2','3']
    assert result[2]['parent_id']=='2' and result[0]['unlinked_in_window']==1
    with pytest.raises(ValueError):x.thread(data,'9')
    def fake(url,t):
        if 'syndication' in url:
            return '<script id="__NEXT_DATA__" type="application/json">'+json.dumps(dict(props=dict(pageProps=dict(timeline=dict(entries=[dict(type='tweet',content=dict(tweet=dict(id_str='3',user=dict(screen_name='me'),full_text='post 3',created_at=3)))])))))+'</script>'
        return json.dumps(dict(code=200,results=[root,tweet(9,'unrelated'),child]))
    monkeypatch.setattr(x.window,'get',fake)
    d=invoke(x,'tweets',['--username','@Me','--limit','1'],tmp_path)
    assert d['unique']==2 and d['items'][0]['id']=='3' and len(d['items'])==1
    assert d['items'][0]['sources']==['syndication_profile','fxtwitter_timeline']
    assert d['items'][0]['metrics']['likes']==0


def test_saved_posts_do_not_mix_users_or_prompt_network(tmp_path,monkeypatch):
    ig=adapter('instagram')
    monkeypatch.setattr(ig.window,'get',lambda *a:pytest.fail('local must not dial'))
    old=tmp_path/'snapshot.json'
    old.write_text(json.dumps(dict(schema='research-instagram-public-posts-v1',status='ok',username='nasa',
        retrieved_at='2025-01-01',posts=[dict(shortcode='code',caption='old',like_count=0)],private_extra='omit')))
    def run(user,source):
        return ig.window.run('instagram',['posts'],ig.plan,['--username',user,'--action','posts','--source',source,
            '--include-receipt',str(old),'--output-dir',str(tmp_path/source)],project=ig.saved)
    with pytest.raises(SystemExit):run('other','local')
    assert run('nasa','local')==0
    d=json.loads((tmp_path/'local/result.json').read_bytes())
    assert d['content_scope']=='historical_only' and not d['live_rows'] and 'omit' not in str(d)
    monkeypatch.setattr(ig.window,'get',lambda *a:'<title>NASA (@nasa)</title><main><a href="/p/code/">current</a></main>')
    assert run('nasa','union')==0
    d=json.loads((tmp_path/'union/result.json').read_bytes()); row=d['items'][0]
    assert row['text']=='current' and row['like_count']==0 and len(row['sources'])==2
    assert row['field_sources']['like_count'].startswith('saved:')
    assert d['attempts'][-1]['retrieved_at']=='2025-01-01'


def test_bili_query_output(monkeypatch,tmp_path):
    v=runpy.run_path(str(ADAPTERS/'bilibili/research_bilibili_video.py'))
    seen=[]
    def run_wbi(cmd,**kwargs):
        seen.append(cmd)
        assert Path(cmd[2]).name=='research_bilibili_wbi_search.py'
        assert '--query' in cmd and cmd[cmd.index('--query')+1]=='python'
        td=Path(cmd[cmd.index('--output-dir')+1])
        row=dict(bvid='BV1GJ411x7h7',aid=1,title='Python',author='a',mid=12,play=12,
                 likes=3,description='',published_at=1,duration=60,danmaku=4)
        bad=dict(row,bvid='not-a-bvid',title='must be filtered')
        receipt=dict(schema='research-bilibili-wbi-search-v1',status='ok',videos=[row,row,bad],
                     videos_returned=3,via='mobile_bilibili_ssr',stop_reason=None)
        (td/'bilibili-wbi-search-result.json').write_text(json.dumps(receipt),encoding='utf-8')
        return subprocess.CompletedProcess(cmd,0,stdout='{}',stderr='')
    monkeypatch.setattr(subprocess,'run',run_wbi)
    monkeypatch.setattr('requests.get',lambda *a,**k: pytest.fail('search fallback must not dial'))
    assert v['main'](['--action','search','--query','python','--output-dir',str(tmp_path)])==0
    out=json.loads((tmp_path/'result.json').read_bytes())
    rows=out['items']
    assert len(seen)==1 and len(rows)==1 and rows[0]['title']=='Python' and rows[0]['view_count']==12
    assert rows[0]['id']=='BV1GJ411x7h7' and rows[0]['via']=='bilibili_wbi_search'
    assert rows[0]['url']=='https://www.bilibili.com/video/BV1GJ411x7h7' and rows[0]['likes']==3
    assert out['status']=='ok' and out['rows_returned']==1


def test_two_successes_fuse_in_find(tmp_path,monkeypatch):
    first=dict(id='2',kind='post',url='https://x.com/user/status/2',title='new',text='body',via='site')
    second=dict(url='https://twitter.com/user/status/2',title='other',likes=0,via='other')
    monkeypatch.setattr(cli,'_public_receipt',lambda *a:([first],None,tmp_path))
    monkeypatch.setattr(cli,'_find_one_platform',lambda *a:([second,dict(second,url='https://x.com/user/status/3')],{}))
    hits,info=cli._find_aggregate('x','topic',2,'','default',30,'',tmp_path)
    assert len(hits)==2 and info['duplicate_count']==1 and hits[0]['sources']==['site','other']
    assert hits[0]['text']=='body' and hits[0]['likes']==0
    assert hits[0]['alternates']['title']==[dict(via='other',value='other')]


@pytest.mark.parametrize('url,deep,action',[('https://x.com/NASA',True,'tweets'),('https://x.com/NASA/status/123456789',True,'thread'),('https://www.instagram.com/nasa/',False,'profile'),('https://www.instagram.com/nasa/',True,'posts'),('https://www.xiaohongshu.com/explore/'+'a'*24,True,'comments')])
def test_get_semantics(tmp_path,monkeypatch,url,deep,action):
    calls=[]
    def fake(channel,args,*rest):
        calls.append((channel,args));return [],'ACCESS_DENIED',tmp_path
    monkeypatch.setattr(cli,'_public_receipt',fake)
    out=cli._do_get(url,5,'',str(tmp_path),10,deep=deep)
    assert len(calls)==1 and calls[0][1][:2]==['--action',action]
    assert out['stop_reason']=='ACCESS_DENIED'


@pytest.mark.parametrize('platform,action,args,body,reason',[
    ('instagram','search',['--query','NASA'],'<html></html>','NO_PUBLIC_ROWS'),
    ('xhs','search',['--query','Python'],'<script>window.__INITIAL_STATE__={"searchContext":{}}</script>','SEARCH_SHELL'),
    ('x','tweets',['--username','NASA'],'<html></html>',None)])
def test_site_isolation(platform,action,args,body,reason,tmp_path,monkeypatch):
    m=adapter(platform); calls=[]
    def fetch(url,*args):
        calls.append(url);return body
    monkeypatch.setattr(m.window,'get',fetch)
    d=invoke(m,action,args+['--source','direct'],tmp_path)
    assert len(calls)==1 and d['native_rows']==0 and not d['ok']
    assert d['attempts'][0]['scope']=='site'
    if reason: assert d['stop_reason']==reason
    if platform=='x': assert calls[0].endswith('/NASA?showHeader=false')
    if platform=='xhs': assert '/search_result/?keyword=Python' in calls[0]


def test_exact_not_search(tmp_path,monkeypatch):
    m=adapter('instagram')
    def fetch(url,*args):
        if url.endswith('/nasa/'):return '<title>NASA (@nasa) • Instagram</title><meta name="description" content="104M Followers, 96 Following, 5,076 Posts">'
        if 'instagram.com/web' in url:raise ValueError('HTTP_404')
        return '<html></html>'
    monkeypatch.setattr(m.window,'get',fetch)
    d=invoke(m,'search',['--query','NASA'],tmp_path)
    assert d['native_rows']==0 and d['exact_rows']==1 and d['stop_reason']=='EXACT_ONLY' and d['status']=='partial'


@pytest.mark.parametrize('code,expected',[(503,None),(429,'RATE_LIMITED'),(403,'ACCESS_DENIED'),(302,'LOGIN_REQUIRED')])
def test_bounded_http(code,expected,monkeypatch):
    import requests
    w=adapter('x').window;calls=[]
    def fake(session,url,**kw):
        assert not session.trust_env and not kw['allow_redirects']
        calls.append(url);r=requests.Response();r.status_code=code if len(calls)==1 else 200
        r.headers['Location']='/accounts/login/';r._content=b'<html>public</html>';r._content_consumed=True
        return r
    monkeypatch.setattr(requests.Session,'get',fake);monkeypatch.setattr(w.time,'sleep',lambda n:None)
    if expected:
        with pytest.raises(w.Stop,match=expected):w.get('https://example.org/',3)
        assert len(calls)==1
    else:
        assert 'public' in w.get('https://example.org/',3) and len(calls)==2


@pytest.mark.parametrize('login',[True,False])
def test_missing_instagram_endpoint_only_tries_official_page(login,tmp_path,monkeypatch):
    m=adapter('instagram');calls=[]
    def fetch(url,t):
        calls.append(url)
        if len(calls)==1:raise ValueError('HTTP_404')
        assert url=='https://www.instagram.com/explore/search/keyword/?q=space+science'
        if login:raise m.window.Stop('LOGIN_REQUIRED')
        return '<div role="dialog"><a href="/unrelated/">Other</a></div><div role="listbox"><a href="/science/">Science</a></div>'
    monkeypatch.setattr(m.window,'get',fetch)
    d=invoke(m,'search',['--query','space science','--source','direct'],tmp_path)
    assert len(calls)==2
    if login:assert d['boundary'] and d['stop_reason']=='LOGIN_REQUIRED' and not d['items']
    else:assert [r['id'] for r in d['items']]==['science'] and d['native_rows']==1
