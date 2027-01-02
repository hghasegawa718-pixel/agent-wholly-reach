"""Offline capability routing. Never imports or starts the scripts being inspected."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent_wholly_reach import adapter_status as st, portable_runtime as rt

SUFFIXES = {'.py', '.mjs', '.cjs', '.js', '.ps1', '.sh'}
EXCLUDE = {'__pycache__', 'node_modules', 'vendor', 'assets', '.venv', '.git'}
import unicodedata
from urllib.parse import urlsplit

# Names only: the audited cards, never this vocabulary, decide what can run.
NAMES = {
    'amap':'高德 高德地图 gaode amap_review amap.com',
    'baidu':'百度 百度地图 baidu_map baidumap baidu_lbs map.baidu.com',
    'bilibili':'b站 哔哩哔哩 bili bilibili_video bilibili.com b23.tv',
    'bluesky':'蓝天 蓝sky bsky bsky.app', 'boss':'boss直聘 直聘 zhipin zhipin.com',
    'ctrip':'携程 携程旅行 ctrip.com', 'dianping':'大众点评 点评 dianping.com',
    'douban':'豆瓣 豆瓣小组 douban_group douban_topic douban.com',
    'douyin':'抖音 douyin_video aweme douyin.com', 'facebook':'脸书 fb facebook.com',
    'fliggy':'飞猪 fliggy.com', 'generic':'通用 通用网页', 'github':'gh github_repo github.com',
    'instagram':'照片墙 ig ins instagram.com', 'jd':'京东 jingdong jd.com',
    'kuaishou':'快手 ks kuaishou.com', 'linkedin':'领英 linkedin.com',
    'mafengwo':'马蜂窝 mafengwo.cn', 'misc':'其他平台 杂项', 'qq':'qq频道 qq视频号 qq_channel pd.qq.com',
    'reddit':'红迪 reddit.com redd.it', 'smzdm':'什么值得买 值得买 zhidemai smzdm.com',
    'sohu':'搜狐 sohu.com', 'tiktok':'抖音国际版 国际版抖音 douyin_intl tiktok.com',
    'tumblr':'汤不热 tumblr.com', 'v2ex':'v站 v2ex.com', 'web':'网页 网站',
    'wechat':'微信 公众号 微信公众号 微信视频号 weixin gzh mp_wechat mp.weixin.qq.com',
    'weibo':'微博 新浪微博 weibo_com sina_weibo weibo.com weibo.cn',
    'x':'推特 twitter tweet x_com twitter.com x.com',
    'xhs':'小红书 小紅書 红薯 xiaohongshu rednote xhs_note xiaohongshu.com xhslink.com',
    'xianyu':'闲鱼 goofish goofish.com', 'xueqiu':'雪球 xueqiu.com',
    'youtube':'油管 yt youtu youtube.com youtu.be',
    'zhihu':'知乎 zhihu_question zhihu_answer zhihu.com',
}
# CLI-only families are recognizable, not aliases for an unrelated candidate.
EXTERNAL = {'tieba':'贴吧 百度贴吧 baidu_tieba tieba.baidu.com', 'taobao':'淘宝 天猫 tmall taobao.com tmall.com',
            'hn':'hackernews hacker_news ycombinator news.ycombinator.com',
            'wikipedia':'wiki 维基 维基百科 wikipedia.org', 'xiaoyuzhou':'小宇宙 podcast 播客 xiaoyuzhoufm.com'}


def normalize(value):
    return unicodedata.normalize('NFKC', value).casefold().strip()


ALIASES = {name:key for key,words in {**NAMES,**EXTERNAL}.items() for name in [key,*words.split()]}
ALIASES.update({'b 站':'bilibili','小红薯':'xhs','hacker news':'hn','boss 直聘':'boss'})


def term_pattern(words):
    def bound(word):
        return (r'(?<![a-z0-9_])' if word[0].isascii() else '') + re.escape(word) + (r'(?![a-z0-9_])' if word[-1].isascii() else '')
    return re.compile('|'.join(bound(w) for w in sorted(words,key=lambda w:(-len(w),w))))


PLATFORM_WORD = term_pattern(ALIASES)
URL = re.compile(r'https?://[^\s，。；、<>"\u4e00-\u9fff]+')
# Longer phrases win; do not convert arbitrary input values to facts.
INTENTS = {
    'search':'搜索 检索 搜一下 搜寻 查找 只搜站内 找一下 搜搜 搜 找 search find',
    'discovery':'发现候选 找链接', 'profile':'个人资料 用户资料 账号资料 个人主页 账号主页 博主资料 账号是谁 他是谁 账户资料 用户信息 资料 profile',
    'timeline':'发帖记录 发帖列表 发过什么 发了什么 在发什么 创作变化 历史投稿 投稿记录 时间线 最近动态 最新推文 用户动态 用户帖子 历史帖子 历史发帖 近期发文 最近发了什么 时间轴 timeline tweets',
    'body':'读原文 原文 读正文 正文 全文内容 文章内容 帖子内容 详情 读取内容 body',
    'read':'读取 读一下 看一下 看看 read', 'roots':'一级评论 根评论 主评论 评论区 评论 留言 热评 底下的人怎么说 大家怎么说 comments comment',
    'replies':'楼中楼 二级回复 子级评论 二级评论 回复 replies reply',
    'sample':'评论情绪分析 评论情绪 评论分析 口碑分析 情绪分析 情感分析 舆情分析 情绪分布 舆情 观点分布 sentiment',
    'subtitle':'字幕 字幕轨 逐字稿 subtitles subtitle captions', 'danmaku':'弹幕 弹屏 danmaku',
    'frames':'画面 抽帧 视频帧 逐帧 frames', 'audio':'音轨 音频 声音 audio',
    'video':'视频讲了什么 视频的内容 视频内容 完整看视频 视听分析 视频讲什么 看完视频',
    'metadata':'元数据 基本信息 metadata', 'hot':'热门 热门列表 hot', 'ranking':'热搜 排行榜 榜单 ranking',
    'quote':'行情 股价 报价 股票价格 实时价格 quote', 'jobs':'职位 岗位 招聘 工作机会 jobs',
    'repository':'仓库信息 代码仓库 repository', 'node':'节点主题 节点列表', 'subreddit':'子版块 子版 帖子列表',
    'archive':'历史快照 网页存档 存档 archive', 'paper':'论文综述 文献综述', 'bibliography':'文献检索 搜论文 论文检索 参考文献',
    'fulltext':'全文 文献全文', 'corrections':'勘误 撤稿', 'filing':'财报 公司公告', 'numeric':'复算 数值核算',
    'table':'表格 提取表格', 'structured':'结构化提取', 'extract':'提取正文', 'markdown':'转为markdown 转markdown',
    'feed':'订阅源 rss', 'places':'地点搜索 搜地点', 'answers':'问答 答案列表', 'shop':'店铺详情 商户详情',
    'batch':'批量读取', 'static-site':'站内遍历 静态遍历', 'render':'页面渲染 渲染网页', 'compare':'比对原件',
    'merge':'合并评论 合并回执', 'segmented':'分段弹幕', 'thread':'完整评论树 评论和回复 评论及回复',
    'breadth':'多语种检索 多语种搜索', 'graph':'证据图谱', 'hypotheses':'竞争假说', 'gain':'信息增益',
    'bas-package':'高级弹幕包', 'channel-list':'频道列表', 'comment-pages':'评论翻页', 'comparison':'语料对比',
    'convert':'转换文档', 'coverage':'社区覆盖', 'disposition':'处置清单', 'dm-corpus':'弹幕语料', 'dm-merge':'合并弹幕',
    'dm-meta':'弹幕元数据', 'dm-segments':'弹幕分段', 'draft-input':'写作材料包', 'feed-merge':'合并订阅源',
    'grounding':'引文核验', 'list':'推文列表', 'media-coverage':'媒体覆盖', 'media-index':'媒体索引',
    'public-post':'公开帖子', 'quoted-excerpts':'文章摘录', 'ranking-pages':'榜单翻页', 'receipt-index':'回执索引',
    'resume':'恢复包', 'source-history':'来源历史', 'archived-body':'归档正文', 'topics':'主题列表',
    'captions':'字幕时间码', 'comments':'笔记评论 笔记的评论', 'job':'职位详情 岗位详情', 'member-topics':'会员发帖',
    'posts':'账号帖子', 'tweets':'推文时间线', 'user':'会员资料',
}
PHRASES = {word:key for key,words in INTENTS.items() for word in words.split()}
ACTION_WORD = term_pattern(PHRASES)

RECIPES = {'thread':['roots','replies'], 'sentiment':['roots','sample'],
           'video':['frames','audio'], 'finance':['filing','independent','numeric'],
           'paper':['bibliography','fulltext','corrections'], 'history':['archive','body'],
           'segmented':['dm-meta','dm-segments','dm-merge']}
FINDINGS = {'number':['table','numeric'], 'time':['archive','body'],
            'source':['body','independent'], 'sampling':['roots','sample'],
            'media':['frames','audio'], 'alternative':['independent','hypotheses']}
BOUNDARY_FACTS = {'access-denied','login-required','captcha','rate-limited','paywall','http-401','http-403','http-429'}
FAILURE_KINDS = ('input', 'boundary', 'runtime', 'empty', 'partial')


def fingerprint(p):
    return hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def paths(root):
    for directory in (root,root/'scripts',root/'agent_wholly_reach',root/'capabilities'):
        it = directory.iterdir() if directory == root else directory.rglob('*')
        for p in it:
            rel = p.relative_to(root)
            if p.suffix.lower() in SUFFIXES and not set(rel.parts)&EXCLUDE and p.is_file():
                yield rel.as_posix()


def load(root=ROOT):
    data = json.loads((root/'capabilities/registry.json').read_bytes())
    if data.get('schema') != 1 or data['skill'] not in ('DRL','AWR'):
        raise ValueError('invalid registry')
    return data


def _contract_errors(card):
    path=card.get('path','<unknown>')
    errors=[]
    if card.get('role') not in ('candidate','support','diagnostic','review','internal','maintenance','manual'):
        errors.append('unknown-role:'+path);return errors
    for field in ('path','scope','purpose','trigger','verify','sha256','history'):
        if not isinstance(card.get(field),str) or not card[field].strip():errors.append('incomplete:'+path+':'+field)
    if not re.fullmatch(r'[0-9a-f]{64}',card.get('sha256','')):errors.append('invalid-sha256:'+path)
    role=card['role']
    for field in ('facets','target','requires','needs'):
        value=card.get(field)
        if (not isinstance(value,list) or (not value and field in ('facets','requires'))
                or not all(isinstance(x,str) and x.strip() for x in value)
                or len(set(value))!=len(value)):
            errors.append('missing-contract:'+path+':'+field)
    if bool(card.get('needs')) != (role=='candidate'):errors.append('role-conflict:'+path)
    if card.get('history') not in ('not_tested','historical_only','version_changed','conflict_help_only'):
        errors.append('unknown-history:'+path)
    required=('category','input_modes','outputs','dependencies','exclusive_group','exclude_facts','local_only','failure_branches')
    for field in required:
        if field not in card:errors.append('missing-contract:'+path+':'+field)
    if 'direct_needs' in card:
        direct=card['direct_needs']
        if role!='candidate' or not isinstance(direct,list) or not direct or not all(n in card['needs'] for n in direct):
            errors.append('invalid-direct-needs:'+path)
    category=card.get('category')
    if not isinstance(category,str) or not category.strip() or len(category)>64:errors.append('invalid-category:'+path)
    modes=card.get('input_modes')
    if not isinstance(modes,list) or not modes:errors.append('invalid-input-modes:'+path)
    else:
        names=[]
        for mode in modes:
            if (not isinstance(mode,dict) or not isinstance(mode.get('name'),str) or not mode['name'].strip()
                    or not isinstance(mode.get('requires'),list)
                    or not all(isinstance(x,str) and x.strip() for x in mode['requires'])
                    or len(set(mode['requires']))!=len(mode['requires'])):
                errors.append('invalid-input-mode:'+path);break
            if 'needs' in mode and (not isinstance(mode['needs'],list) or not mode['needs']
                    or any(n not in card['needs'] for n in mode['needs'])):
                errors.append('mode-needs-mismatch:'+path)
            names.append(mode['name'])
        if len(names)!=len(set(names)):errors.append('duplicate-input-mode:'+path)
    outputs=card.get('outputs')
    if (not isinstance(outputs,list) or not outputs or
            any(not isinstance(x,dict) or not all(isinstance(x.get(k),str) and x[k].strip() for k in ('kind','schema','locator')) for x in outputs)):
        errors.append('invalid-outputs:'+path)
    dependencies=card.get('dependencies')
    if (not isinstance(dependencies,dict) or set(dependencies)!={'local_scripts','optional'}
            or not isinstance(dependencies.get('local_scripts'),list)
            or not all(isinstance(x,str) and x.strip() for x in dependencies.get('local_scripts',[]))
            or not isinstance(dependencies.get('optional'),list)
            or not all(isinstance(x,str) and x.strip() for x in dependencies.get('optional',[]))):
        errors.append('invalid-dependencies:'+path)
    exclusive=card.get('exclusive_group')
    if exclusive is not None and (not isinstance(exclusive,str) or not exclusive.strip()):errors.append('invalid-exclusive-group:'+path)
    facts=card.get('exclude_facts')
    if not isinstance(facts,list) or not all(isinstance(x,str) and x.strip() for x in facts) or len(set(facts))!=len(facts):
        errors.append('invalid-exclude-facts:'+path)
    if type(card.get('local_only')) is not bool:errors.append('invalid-local-only:'+path)
    branches=card.get('failure_branches')
    if (not isinstance(branches,dict) or set(branches)!=set(FAILURE_KINDS)|{'not_applicable'}
            or not all(isinstance(v,str) and v.strip() for v in branches.values())):
        errors.append('invalid-failure-branches:'+path)
    if role=='candidate' and (type(card.get('priority')) is not int or card['priority']<1):errors.append('invalid-priority:'+path)
    if role=='candidate' and isinstance(modes,list) and modes:
        if not any(set(m.get('requires',[])) <= set(card.get('requires',[])) for m in modes if isinstance(m,dict)):
            errors.append('candidate-mode-not-backed-by-requires:'+path)
    if role!='candidate' and isinstance(modes,list) and modes:
        if len(modes)!=1 or set(modes[0].get('requires',[]))!=set(card.get('requires',[])):
            errors.append('noncandidate-mode-mismatch:'+path)
    if role=='candidate' and card.get('local_only') is True and not any(o.get('kind') in ('analysis','comparison','conversion','audit') for o in (outputs or []) if isinstance(o,dict)):
        errors.append('local-only-without-derived-output:'+path)
    if card.get('audit'):
        link=re.fullmatch(r'([A-Za-z0-9_]+):([1-9][0-9]{0,6})',card['audit'])
        if not link:errors.append('invalid-audit:'+path)
    return errors


def audit(data, root=ROOT):
    actual=set(paths(root));seen=set();documents={};errors=[];local=[]
    if not isinstance(data.get('cards'),list):return {'ok':False,'skill':data.get('skill'),'current':len(actual),'registered':0,'adapters':sum(k.startswith('scripts/adapters/') for k in actual),'roles':{},'local_exceptions':[],'errors':['invalid-cards'],'live_verified':False}
    for card in data['cards']:
        k=card.get('path') if isinstance(card,dict) else None
        errors += _contract_errors(card) if isinstance(card,dict) else ['invalid-card']
        if not isinstance(k,str) or not k:continue
        if k in seen:errors.append('duplicate:'+k)
        seen.add(k)
        if k not in actual:continue
        path=root/k
        if path.is_symlink() or path.resolve()!=path:errors.append('redirected:'+k);continue
        h=fingerprint(path)
        if h!=card.get('sha256'):
            if card.get('role')!='candidate' and h==card.get('local_baseline'):local.append(k)
            else:errors.append('changed:'+k)
        if card.get('audit'):
            m=re.fullmatch(r'([A-Za-z0-9_]+):([1-9][0-9]{0,6})',card['audit'])
            if not m:continue
            name,line=m[1],int(m[2]);doc=root/'docs/adapter-audit/groups'/(name+'.md')
            if not doc.is_file() or doc.resolve()!=doc:errors.append('missing-audit:'+k);continue
            if name not in documents:documents[name]=doc.read_text(encoding='utf-8-sig').splitlines()
            lines=documents[name]
            if line>len(lines) or lines[line-1].strip()!='## '+k:errors.append('stale-audit:'+k)
    errors += ['unregistered:'+k for k in sorted(actual-seen)]
    errors += ['missing:'+k for k in sorted(seen-actual)]
    for c in data['cards']:
        if not isinstance(c,dict) or not isinstance(c.get('path'),str):continue
        for dep in c.get('dependencies',{}).get('local_scripts',[]) if isinstance(c.get('dependencies'),dict) else []:
            if dep not in seen:errors.append('missing-dependency:'+c['path']+':'+dep)
        group=c.get('exclusive_group')
        if group:
            members=[x for x in data['cards'] if isinstance(x,dict) and x.get('exclusive_group')==group]
            if len(members)<2:errors.append('orphan-exclusive-group:'+c['path'])
    return {'ok':not errors,'skill':data['skill'],'current':len(actual),'registered':len(seen),'adapters':sum(k.startswith('scripts/adapters/') for k in actual),'roles':dict(Counter(c['role'] for c in data['cards'] if isinstance(c,dict) and c.get('role'))),'local_exceptions':local,'errors':errors,'live_verified':False}


def expand(keys,multiple=False):
    result=[]
    for key in keys:
        for need in RECIPES.get(key,[key]):
            if need not in result:result.append(need)
    if multiple and ('roots' in result or 'sample' in result) and 'merge' not in result:
        result.insert(result.index('sample') if 'sample' in result else len(result),'merge')
    if not result:raise ValueError('empty needs')
    return result


PARENTS={'replies':('roots',),'merge':('roots','replies'),'sample':('roots','replies','merge'),'dm-merge':('dm-meta','dm-segments'),'numeric':('filing','table'),'hypotheses':('independent',)}


def scopes(data):
    return {'generic'}|{c['scope'] for c in data['cards'] if c['scope']!='*' and (c['role'] in ('manual','candidate') or (c['path'].startswith('scripts/adapters/') and c['role']!='support'))}


def ordered(lanes):
    by_need={x['need']:x for x in lanes};done=set()
    while len(done)<len(lanes):
        batch=[k for k in by_need if k not in done and set(by_need[k]['depends_on'])<=done]
        if not batch:raise ValueError('unresolvable workflow dependency')
        yield batch;done.update(batch)


def next_steps(lanes,unresolved,withheld=()):
    tasks={}
    for lane in lanes:
        if lane['need'] not in unresolved or lane['need'] in withheld or not lane['first']:continue
        if set(lane['depends_on'])&unresolved:continue
        card=lane.get('_first_card') or next((x for x in lane.get('choices',[]) if x.get('path')==lane['first']),None)
        if card is None:continue
        mode=card.get('mode') if any('needs' in m for m in card.get('input_modes',[])) else None
        key=(lane['first'],card.get('exclusive_group'),mode)
        tasks.setdefault(key,[]).append(lane['need'])
    result=[];groups=set()
    for (path,group,mode),needs in tasks.items():
        if group and group in groups:continue
        if group:groups.add(group)
        step={'script':path,'needs':needs}
        if mode:step['mode']=mode
        if any(l.get('direct') for l in lanes if l['need'] in needs):step['source']='direct'
        result.append(step)
    return result


def discover(data,scope,need,target=''):
    return [{'path':c['path'],'reason':c['trigger'],'verify':c['verify'],'history':c['history']}
            for c in data['cards'] if c['role']=='manual' and c['scope'] in (scope,'*') and need in c['facets'] and (not target or not c['target'] or target in c['target'])]


def validate_policy(data):
    errors=[]
    for c in data['cards']:errors += _contract_errors(c)
    return errors


def eligible(card,scope,need,have,target):
    if card['role']!='candidate' or need not in card['needs']:return None
    if card['scope'] not in (scope,'*'):return None
    if card['target'] and target and target not in card['target']:return None
    # Multi-action scripts have disjoint inputs. A query cannot satisfy a read.
    modes=[m for m in card['input_modes'] if need in m.get('needs',card['needs'])]
    if not modes:return None
    available=set(have);facts=set(card['exclude_facts']);blocked=sorted(facts&available)
    if not card['local_only']:blocked=sorted(set(blocked)|(BOUNDARY_FACTS&available))
    if card.get('local_only') is True and 'corpus' in available and need=='sample':blocked=[]
    ranked=sorted(enumerate(modes),key=lambda item:(bool(set(item[1]['requires'])-available),len(set(item[1]['requires'])-available),item[0]))
    ranked=[mode for _,mode in ranked]
    mode=ranked[0];missing=sorted(set(mode['requires'])-available)
    if card['target'] and not target:missing.append('object_type')
    return {'path':card['path'],'purpose':card['purpose'],'scope':card['scope'],'missing':missing,'objects':card['target'],'verify':card['verify'],'history':card['history'],'audit':card.get('audit'),'priority':card['priority'],'mode':mode['name'],'input_modes':modes,'input_alternatives':[{**m,'missing':sorted(set(m['requires'])-available)} for m in ranked],'blocked_by_facts':blocked,'direct_supported':need in card.get('direct_needs',()),'local_only':card['local_only'],'category':card['category'],'outputs':card['outputs'],'exclusive_group':card['exclusive_group'],'dependencies':card['dependencies'],'failure_branches':card['failure_branches']}


def canonical(name):
    key=normalize(name)
    return ALIASES.get(key,key)


def facts(values):
    values={normalize(x).replace('_','-') for x in values}
    aliases={'401':'http-401','403':'http-403','429':'http-429','login':'login-required',
             'platform-blocked':'access-denied','challenge-required':'captcha','paywall-required':'paywall'}
    return {aliases.get(value,value) for value in values}


# Adapter-specific readiness never transfers to another option. V2EX's 'node'
# is a topic identifier, not the Node.js runtime.
_ADAPTER_FACTS = {
    'scripts/runtime/research_crawl4ai.py':'browser-ready',
    'scripts/runtime/research_crawlee.py':'crawlee-ready',
    'scripts/runtime/research_scrapy.py':'scrapy-ready',
}
_RUNTIME_ONLY = {'yt-dlp','ffmpeg','ffprobe','python','browser','chrome','edge','tesseract',
                 'whisper-cli','x','fb','tt','trusted-host',*_ADAPTER_FACTS.values()}


def runtime_facts(root=None):
    """Return only local tools with a verified offline probe receipt.

    Discovery (a bundled file, PATH entry or importable module) is deliberately
    not enough.  The public assessor rechecks the registry, source closure and
    pinned asset on every call before honouring a cached synthetic probe.
    """
    root = ROOT if root is None else Path(root)
    if rt.restricted():return set()
    row = st.assess(root, 'scripts/adapters/youtube/research_youtube_video.py', action='search', probe=False)
    proved = any(str(x).startswith(('yt-dlp:probed_local_json:', 'yt-dlp:cached_local_json:'))
                 for x in row.get('evidence', ()))
    return {'yt-dlp'} if row.get('status') == 'READY' and proved else set()


def host_info():
    os_id, arch = rt.host()
    return {'os':os_id, 'arch':arch, 'restricted':rt.restricted(),
            'yt_dlp_source':rt.resolve('yt-dlp', ROOT)[0]}


OBJECTS = {
    'bilibili':{'article':'专栏|文章|/read/', 'dynamic':'动态评论|动态回复|/opus/|t[.]bilibili[.]com','video':'视频|字幕|弹幕|/video/'},
    'zhihu':{'article':'专栏|文章|zhuanlan[.]','answer':'回答|/answer/','question':'问题|提问|/question/'},
    'ctrip':{'article':'游记|攻略','question':'问答','poi':'景点|酒店'},
    'github':{'issue':'issue|议题','repository':'仓库|repo'},
    'wechat':{'video':'视频号|视频','article':'公众号|文章'},
    'v2ex':{'member':'用户|会员|/member/','topic':'主题帖|/t/','forum':'节点|热门'},
    'reddit':{'post':'帖子|/comments/','subreddit':'子版'},
    'dianping':{'shop':'商户|店铺','ranking':'榜单|排行','review':'评价'},
}
DEFAULT_OBJECT = dict(xhs='note',youtube='video',kuaishou='video',douyin='video',tiktok='video',
    linkedin='job',boss='job',facebook='profile',web='page',xueqiu='security',jd='product',
    douban='topic',bluesky='post',smzdm='article',qq='channel',mafengwo='poi',baidu='poi')


def object_for(scope,need,text,choices):
    if scope=='bilibili' and need=='timeline':return 'profile'
    if scope=='bilibili' and need in ('roots','replies') and '动态' in text:return 'dynamic'
    if scope=='v2ex':return 'member' if need in ('profile','user','member-topics') else 'forum' if need in ('node','hot','topics') else 'topic'
    if scope in ('x','instagram'):
        if need in ('list','feed-merge'):return 'feed'
        return 'profile' if need in ('profile','timeline','tweets','posts','search','discovery') else 'post'
    if scope=='weibo':return 'ranking' if need=='ranking' else 'post'
    if scope=='reddit':return 'subreddit' if need in ('topics','subreddit') else 'post'
    if scope=='tumblr':return 'feed' if need=='feed' else 'post'
    if scope=='bilibili' and need in ('subtitle','captions','frames','audio','danmaku','hot','metadata') and not re.search('专栏|文章|动态|/read/',text):return 'video'
    for obj,pattern in OBJECTS.get(scope,{}).items():
        if re.search(pattern,text):return obj
    if scope in DEFAULT_OBJECT:return DEFAULT_OBJECT[scope]
    if scope=='github':return 'repository'
    if scope=='generic' and need=='body':return 'page'
    targets={t for c in choices for t in c['target'] if need in c['needs']}
    return next(iter(targets)) if len(targets)==1 else ''


def language_needs(scope,text,available,supported):
    negative=bool(re.search('不要|不需要|别看|无需|不看|排除|跳过|不用|不取|不读',text))
    if scope in ('instagram','x','v2ex'):
        text=re.sub(r'(资料|主页)(和|及|、)(帖子|发帖|推文)',r'\1\2发帖列表',text)
    text=text.replace('帖子评论','帖子 评论').replace('子评论','二级评论')
    text=re.sub(r'不要(?:看|取|读)?(?:视频)?(?:字幕|评论|回复|弹幕|正文|音轨|画面)(?:和(?:字幕|评论|回复|弹幕|正文|音轨|画面))*',' ',text)
    matched=[]
    for match in ACTION_WORD.finditer(text):
        if re.search(r'(?:不要|无需|不看|排除|跳过|不用|不取|别查|不要看|不需要|不要读|不读|别看|不搜|不含|不包括|不想看|无需获取|不需要获取|without|exclude|no)\s*$',text[:match.start()]):
            continue
        matched.append(PHRASES[match[0]])
    if not matched and not negative and 'url' in available and not ACTION_WORD.search(text):matched=['read']
    if not matched or (negative and matched==['read']):return []
    if 'comments' in matched and 'replies' in matched:matched=['roots' if key=='comments' else key for key in matched]
    if 'jobs' in matched and ('body' in matched or 'job' in matched or ('url' in available and 'search' not in matched)):
        matched=[k for k in matched if k!='jobs']+['body']
    if 'search' in matched and 'read' in matched and not re.search('再读|并读|再读取|并读取|然后读',text):matched=[k for k in matched if k!='read']
    if any(k not in ('read','search') for k in matched):
        matched=[k for k in matched if k!='read']
    if 'search' in matched and 'jobs' in matched:matched=[k for k in matched if k!='search']
    mapping={'timeline':{'v2ex':'member-topics','instagram':'posts'},
             'search':{'baidu':'places'},'jobs':{'boss':'search'},'hot':{'weibo':'ranking'},
             'body':{'bluesky':'public-post'},'roots':{'v2ex':'replies'},'comments':{'v2ex':'replies'}}
    needs=[]
    for key in matched:
        key=mapping.get(key,{}).get(scope,key)
        if key=='comments' and scope!='xhs':key='roots'
        if scope=='v2ex' and key=='thread':key='replies'
        if key=='sample' and 'corpus' not in available and 'roots' not in matched:
            needs.append('replies' if scope=='v2ex' else 'roots')
        if key=='read' and 'body' in supported and scope!='bilibili':key='body'
        if key=='read' and scope=='bilibili' and re.search('文章|专栏',text):key='body'
        if key=='read' and scope=='bluesky':key='public-post'
        if key=='read' and scope in ('x','instagram') and 'username' in available:key='profile'
        if key=='body' and scope in ('bilibili','youtube') and '专栏' not in text and '文章' not in text:key='read'
        if key=='search' and key not in supported and 'discovery' in supported:key='discovery'
        if key=='replies' and scope=='youtube' and 'root-receipt' not in available:needs.append('roots')
        needs.append(key)
    return expand(needs)


def route_text(data,text,have=(),platform='',target='',failed=(),multiple=False):
    """Offline intent front end. No script names or argument values come from prose."""
    text=normalize(text)
    if not text or len(text)>5000:raise ValueError('expected 1..5000 characters')
    available=(facts(have)-_RUNTIME_ONLY)|runtime_facts()
    result={'skill':data['skill'],'host':host_info(),'executed':False,'accepted':False,'routes':[],
            'next_steps':[],'clarify':[],'state':'clarify',
            'handoff':'DRL' if re.search('尽调|深度研究|研究报告|事实核查|舆情报告|文献综述|论文综述|正式报告',text) else 'AWR'}
    urls=URL.findall(text);clean=URL.sub(' ',text)
    hosts=[]
    for url in urls:
        parsed=urlsplit(url)
        host=parsed.hostname or ''
        if not host or parsed.username is not None or parsed.password is not None:
            result['clarify'].append('invalid_url')
        hosts.append(next((ALIASES[k] for k in ALIASES if '.' in k and (host==k or host.endswith('.'+k))), 'web'))
    # Ignore quoted query contents and handles during platform and action matching.
    quoted=re.compile(r'[“「"]([^”」"]+)[”」"]')
    if quoted.search(clean) and re.search('搜索|检索|查找|搜|find|search',clean):available.add('query')
    clean=quoted.sub(' ',clean)
    masked=re.sub(r'@[a-z0-9_.]+',' ',clean)
    words=list(PLATFORM_WORD.finditer(masked))
    mentioned=list(dict.fromkeys(ALIASES[m[0]] for m in words))
    if len(mentioned)>1 and 'web' in mentioned:mentioned.remove('web')
    if hosts and mentioned==['web']:mentioned=[]
    selected=list(dict.fromkeys(mentioned+hosts))
    if platform:
        explicit=canonical(platform)
        if selected and selected!=[explicit]:result['clarify'].append('platform_conflict')
        selected=[explicit]
    if not selected:
        if re.search('论文|文献|财报|公司公告|研报|原件比对|比对原件|学术|勘误|引文核验|多语种检索|历史存档|证据图谱|历史快照|通用网页|批量读取|静态遍历|本地|复算|竞争假说',clean):selected=['generic']
        else:result['clarify'].append('platform')
    if len(re.findall(r'(?<![a-z0-9_])@[a-z0-9_.]+',clean))>1:result['clarify'].append('split_objects')
    if len(urls)>1 or (urls and len(selected)>1):result['clarify'].append('split_objects')
    if len(selected)>1 and (failed or target or available-BOUNDARY_FACTS-{'query','yt-dlp'} or '@' in clean):result['clarify'].append('split_inputs')
    if len(selected)>1 and len(list(ACTION_WORD.finditer(PLATFORM_WORD.sub(' ',masked))))>1:result['clarify'].append('split_intents')
    if len(selected)>6:result['clarify'].append('split_platforms')
    if result['clarify']:return result
    if urls:available.add('url')
    if re.search(r'(?<![a-z0-9_.])@[a-z0-9_][a-z0-9_.]{0,29}(?![a-z0-9_.])',clean):available.add('username')
    if re.search('登录后|需要登录|要求登录|登录墙|请先登录|login.required',clean):available.add('login-required')
    if re.search('验证码|安全验证|captcha',clean):available.add('captcha')
    if re.search('限流|请求过于频繁|http.?429',clean):available.add('rate-limited')
    if re.search('拒绝访问|权限不足|http.?40[13]',clean):available.add('access-denied')
    if re.search('付费墙|paywall',clean):available.add('paywall')
    direct=bool(re.search('(?:只|仅)(?:用|要|查|搜|使用|允许)?(?:平台)?(?:原生|站内|官方|源站)|不要索引|不用索引|禁止索引|不走索引|native.only',clean))
    result['source_policy']='direct_only' if direct else 'native_first'
    action_text=PLATFORM_WORD.sub(' ',masked)
    if '只搜站内' in clean:action_text=action_text.replace('只搜站内','搜索')
    if not urls and 'query' not in available:
        term=re.search(r'(?:搜一下|搜索|搜搜|查找|检索|搜(?!索|搜|一下)|find\b|search\b)\s*(?:一下|关于|上的|上)?\s*([^,。;、!?]*)',action_text)
        if term:
            value=term[1].strip()
            if value and not re.fullmatch(r'(?:工作机会|招聘|地点|关键词|关键字|内容|笔记|文章|教程|用户|账号|帖子|视频|职位|岗位|仓库|论文|产品|站内|一下|关键词搜索)',value) and not re.match(r'(?:并|再|然后|和|及|只查|不要|不用|仅|取评论|查看)',value):
                available.add('query')
    for scope in selected:
        if scope not in scopes(data):
            result['clarify'].append('unregistered_platform:'+scope);continue
        cards=[c for c in data['cards'] if c['role']=='candidate' and c['scope'] in ('*',scope)]
        supported={k for c in cards for k in c['needs']}
        needs=language_needs(scope,action_text,available,supported)
        if urls and scope in ('instagram','x'):
            handle=urlsplit(urls[0]).path.strip('/')
            if re.fullmatch(r'[a-z0-9_.]{1,30}',handle) and handle not in ('home','explore','accounts','search','login','direct','stories','i','reels','reel','p'):
                available.add('username')
                if needs==['read']:needs=['profile']
        if scope=='bilibili' and '弹幕情绪' in action_text and 'danmaku' in needs:
            needs.append('dm-sentiment')
        if scope=='v2ex' and urls and needs==['body'] and re.match(r'/member/[^/]+/?$',urlsplit(urls[0]).path):needs=['profile']
        if not needs:result['clarify'].append('action:'+scope);continue
        context=clean+' '+(' '.join(urlsplit(u).netloc+urlsplit(u).path for u in urls))
        targets={n:target or object_for(scope,n,context,cards) for n in needs}
        if 'danmaku' in needs and scope=='bilibili' and targets['danmaku']=='video' and 'cid' not in available and 'url' in available:
            if 'metadata' not in needs:needs.insert(0,'metadata');targets['metadata']='video'
        route=plan(data,scope,needs,available,target,multiple,failed=failed,targets=targets,direct=direct)
        route['have']=sorted(available)
        route['failed']=list(failed)
        for lane in route['requirements']:
            n=lane['need'];lane['object']=targets.get(n,target)
            if direct and lane['choices'] and not any(x['direct_supported'] for x in lane['choices']):lane['reason']='direct_not_verified'
            if n=='danmaku' and 'cid' not in available and 'metadata' in needs:lane['depends_on'].append('metadata')
            if n=='sample' and 'comments' in needs:lane['depends_on'].append('comments')
            if 'url' not in available and n in ('body','read','roots','comments','job'):
                lane['depends_on'] += [k for k in ('search','discovery','jobs') if k in needs]
            best=next((x for x in lane['choices'] if x['path']==lane['first']),None)
            if not best and lane['state']=='waiting_input':
                lane['missing_options']=[x['missing'] for x in lane['choices'] if not x['blocked_by_facts']]
            if best:lane['verify']=best['verify']
            lane.setdefault('action',{'candidate':'verify_contract','manual_gap':'manual_review','waiting_input':'supply_missing','blocked_by_facts':'stop','recheck_required':'review_version'}[lane['state']])
            if lane['state']=='blocked_by_facts' and not available&BOUNDARY_FACTS and all('previous_failure' in x['blocked_by_facts'] for x in lane['choices']+lane['unavailable']):
                lane.update(reason='alternatives_exhausted',action='report_gap')
        route['order']=list(ordered(route['requirements']))
        route['next_steps']=next_steps(route['requirements'],{l['need'] for l in route['requirements']})
        for step in route['next_steps']:
            result['next_steps'].append(dict(step,platform=scope))
        result['routes'].append(route)
    if result['clarify']:
        result.update(routes=[],next_steps=[]);return result
    result['state']='candidate' if all(l['state']=='candidate' for r in result['routes'] for l in r['requirements']) else 'gaps'
    return result


def plan(data,scope,keys,have=(),target='',multiple=False,finding='',gap='',*,failed=(),targets=None,direct=False):
    scope=canonical(scope)
    if scope not in scopes(data):raise ValueError('unknown platform')
    if finding and (finding not in FINDINGS or not gap.strip()):raise ValueError('finding requires --gap')
    needs=expand([*keys,*FINDINGS.get(finding,[])],multiple);available=(facts(have)-_RUNTIME_ONLY)|runtime_facts();lanes=[]
    if any(not re.fullmatch('[a-z][a-z0-9-]{0,45}',n) for n in needs):raise ValueError('invalid need')
    if any(not re.fullmatch('[a-z][a-z0-9-]{0,63}',x) for x in available):raise ValueError('invalid have')
    excluded=set()
    for failure in failed:
        key,sep,path=failure.partition('=')
        if not sep or key not in needs or not any(c['path']==path and eligible(c,scope,key,available,(targets or {}).get(key,target)) for c in data['cards']):
            raise ValueError('expected --failed NEED=registered/path for this object')
        excluded.add((key,path))
    for need in needs:
        obj=(targets or {}).get(need,target)
        options=[x for c in data['cards'] if (x:=eligible(c,scope,need,available,obj)) is not None]
        options.sort(key=lambda x:(bool(x['blocked_by_facts']),bool(x['missing']),x['scope']=='*',x['priority'],x['path']))
        for option in options:
            if direct and not option['direct_supported']:option['blocked_by_facts'].append('direct_not_verified')
            if (need,option['path']) in excluded:option['blocked_by_facts'].append('previous_failure')
        choices=[];unavailable=[]
        for option in options:
            path=option['path']
            assessment=st.assess(ROOT,path,action=need,probe=False)
            if assessment['status']!='READY':
                unavailable.append({**assessment,'path':path,'action':need,
                                    'blocked_by_facts':option['blocked_by_facts']})
                continue
            fact=_ADAPTER_FACTS.get(path)
            if fact:
                for entry in [option,*option['input_alternatives']]:
                    if fact in entry['missing']:entry['missing'].remove(fact)
            option['status']='READY'
            choices.append(option)
        provided=[x for x in choices if not x['missing'] and not x['blocked_by_facts']]
        ready=[x for x in provided if x['history'] not in ('conflict_help_only','version_changed')]
        state='candidate' if ready else ('blocked_by_facts' if options and all(x['blocked_by_facts'] for x in options) else ('waiting_input' if options else 'manual_gap'))
        if provided and not ready:state='recheck_required'
        parents=[k for k in PARENTS.get(need,()) if k in needs]
        lane={'need':need,'state':state,'depends_on':parents,'first':ready[0]['path'] if ready else None,'choices':choices,'unavailable':unavailable,'review_only':[] if BOUNDARY_FACTS&available else discover(data,scope,need,obj),'direct':direct,'rule':'同一互斥组单次只运行一个；互补输出合并到同一任务；停止条件逐项验收'}
        if state=='waiting_input' and not any(not x['blocked_by_facts'] for x in choices):
            lane['reason']='replan_on_trusted_host' if rt.restricted() else 'adapter_unavailable'
            lane['action']='review_runtime'
        lanes.append(lane)
    steps=next_steps(lanes,set(needs));clean=[]
    for lane in lanes:
        lane.pop('_first_card',None);clean.append(lane)
    return {'skill':data['skill'],'platform':scope,'object':target,'gap_id':gap,'finding':finding,'order':list(ordered(clean)),'next_steps':steps,'requirements':clean,'runtime_facts':sorted(runtime_facts()),'host':host_info(),'executed':False,'accepted':False}


def replan(result,records):
    """Re-evaluate observations without inferring new input facts or executing."""
    if len(result['routes'])!=1:raise ValueError('split the request by platform/object before --records')
    route=result['routes'][0]
    if not isinstance(records,list) or any(not isinstance(r,dict) or not isinstance(r.get('object_id',''),str) for r in records):raise ValueError('receipt array required')
    if len({r.get('object_id') for r in records if r.get('object_id')})>1:raise ValueError('split receipts by object')
    if any(r.get('platform',route['platform'])!=route['platform'] for r in records):raise ValueError('receipt platform mismatch')
    checked=check(route,records)
    route['check']=checked
    route['next_steps']=checked['next_steps']
    result['next_steps']=[dict(step,platform=route['platform']) for step in checked['next_steps']]
    result['state']='fields_complete' if checked['format_complete'] else 'gaps'
    return result


def check(route,records):
    needs={r['need'] for r in route['requirements']}
    if not isinstance(records,list):raise ValueError('array required')
    entries={}
    for row in records:
        if not isinstance(row,dict) or not isinstance(row.get('need'),str) or row['need'] not in needs or row['need'] in entries:raise ValueError('unknown or duplicate need')
        entries[row['need']]=row
    gaps={};partial=[];review_records=[];by_need={x['need']:x for x in route['requirements']}
    for lane in route['requirements']:
        n=lane['need'];row=entries.get(n,{})
        possible={x['path'] for x in lane['choices'] if not x['missing'] and not x['blocked_by_facts'] and x['history'] not in ('conflict_help_only','version_changed')}
        if lane['state']!='candidate' or not possible:gaps[n]=lane['state'];continue
        if not row:gaps[n]='not_observed';continue
        if row.get('state')!='observed' or row.get('boundary') or row.get('http_status') in (401,403,429) or facts([str(row.get('stop_reason',''))]) & BOUNDARY_FACTS:
            gaps[n]='absent_or_bounded';review_records.append(n);continue
        if row.get('method') not in ('public_read','local_analysis') or row.get('script') not in possible:gaps[n]='no_business_receipt';continue
        if row.get('target_match') is not True or row.get('kind')!=n or not all(isinstance(row.get(k),str) and row[k].strip() for k in ('locator','scope','receipt','source','object_id')):gaps[n]='target_or_locator';continue
        if route['gap_id'] and (row.get('gap_id')!=route['gap_id'] or row.get('new_evidence') is not True):gaps[n]='new_evidence_needed';continue
        if lane.get('direct') and row.get('scope')!='site':gaps[n]='non_native_source';continue
        if n in ('roots','replies','sample','danmaku','dm-segments'):
            if type(row.get('count')) is not int or row['count']<=0:gaps[n]='empty_sample';continue
            if type(row.get('complete')) is not bool:gaps[n]='coverage_unknown';continue
            if row['complete'] and (row.get('has_more') is not False or row.get('stop_reason') not in ('exhausted','end','no_more','last_page')):gaps[n]='pagination_unproven';continue
            if not row['complete']:partial.append(n)
        if n=='replies' and row.get('parent_linked') is not True:gaps[n]='parent_link_missing'
        if n in ('frames','audio','captions','danmaku') and not row.get('timecode'):gaps[n]='timecode_missing'
        if n in ('frames','audio') and {'frames','audio'}<=needs and row['object_id']!=entries.get('frames' if n=='audio' else 'audio',{}).get('object_id'):gaps[n]='media_mismatch'
        if n=='sample' and (type(row.get('denominator')) is not int or row['denominator']<row['count'] or not all(row.get(k) for k in ('dedup_key','limitations'))):gaps[n]='sample_scope_missing'
        if n=='merge':
            refs=row.get('input_receipts')
            if (type(row.get('inputs')) is not int or row['inputs']<2 or not row.get('dedup_key') or not isinstance(refs,list) or not all(isinstance(x,str) and x.strip() for x in refs) or len(set(refs))!=row['inputs'] or len(refs)!=row['inputs'] or row['receipt'] in refs):gaps[n]='insufficient_merge_inputs'
        if n=='numeric' and not all(row.get(k) for k in ('formula','input_locators','unit')):gaps[n]='missing_calculation_basis'
        if n=='table' and not all(row.get(k) for k in ('page','column','unit')):gaps[n]='missing_table_basis'
    blocked={}
    for batch in ordered(route['requirements']):
        for need in batch:
            parents=by_need[need]['depends_on'];failed=[x for x in parents if x in gaps]
            if failed:blocked[need]=failed;gaps.setdefault(need,'upstream_gap');continue
            if not parents or need in gaps:continue
            row=entries[need];refs=row.get('input_receipts')
            if not isinstance(refs,list) or not all(isinstance(x,str) and x.strip() for x in refs):gaps[need]='input_receipts_missing';continue
            if any(entries[x]['receipt'] not in refs for x in parents):gaps[need]='upstream_receipt_mismatch'
            elif row['receipt'] in refs:gaps[need]='self_reference'
            elif any(entries[x]['object_id']!=row['object_id'] for x in parents):gaps[need]='upstream_object_mismatch'
            elif need in ('merge','sample','dm-merge') and any(x in partial for x in parents):
                if row.get('complete') is True:gaps[need]='coverage_overclaim'
                else:partial.append(need)
    withheld=sorted(set(review_records)|{k for k in gaps if k in entries})
    steps=next_steps(route['requirements'],set(gaps),withheld)
    if any(r.get('boundary') or r.get('http_status') in (401,403,429) or facts([str(r.get('stop_reason',''))]) & BOUNDARY_FACTS for r in records):
        local={x['path'] for lane in route['requirements'] for x in lane['choices'] if x.get('local_only') or any('local-media' in m['requires'] for m in x['input_modes']) and not x['missing']}
        steps=[step for step in steps if step['script'] in local]
    return {'format_complete':not gaps,'partial':sorted(set(partial)-set(gaps)),'gaps':gaps,'blocked_by':blocked,'review_records':withheld,'next_steps':steps,'fields_only':True,'accepted':False,'executed':False}


def explain(data,path,route):
    card=next((c for c in data['cards'] if c['path']==path),None)
    if card is None:raise ValueError('unknown registered path')
    reasons={}
    for lane in route['requirements']:
        choice=next((x for x in lane['choices'] if x['path']==path),None)
        if card['role']!='candidate':reason='role:'+card['role']
        elif lane['need'] not in card['needs']:reason='different_need'
        elif card['scope'] not in (route['platform'],'*'):reason='different_platform'
        elif choice is None:
            unavailable=next((x for x in lane['unavailable'] if x['path']==path),None)
            reason=(unavailable['status']+':'+unavailable['reason']) if unavailable else 'different_object'
        elif choice['blocked_by_facts']:reason='blocked:'+','.join(choice['blocked_by_facts'])
        elif choice['missing']:reason='missing:'+','.join(choice['missing'])
        elif choice['history'] in ('version_changed','conflict_help_only'):reason='recheck_required'
        elif lane['first']==path:reason='first_candidate'
        else:reason='compatible_alternative'
        reasons[lane['need']]=reason
    return {'path':path,'role':card['role'],'category':card['category'],'trigger':card['trigger'],'verify':card['verify'],'failure_branches':card['failure_branches'],'reasons':reasons,'executed':False}


def render_catalog(data):
    lines=['# 全量脚本分类与工作合同','',f"登记版本：{data['skill']}；共 {len(data['cards'])} 个逐路径合同。由 `capabilities/registry.json` 确定性生成。",'',
           '## 选型规则','',
           '- `candidate` 可规划；其他角色是审卡、诊断、父模块支持、控制器阶段或维护步骤，不是独立业务候选。',
           '- 每条记录显示输入模式、需要、输出、脚本依赖、排除事实、互斥组和失败处理；边界不能升级为“空”。',
           '- 每个 SHA-256 绑定仓内脚本字节；变更须先审代码/合同，再由 audit 报漂移并显式更新。',
           '- 计划不执行网络或脚本，执行证据须读取实际回执。','']
    grouped={}
    for c in sorted(data['cards'],key=lambda x:(x['role'],x['category'],x['path'])):grouped.setdefault(c['role'],[]).append(c)
    for role in ('candidate','manual','review','diagnostic','support','internal','maintenance'):
        lines += [f"## {role}（{len(grouped.get(role,[]))}）",'']
        for c in grouped.get(role,[]):
            target=','.join(c['target']) or '通用/未限定'
            needs=','.join(c['needs']) or '无独立业务 need'
            modes='；'.join(m['name']+'['+','.join(m['requires'])+']' for m in c['input_modes'])
            outs='；'.join(o['kind']+' '+o['schema']+' @ '+o['locator'] for o in c['outputs'])
            deps='；'.join(c['dependencies']['local_scripts']+['输入:'+x.removeprefix('input:') for x in c['dependencies']['optional']]) or '无本地脚本依赖'
            excludes=','.join(c['exclude_facts']) or '无专属排除；通用边界仍作用于联网卡'
            group=c['exclusive_group'] or '无'
            fails='；'.join(k+': '+v for k,v in c['failure_branches'].items())
            lines += [f"### `{c['path']}`",'',f"- **Category / scope / role**：`{c['category']}` / `{c['scope']}` / `{role}`；target：`{target}`。",
                      f"- **职责与触发**：{c['purpose']}；{c['trigger']}",
                      f"- **Needs / input modes**：`{needs}`；{modes}" + ('；--source direct：'+','.join(c['direct_needs']) if c.get('direct_needs') else ''),
                      f"- **Outputs**：{outs}",f"- **Dependencies**：`{deps}`；exclusive group：`{group}`",
                      f"- **Exclude facts**：`{excludes}`；local_only：`{str(c['local_only']).lower()}",
                      f"- **Failure branches**：{fails}",f"- **验收 / history**：{c['verify']}；`{c['history']}`；SHA-256 `{c['sha256']}`。",'']
    return ('\n'.join(lines)).encode('utf-8')


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=['audit','list','show','plan','check','explain','catalog','route']);ap.add_argument('--platform',default='');ap.add_argument('--object',default='');ap.add_argument('--need',nargs='+',default=[]);ap.add_argument('--have',nargs='+',default=[]);ap.add_argument('--multiple',action='store_true');ap.add_argument('--path');ap.add_argument('--gap',default='');ap.add_argument('--finding',choices=sorted(FINDINGS),default='');ap.add_argument('--out',default='capabilities/SCRIPT_CATALOG.md');ap.add_argument('--catalog-check',action='store_true')
    ap.add_argument('--text',help='short task description, no secrets')
    ap.add_argument('--failed',action='append',default=[],metavar='NEED=PATH')
    ap.add_argument('--records',action='store_true',help='route: replan one object from a JSON receipt array on stdin')
    a=ap.parse_args(argv)
    try:
        data=load();report=audit(data);out=report;code=0 if report['ok'] else 2
        if a.records and a.command!='route':raise ValueError('--records requires route')
        if a.text is not None and a.command!='route':raise ValueError('--text requires route')
        if report['ok'] and a.command=='route':
            if not a.text or a.need or a.finding or a.path:raise ValueError('route requires --text instead of --need/--finding/--path')
            out=route_text(data,a.text,a.have,a.platform,a.object,a.failed,a.multiple)
            if a.records:replan(out,json.load(sys.stdin))
            code=0 if out['state'] in ('candidate','fields_complete') else 2
        elif report['ok'] and a.command=='list':out={'aliases':ALIASES,'intent_terms':INTENTS,'scopes':sorted(scopes(data)),'needs':sorted({n for c in data['cards'] for n in c['needs']}),'categories':sorted({c['category'] for c in data['cards']}),'review_facets':sorted({n for c in data['cards'] if c['role']=='manual' for n in c['facets']}),'recipes':RECIPES,'findings':FINDINGS,'runtime_facts':sorted(runtime_facts()),'host':host_info()}
        elif report['ok'] and a.command=='show':
            matches=[c for c in data['cards'] if c['path']==a.path]
            if len(matches)!=1:raise ValueError('use exact registered relative path')
            out=matches[0]
        elif report['ok'] and a.command=='catalog':
            generated=render_catalog(data)
            destination=Path(a.out)
            if not destination.is_absolute():destination=ROOT/destination
            if a.catalog_check:
                same=destination.is_file() and destination.read_bytes()==generated
                out={'ok':same,'path':str(destination),'cards':len(data['cards']),'sha256':hashlib.sha256(generated).hexdigest()}
                code=0 if same else 2
            else:
                destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(generated)
                out={'ok':True,'path':str(destination),'cards':len(data['cards']),'sha256':hashlib.sha256(generated).hexdigest()}
        elif report['ok'] and a.command in ('plan','check','explain'):
            out=plan(data,a.platform or 'generic',a.need,a.have,a.object,a.multiple,a.finding,a.gap,failed=a.failed)
            if a.command=='explain':out=explain(data,a.path,out)
            elif a.command=='check':out=check(out,json.load(sys.stdin));code=0 if out['format_complete'] else 2
            elif any(x['state']!='candidate' for x in out['requirements']):code=2
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:out={'ok':False,'error':str(exc),'accepted':False};code=2
    print(json.dumps(out,ensure_ascii=False,indent=2));return code


if __name__=='__main__':sys.exit(main())
