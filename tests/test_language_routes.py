"""Offline golden routes. These are parser checks, not model accuracy scores."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
import pytest

ENTRY=Path(__file__).resolve().parents[1]/'capabilities/plan.py'
spec=importlib.util.spec_from_file_location('language_plan',ENTRY)
p=importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
D=p.load()


@pytest.fixture(autouse=True)
def _assume_local_readiness(monkeypatch):
    """These tests cover routing semantics only; host readiness is covered by adapter_status tests."""
    monkeypatch.setattr(p.st, 'assess', lambda *a, **k: {
        'status': 'READY', 'reason': 'test fixture', 'missing': [], 'evidence': []})


def route(text,have='',**kw):
    return p.route_text(D,text,have.split(),**kw)


def test_coverage():
    assert p.scopes(D)==set(p.NAMES)
    assert {n for c in D['cards'] for n in c['needs']}<=p.INTENTS.keys()
    assert len(p.PHRASES)==sum(len(v.split()) for v in p.INTENTS.values())
    assert all(c['role']=='candidate' and set(c['direct_needs'])<=set(c['needs']) for c in D['cards'] if c.get('direct_needs'))


@pytest.mark.parametrize('alias,expected',list(p.ALIASES.items()))
def test_every_name(alias,expected):
    r=route(alias.upper()+' 搜索 Python')
    if expected in p.EXTERNAL:
        assert r['state']=='clarify' and not r['next_steps']
    else:
        assert [x['platform'] for x in r['routes']]==[expected]
        assert p.plan(D,alias,['search'])['platform']==expected


# Independently specified expectations, not generated from the planner's answer.
GOLD=[
 ('小红书 XHS xiaohongshu REDnote 小紅書','搜索 咖啡|搜一下咖啡|查找「B站弹幕」|搜咖啡教程','query','xhs','search','xhs_union','--action search'),
 ('小红书 XHS REDnote','笔记正文|读原文|文章内容','url','xhs','body','xhs_union','--action read'),
 ('小红书 XHS REDnote','一级评论|底下的人怎么说|主评论|根评论','url','xhs','roots','xhs_union','--action comments'),
 ('B站 哔哩哔哩 bili bilibili','视频评论|视频留言|视频下的评论区','url','bilibili','roots','bilibili_comments',None),
 ('B站 哔哩哔哩 bili bilibili','视频弹幕|弹屏|视频 danmaku','cid','bilibili','danmaku','bilibili_danmaku_xml',None),
 ('B站 哔哩哔哩 bili bilibili','取字幕|视频字幕|字幕轨|视频逐字稿','url','bilibili','subtitle','bilibili_video','--action subtitle'),
 ('油管 YouTube YT','取字幕|字幕轨|视频逐字稿|subtitles','url','youtube','subtitle','youtube_video','--action subtitle'),
 ('油管 YouTube YT','视频评论|评论区|一级评论','url','youtube','roots','youtube_comments_api',None),
 ('V2EX V站','个人资料|用户资料|个人主页|账号是谁','username','v2ex','profile','v2ex','--user'),
 ('V2EX V站','发帖记录|发帖列表|历史发帖|发过什么','username','v2ex','member-topics','v2ex','--username'),
 ('X Twitter 推特','在发什么|时间线|近期发文|发了什么','username','x','timeline','x_union','--action tweets'),
 ('X Twitter 推特','账号资料|用户资料|个人主页','username','x','profile','x_union','--action profile'),
 ('IG Instagram 照片墙 ins','发帖记录|历史帖子|发了什么','username','instagram','posts','instagram_union','--action posts'),
 ('IG Instagram 照片墙 ins','用户资料|查看个人主页|博主资料','username','instagram','profile','instagram_union','--action profile'),
 ('领英 LinkedIn','搜索工作机会|岗位|招聘|职位','query','linkedin','jobs','linkedin_jobs','--query'),
 ('领英 LinkedIn','职位详情|岗位详情','url','linkedin','job','linkedin_jobs','--url'),
 ('雪球 Xueqiu','股票价格|行情|股价','symbol','xueqiu','quote','xueqiu','--symbol'),
 ('红迪 Reddit','帖子评论|评论区|一级评论','url','reddit','roots','reddit_public','--url'),
 ('微信公众号 微信 公众号','读取文章正文|文章原文','url','wechat','body','wechat_mp_article',None),
 ('知乎 zhihu','回答下的评论|回答的留言','url','zhihu','roots','zhihu_answer_comments',None),
 ('GitHub gh','仓库信息|代码仓库','repo','github','repository','github','--url owner/repo'),
 ('微博 weibo','热搜|榜单','time-window','weibo','ranking','weibo_public',None),
 ('豆瓣 douban','小组正文|帖子内容','url','douban','body','douban_group_topic',None),
 ('百度地图 baidumap','地点搜索|搜地点','query','baidu','places','baidu_map_places',None),
]
CASES=[(a+' '+b,h,scope,need,script,mode) for aliases,phrases,h,scope,need,script,mode in GOLD for a in aliases.split() for b in phrases.split('|')]


@pytest.mark.parametrize('text,h,scope,need,script,mode',CASES)
def test_gold(text,h,scope,need,script,mode):
    r=route(text,h);step,=r['next_steps']
    assert r['state']=='candidate' and not r['executed'] and not r['accepted']
    assert step['platform']==scope and step['needs']==[need]
    assert Path(step['script']).stem=='research_'+script
    if mode:assert step['mode']==mode or step['mode'].startswith(mode+' ')


@pytest.mark.parametrize('text,h,scope,need,script,mode',CASES)
def test_missing_facts(text,h,scope,need,script,mode):
    if h=='query':text=text.split()[0]+' 搜索'
    r=route(text)
    assert not r['next_steps'] and r['state'] in ('gaps','clarify')


@pytest.mark.parametrize('wall',['LOGIN_REQUIRED','http-403','429','CAPTCHA','RATE_LIMITED','paywall','ACCESS_DENIED','PLATFORM_BLOCKED'])
@pytest.mark.parametrize('text,h',[('小红书搜索 Python','query'),('Reddit 帖子评论','url'),('B站视频评论','url'),('油管字幕','url'),('推特时间线','username'),('领英职位','query'),('雪球行情','symbol'),('V站用户资料','username'),('Instagram 账号资料','username')])
def test_no_network_after_stop(wall,text,h):
    r=route(text,h+' '+wall)
    assert not r['next_steps'] and r['routes'][0]['requirements'][0]['state']=='blocked_by_facts'


@pytest.mark.parametrize('text',['看看这个人在发什么','小红书','小红书和油管分别查评论和字幕','X @alice @bob 时间线','Twitter 和领英查 @foo 资料','小红书 https://example.org/ 正文','查找 https://x.com/a 和 https://x.com/b','小红书不要评论','不要看YouTube字幕','exampleX 获取字幕','淘宝 搜索商品','https://user@example.com/ 读取'])
def test_clarify(text):
    r=route(text);assert r['state']=='clarify' and not r['next_steps'] and r['clarify']


def test_multiaction_and_missing_capability():
    r=route('B站视频的内容、评论区观点、弹幕情绪以及 UP 主过去一年的创作变化','url local-media')
    lanes={l['need']:l for l in r['routes'][0]['requirements']}
    assert lanes['danmaku']['depends_on']==['metadata'] and lanes['danmaku']['missing_options']==[['cid']]
    assert lanes['timeline']['state']==lanes['dm-sentiment']['state']=='manual_gap'
    assert [s['needs'] for s in r['next_steps']]==[['metadata'],['frames','audio'],['roots']]
    assert [s['mode'] for s in route('V站用户资料和历史发帖','username')['next_steps']]==['--user','--username']
    assert len(route('Instagram 看看 @NASA 的资料和帖子')['next_steps'])==2
    assert [s['platform'] for s in route('小红书和领英搜索 Python')['next_steps']]==['xhs','linkedin']
    assert route('深度研究论文综述','query')['handoff']=='DRL'
    assert route('小红书搜索「Twitter 评论」')['next_steps'][0]['needs']==['search']
    assert route('小红书搜咖啡')['state']=='candidate'
    assert route('小红书只搜站内 Python')['next_steps'][0]['source']=='direct'
    assert not route('Twitter只搜站内 Python')['next_steps']
    assert route('YouTube取字幕，不要评论','url')['next_steps'][0]['needs']==['subtitle']
    assert route('读一下 https://www.instagram.com/nasa/')['next_steps'][0]['needs']==['profile']
    assert route('X 看看 @NASA 在发什么')['next_steps'][0]['needs']==['timeline']


def test_receipts_and_replanning():
    r=route('油管视频评论和楼中楼','url root-receipt');step,=r['next_steps'];assert step['needs']==['roots']
    row=dict(need='roots',kind='roots',state='observed',source='site',scope='site',target_match=True,
        script=step['script'],method='public_read',receipt='r1',object_id='v1',locator='p1',count=2,complete=False)
    assert p.replan(copy.deepcopy(r),[row])['next_steps'][0]['needs']==['replies']
    assert not p.replan(copy.deepcopy(r),[dict(row,stop_reason='LOGIN_REQUIRED')])['next_steps']
    assert not p.replan(copy.deepcopy(r),[dict(row,target_match=False)])['next_steps']
    with pytest.raises(ValueError):p.replan(r,[dict(row,platform='x')])
    a=route('公众号文章搜索','query')['next_steps'][0]
    failed=['discovery='+a['script']]
    b=route('公众号文章搜索','query',failed=failed)['next_steps'][0]
    assert b['script']!=a['script']
    assert not route('公众号文章搜索','query rate-limited',failed=failed)['next_steps']
    with pytest.raises(ValueError):route('公众号文章搜索','query',failed=['discovery=../bad'])
    x=route('小红书搜索 Python');step,=x['next_steps']
    assert not route('小红书搜索 Python',failed=['search='+step['script']])['next_steps']


def test_cli_fails_closed(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    def cli(*args):
        code=p.main(list(args))
        return code,json.loads(capsys.readouterr().out)
    code,r=cli('route','--text','小红书 仅站内搜索 Python')
    assert code==0 and r['next_steps'][0]['source']=='direct'
    code,r=cli('plan','--platform','xiaohongshu','--object','note','--need','search','--have','query')
    assert code==0 and r['platform']=='xhs'
    code,r=cli('route','--text','小红书 笔记评论')
    assert code==2 and not r['next_steps'] and not list(tmp_path.iterdir())


@pytest.mark.parametrize('platform',['小红书','Rednote','Instagram','领英','BOSS直聘','脸书'])
@pytest.mark.parametrize('restriction',['只查站内','仅站内','只用原生','只要官方','不用索引','禁止索引','仅允许源站','不要索引'])
def test_source_filter(platform,restriction):
    r=route(platform+' 搜索 Python，'+restriction)
    step,=r['next_steps'];assert step['source']=='direct'
    c=next(c for c in D['cards'] if c['path']==step['script']);assert set(step['needs'])<=set(c['direct_needs'])


@pytest.mark.parametrize('term',['B站弹幕','推特','微信公众号','领英职位','YouTube 视频','Instagram','V站回复','知乎文章','微博热搜','Twitter','X','评论区','付费墙','登录墙','HTTP 429','字幕'])
@pytest.mark.parametrize('platform',['小红书','领英','GitHub','Reddit'])
def test_quoted_subject_not_platform_or_action(platform,term):
    r=route(platform+' 搜索「'+term+'」');step,=r['next_steps']
    assert step['platform']==p.canonical(platform) and step['needs']==['search']


@pytest.mark.parametrize('fact',['LOGIN_REQUIRED','http-403','captcha','rate_limited'])
def test_replan_suppresses_other_network_lanes(fact):
    r=route('B站视频评论、字幕和弹幕','url cid')
    result=p.replan(r,[dict(need='roots',stop_reason=fact,state='failed')]);assert not result['next_steps']


def test_registry_is_authoritative():
    data=copy.deepcopy(D)
    for c in data['cards']:
        if c['scope']=='xhs':c['role']='review'
    assert not p.route_text(data,'小红书搜咖啡')['next_steps']
    assert not route('B站专栏评论','url')['next_steps']
    assert not route('微信文章搜索','query captcha')['next_steps']
    assert route('微信视频号元数据','url')['routes'][0]['requirements'][0]['object']=='video'
    assert route('抖音国际版搜索','query')['routes'][0]['platform']=='tiktok'
    assert route('在小红书搜咖啡，读正文和评论')['routes'][0]['order']==[['search'],['body','roots']]
