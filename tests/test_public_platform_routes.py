"""Offline public action contracts; no Agent Reach service or account required."""
import json
from pathlib import Path
import runpy
import sys
import pytest
from agent_wholly_reach import cli, registry, url_router

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = ROOT / 'scripts/adapters'
ACTIONS = {
    'github':'search read', 'bilibili':'search read hot subtitle', 'youtube':'search read subtitle',
    'reddit':'search read subreddit', 'web':'search read', 'xueqiu':'quote search',
    'v2ex':'hot node read user', 'boss':'search read', 'linkedin':'jobs read',
    'facebook':'search profile', 'instagram':'search profile posts',
    'xiaohongshu':'search read comments', 'x':'search profile tweets thread',
}


@pytest.mark.parametrize('platform,action', [(p,a) for p,s in ACTIONS.items() for a in s.split()])
def test_exact_action_is_backed_by_platform_script(platform, action):
    first = registry.for_platform(platform, action)[0]
    assert action in first.actions
    assert first.script not in {'research_agent_reach.py','research_agent_reach_setup.py'}
    assert list(ADAPTERS.glob('*/'+first.script))


@pytest.mark.parametrize('platform,need',[('youtube','transcribe'),('xiaoyuzhou','transcribe'),
                                           ('xueqiu','hot_posts'),('xueqiu','hot_stocks')])
def test_no_false_route(platform, need):
    assert not registry.for_platform(platform,need)


def test_action_modes_do_not_mix():
    p = runpy.run_path(str(ROOT/'capabilities/plan.py'))
    data = p['load']()
    def steps(have):
        return p['plan'](data,'github',['search','read'],have,'repository')['next_steps']
    assert [s['mode'] for s in steps(['query'])] == ['--query']
    assert [s['mode'] for s in steps(['url'])] == ['--url']
    assert len(steps(['url','query'])) == 2
    assert not steps(['query','url','http-403'])
    assert not p['plan'](data,'v2ex',['node'],['hot-list'],'forum')['next_steps']


def test_no_auth_or_proxy(monkeypatch):
    for key in ('GITHUB_TOKEN','HTTPS_PROXY','USERPROFILE','HOME','EXA_API_KEY'):
        monkeypatch.setenv(key,'do-not-use')
        assert key not in cli._public_env()
    assert not cli._run_script('research_github.py',[],authorized=True)['ok']
    assert not cli._run_script('research_xhs_browser.py',['--persist'])['ok']


def test_get_dispatches_subtitle_only(tmp_path,monkeypatch):
    calls = []
    def receipt(ch,argv,base,timeout):
        calls.append(ch)
        assert argv[-2:] == ['--action','subtitle']
        return [{'id':'v', 'text':'Caption', 'kind':'document'}], None, tmp_path
    monkeypatch.setattr(cli,'_public_receipt',receipt)
    out=cli._do_get('https://youtu.be/abcdefghijk',5,'',str(tmp_path),10,subtitle=True)
    assert calls == ['youtube_video'] and out['subtitle']['text']=='Caption'
    assert not url_router.public_target('https://github.com.example.org/a/b')
    assert not cli._do_get('https://bad@github.com/a/b',5,'',str(tmp_path),10)['ok']


@pytest.mark.parametrize('blocked',[401,403,429,'LOGIN_REQUIRED','CAPTCHA','PAYWALL'])
def test_index_stops_on_boundary(tmp_path,monkeypatch,blocked):
    monkeypatch.setattr(cli.bypass_kernel,'search_via_reader',lambda *a,**kw:dict(ok=False,status=blocked,error='upstream'))
    monkeypatch.setattr(cli,'_public_receipt',lambda *a:pytest.fail('no second index'))
    monkeypatch.setattr(cli.bypass_kernel,'search_via_yahoo',lambda *a,**kw:pytest.fail('no second index'))
    hits,info=cli._find_one_platform('boss','q',2,'','default',10,'',tmp_path)
    assert not hits and info['stop_reason']==str(blocked)


def test_find_rejects_cross_domain_leads(tmp_path,monkeypatch):
    rows = [dict(title='job',url='https://linkedin.com.evil.org/jobs/view/7'),
            dict(title='wrong',url='https://www.linkedin.com/in/name'),
            dict(title='ok',url='https://www.linkedin.com/jobs/view/7')]
    monkeypatch.setattr(cli.bypass_kernel,'search_via_reader',lambda *a,**kw:dict(ok=True,items=rows,via='index'))
    hits,info=cli._find_one_platform('linkedin','q',3,'','default',10,'',tmp_path)
    assert [h['title'] for h in hits]==['ok'] and info['count']==1


def test_platform_transforms(monkeypatch):
    def load(platform,module):
        return runpy.run_path(str(ADAPTERS/platform/('research_'+module+'.py')))
    gh=load('github','github')
    assert gh['parse_target']('https://github.com/a/b/pull/23')==('a','b','23')
    replies = iter([(200,dict(number=23,title='title',body='issue',comments=1),None),
                    (200,[{'id':45,'body':'reply'}],None)])
    monkeypatch.setitem(gh['issue_items'].__globals__,'api_get',lambda *a:next(replies))
    rows,error=gh['issue_items']('a','b','23',1,10)
    assert not error and [r['kind'] for r in rows]==['issue','comment']
    v=load('v2ex','v2ex');assert v['target']('https://v2ex.com/member/test')==('user','test')
    with pytest.raises(ValueError):v['target']('https://evil.org/t/1')
    monkeypatch.setitem(v['collect'].__globals__,'get_json',lambda path,t:({'id':1,'username':'test'},None))
    assert v['collect']('user','test',1,5)[0][0]['kind']=='profile'
    rd=load('reddit','reddit_public');calls=[]
    def denied(host,path,t):
        calls.append(path);return 403,None,'ACCESS_DENIED'
    monkeypatch.setitem(rd['listing'].__globals__,'fetch',denied)
    assert rd['listing']('python',2,10)==([], 'ACCESS_DENIED')
    assert len(calls)==1 and calls[0].startswith('/r/python/new.json?')
    assert load('linkedin','linkedin_jobs')['job_url']('https://www.linkedin.com/jobs/view/dev-42/?q=d').endswith('/42')
    with pytest.raises(ValueError):load('boss','boss_jobs')['job_url']('https://example.org/job_detail/foo.html')
    with pytest.raises(ValueError):load('facebook','facebook_public')['profile_url']('https://facebook.com/login')
