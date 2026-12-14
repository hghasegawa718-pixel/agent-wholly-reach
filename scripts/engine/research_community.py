"""Per-run optional community-source consent and executor admission checks.

Pure state helpers: no network, browser, login, credentials or background work.
This checks declared executor actions; it cannot control an arbitrary browser/tool
invoked outside the research runtime.
"""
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


import hashlib
import ipaddress
import re
import time
import unicodedata
from urllib.parse import parse_qsl, unquote, urlsplit
import uuid


PLATFORMS = (
    {'id': 'douyin', 'label': '抖音', 'domains': ('douyin.com', 'iesdouyin.com', 'amemv.com')},
    {'id': 'xiaohongshu', 'label': '小红书', 'domains': ('xiaohongshu.com', 'xhslink.com')},
    {'id': 'tieba', 'label': '贴吧', 'domains': ('tieba.baidu.com', 'tieba.com')},
    {'id': 'bilibili', 'label': '哔哩哔哩', 'domains': ('bilibili.com', 'b23.tv', 'bili.com')},
    {'id': 'weibo', 'label': '微博', 'domains': ('weibo.com', 'weibo.cn', 't.cn')},
    {'id': 'x', 'label': 'X', 'domains': ('x.com', 'twitter.com', 't.co')},
    {'id': 'youtube', 'label': 'YouTube', 'domains': ('youtube.com', 'youtu.be', 'youtube-nocookie.com')},
    {'id': 'tiktok', 'label': 'TikTok', 'domains': ('tiktok.com',)},
    {'id': 'tumblr', 'label': 'Tumblr', 'domains': ('tumblr.com',)},
    {'id': 'instagram', 'label': 'Instagram', 'domains': ('instagram.com', 'instagr.am')},
    {'id': 'facebook', 'label': 'Facebook', 'domains': ('facebook.com', 'fb.com', 'fb.watch')},
    {'id': 'reddit', 'label': 'Reddit', 'domains': ('reddit.com', 'redd.it', 'redditmedia.com', 'redditstatic.com', 'redditusercontent.com')},
)
BASE_PLATFORMS = PLATFORMS
MANDATORY_SOURCE_IDS = (
    'wechat_official', 'wechat_channels', 'kuaishou', 'bilibili_dynamic',
    'bilibili_article', 'bilibili_danmaku', 'zhihu', 'douban_group',
    'qq_channel', 'dianping_meituan', 'amap_baidu_map', 'xianyu',
    'taobao_jd', 'smzdm', 'ctrip_mafengwo', 'fliggy',
)
MANDATORY_SOURCES = (
    {'id': 'wechat_official', 'label': '微信公众号与微信搜一搜', 'domains': ('mp.weixin.qq.com', 'weixin.qq.com')},
    {'id': 'wechat_channels', 'label': '微信视频号', 'domains': ('channels.weixin.qq.com', 'finder.video.qq.com')},
    {'id': 'kuaishou', 'label': '快手', 'domains': ('kuaishou.com', 'chenzhongtech.com')},
    {'id': 'bilibili_dynamic', 'label': 'B站动态', 'domains': ('t.bilibili.com',)},
    {'id': 'bilibili_article', 'label': 'B站专栏', 'domains': ('bilibili.com',)},
    {'id': 'bilibili_danmaku', 'label': 'B站弹幕', 'domains': ('bilibili.com',)},
    {'id': 'zhihu', 'label': '知乎', 'domains': ('zhihu.com',)},
    {'id': 'douban_group', 'label': '豆瓣小组', 'domains': ('douban.com',)},
    {'id': 'qq_channel', 'label': 'QQ频道', 'domains': ('qchannel.qq.com', 'qq.com')},
    {'id': 'dianping_meituan', 'label': '大众点评与美团', 'domains': ('dianping.com', 'meituan.com')},
    {'id': 'amap_baidu_map', 'label': '高德与百度地图', 'domains': ('amap.com', 'baidu.com')},
    {'id': 'xianyu', 'label': '闲鱼', 'domains': ('goofish.com', '2.taobao.com')},
    {'id': 'taobao_jd', 'label': '淘宝与京东', 'domains': ('taobao.com', 'jd.com')},
    {'id': 'smzdm', 'label': '什么值得买', 'domains': ('smzdm.com',)},
    {'id': 'ctrip_mafengwo', 'label': '携程与马蜂窝', 'domains': ('ctrip.com', 'mafengwo.cn')},
    {'id': 'fliggy', 'label': '飞猪', 'domains': ('fliggy.com', 'travel.taobao.com')},
)
PLATFORMS = BASE_PLATFORMS + MANDATORY_SOURCES
BASE_PLATFORM_IDS = tuple(p['id'] for p in BASE_PLATFORMS)
ALL_PLATFORM_IDS = tuple(p['id'] for p in PLATFORMS)
PLATFORM_IDS = ALL_PLATFORM_IDS
LEGACY_PLATFORM_IDS = PLATFORM_IDS[:7]
GROUPS = (
    {'id': 'domestic', 'label': '国内社交平台', 'platforms': ['douyin', 'xiaohongshu', 'tieba', 'bilibili', 'weibo']},
    {'id': 'international', 'label': '国外社交平台', 'platforms': ['x', 'youtube', 'tiktok', 'tumblr', 'instagram', 'facebook', 'reddit']},
)
GROUP_CHOICES = ('domestic', 'international', 'both', 'neither')
ANSWER_CHOICES = GROUP_CHOICES + ('accepted', 'declined', 'unanswered')
ALIASES = {p['id']: p['id'] for p in PLATFORMS}
ALIASES.update({p['label'].casefold(): p['id'] for p in PLATFORMS})
ALIASES.update({p['id'].replace('_', '-'): p['id'] for p in MANDATORY_SOURCES})
ALIASES.update({'b站': 'bilibili', 'bilibili': 'bilibili', 'twitter': 'x', '推特': 'x',
                '小紅書': 'xiaohongshu', '貼吧': 'tieba', '抖音': 'douyin', 'instragram': 'instagram',
                '脸书': 'facebook', '臉書': 'facebook', '汤不热': 'tumblr', '红迪': 'reddit'})
STATUSES = ('pending', 'accepted', 'declined', 'unanswered')
ACCESS_STATUSES = ('login_required', 'captcha', 'unavailable', 'user_ready', 'not_needed')
ANSWER_SOURCES = ('host_prompt', 'local_dashboard', 'cli')
READ_WEB_KEYS = {'search_query', 'open', 'find', 'click', 'screenshot', 'image_query', 'response_length'}
READ_WEB_KINDS = {'web_run', 'search', 'read', 'extract', 'verify'}
SOCIAL_WRITES = {'post', 'publish', 'like', 'unlike', 'comment', 'reply', 'dm', 'follow', 'unfollow',
                 'retweet', 'repost', 'subscribe', 'unsubscribe', 'send_message', 'direct_message'}
_NO_PROMPT = object()
_URL_FIELDS = {'ref_id', 'url', 'uri', 'href', 'target_url', 'source_url'}


def question_binding(question):
    return hashlib.sha256(question.encode('utf-8')).hexdigest()


def normalize_platform(value):
    if not isinstance(value, str):
        raise ValueError('Community platform must be a known platform ID or name')
    key = unicodedata.normalize('NFKC', value).strip().casefold()
    if key not in ALIASES:
        raise ValueError('Unknown community platform')
    return ALIASES[key]


def normalize_platforms(values):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError('Choose one or more offered community platforms')
    selected = {normalize_platform(v) for v in values}
    return [p for p in PLATFORM_IDS if p in selected]


def _url_details(value):
    """Classify the real authority independently of whether its URL is admissible.

    urllib intentionally strips some controls, while browsers also treat raw
    backslashes as separators. Inspect original bytes before either behavior can
    make an ambiguous action look ordinary. Host normalization is for admission
    only: the executor never receives a rewritten URL or an automatic retry.
    """
    result = {'platform': None, 'host': None, 'unsafe': None}
    if not isinstance(value, str):
        return result
    unsafe = ('ambiguous_url_characters' if '\\' in value or any(
        unicodedata.category(c) in ('Cc', 'Cf') or c.isspace() for c in value) else None)
    try:
        bare_host_port = bool(re.match(r'^[^/?#]*\.[^/?#]*:[0-9]+(?:[/?#]|$)', value)) and '://' not in value
        has_scheme = bool(re.match(r'^[a-z][a-z0-9+.-]*:', value, re.I)) and not bare_host_port
        parsed = urlsplit(value if has_scheme or value.startswith('//') else '//' + value)
        host = parsed.hostname or ''
        # Special-scheme browser hosts percent-decode before IDNA processing.
        # Forbidden decoded delimiters/control characters remain inadmissible.
        host = unicodedata.normalize('NFKC', unquote(host, encoding='utf-8', errors='strict'))
        if not host or any(c.isspace() or unicodedata.category(c) in ('Cc', 'Cf')
                           or c in '/\\?#@[]%' for c in host):
            return {**result, 'unsafe': unsafe or 'invalid_url_authority'}
        if ':' in host:
            host = str(ipaddress.IPv6Address(host))
        else:
            host = host.encode('idna').decode('ascii').casefold().rstrip('.')
        result['host'] = host
        for p in PLATFORMS:
            if any(host == d or host.endswith('.' + d) for d in p['domains']):
                result['platform'] = p['id']
                break
        # Host classification must happen before rejecting user info: otherwise
        # public@weibo.com could silently take the ordinary-research branch.
        if parsed.username is not None or parsed.password is not None:
            unsafe = unsafe or 'userinfo_url_not_allowed'
        if has_scheme and parsed.scheme.casefold() not in ('http', 'https'):
            unsafe = unsafe or 'public_http_url_required'
        try:
            parsed.port
        except ValueError:
            unsafe = unsafe or 'invalid_url_authority'
        return {**result, 'unsafe': unsafe}
    except (ValueError, UnicodeError):
        return {**result, 'unsafe': unsafe or 'invalid_url_authority'}


def platform_for_url(value):
    """Return the actual normalized host's platform, even for a rejected URL."""
    return _url_details(value)['platform']


def _looks_like_url(value):
    return bool(re.match(r'^[a-z][a-z0-9+.-]*:', value, re.I) or value.startswith('//')
                or re.match(r'^[^/?#\s]*\.[^/?#\s]+', value))


def _action_url_issue(action):
    if action.get('capability') in ('local', 'local_read'):
        return None
    def inspect(value, key=None):
        if isinstance(value, dict):
            for field, item in value.items():
                issue = inspect(item, field)
                if issue:
                    return issue
        elif isinstance(value, (list, tuple)):
            for item in value:
                issue = inspect(item, key)
                if issue:
                    return issue
        elif isinstance(value, str):
            if key in _URL_FIELDS or key == 'domains':
                if '\\' in value or any(unicodedata.category(c) in ('Cc', 'Cf') for c in value):
                    return 'ambiguous_url_characters'
                if _looks_like_url(value):
                    issue = _url_details(value)['unsafe']
                    if issue:
                        return issue
                else:
                    # Encoded whole-URL syntax is not a provider reference ID.
                    # Do not rewrite it into a URL on the caller's behalf.
                    decoded = unquote(value)
                    if decoded != value and _looks_like_url(decoded):
                        return 'encoded_url_syntax_not_allowed'
            # URLs embedded in queries/other payload fields still carry their
            # actual authority; reject credential-bearing or ambiguous targets.
            for candidate in re.findall(r'(?:https?://|//)[^\s<>\"\']+', value, re.I):
                issue = _url_details(candidate)['unsafe']
                if issue:
                    return issue
        return None
    return inspect(action.get('payload', {}))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _text_targets(text):
    # Include URL/domain filters, site: targeting, encoded URLs and platform names
    # in search queries. A bare X is deliberately insufficient (a common variable).
    text = unicodedata.normalize('NFKC', text)
    for _ in range(2):
        decoded = unquote(text)
        if decoded == text:
            break
        text = decoded
    targets = set()
    folded = text.casefold()
    # Parse complete host candidates before looking for natural platform names.
    # A misleading youtube.com.evil.example host is not a YouTube target.
    for candidate in re.findall(r'(?:https?://|//)[^\s<>\"\']+', folded):
        platform = platform_for_url(candidate.rstrip('.,;)]}'))
        if platform:
            targets.add(platform)
    domains = list(re.finditer(r'(?<![\w@.-])(?:[\w-]+\.)+[\w-]+\.?', folded))
    for candidate in domains:
        platform = platform_for_url(candidate.group())
        if platform:
            targets.add(platform)
    names_text = re.sub(r'(?:https?://|//)[^\s<>\"\']+', ' ', folded)
    names_text = re.sub(r'(?<![\w@.-])(?:[\w-]+\.)+[\w-]+\.?', ' ', names_text)
    for p in PLATFORMS:
        names = [k for k, pid in ALIASES.items() if pid == p['id'] and len(k) > 1]
        for name in names:
            if (re.search(r'(?<![a-z0-9_])' + re.escape(name) + r'(?![a-z0-9_])', names_text)
                    if name.isascii() else name in names_text):
                targets.add(p['id'])
    if re.search(r'\b(?:on|from|browse|search)\s+x\b|\bx\s*(?:平台|帖子|貼文|上|上的)', names_text):
        targets.add('x')
    return targets


def action_platforms(action):
    """Classify declared targets, including opaque references with explicit IDs.

    Local evidence rereads do not contact a community platform. An adapter using
    opaque provider reference IDs must preserve community_platforms on the action.
    """
    if action.get('capability') in ('local', 'local_read'):
        return []
    explicit = action.get('community_platforms')
    targets = set(normalize_platforms(explicit)) if explicit is not None else set()
    if action.get('capability') not in ('local', 'local_read'):
        for value in _strings(action.get('payload', {})):
            targets.update(_text_targets(value))
    return [p for p in PLATFORM_IDS if p in targets]



def explicit_platforms_from_question(question):
    """Return explicitly named platforms, or an empty list for broad questions.

    A standing 28-source mandate is background consent. It must not expand a
    question that names a finite platform list, whether one platform or seven.
    Broad words ("all platforms", "comprehensive", "all known") keep the full
    standing scope.
    """
    text = str(question or '')
    broad = ('所有平台', '全部平台', '各平台', '全平台', '不限于', '综合', '所有已知')
    if any(token in text for token in broad):
        return []
    tokens = {}
    for entry in PLATFORMS:
        pid = entry['id']
        label = str(entry.get('label') or '')
        tokens[pid.lower()] = pid
        if len(label) > 1:
            tokens[label.casefold()] = pid
    tokens.update({
        '视频号': 'wechat_channels', '微信视频号': 'wechat_channels',
        '公众号': 'wechat_official', '微信公众号': 'wechat_official', '微信搜一搜': 'wechat_official',
        '推特': 'x', 'twitter': 'x',
        'b站': 'bilibili', 'B站': 'bilibili', 'bilibili': 'bilibili',
        '高德地图': 'amap_baidu_map', '高德': 'amap_baidu_map', '百度地图': 'amap_baidu_map', 'amap': 'amap_baidu_map',
        '大众点评': 'dianping_meituan', '美团': 'dianping_meituan', 'dianping': 'dianping_meituan', 'meituan': 'dianping_meituan',
        '马蜂窝': 'ctrip_mafengwo', '携程': 'ctrip_mafengwo', 'mafengwo': 'ctrip_mafengwo', 'ctrip': 'ctrip_mafengwo',
        '淘宝': 'taobao_jd', '京东': 'taobao_jd', 'taobao': 'taobao_jd', 'jd': 'taobao_jd',
        '什么值得买': 'smzdm', 'smzdm': 'smzdm', '飞猪': 'fliggy', 'fliggy': 'fliggy',
        '知乎': 'zhihu', '豆瓣小组': 'douban_group', '豆瓣': 'douban_group',
        'qq频道': 'qq_channel', 'QQ频道': 'qq_channel', '闲鱼': 'xianyu', 'goofish': 'xianyu',
        '快手': 'kuaishou', '贴吧': 'tieba', '抖音': 'douyin', '小红书': 'xiaohongshu', '微博': 'weibo',
    })
    found = set()
    lowered = text.casefold()
    for token, pid in sorted(tokens.items(), key=lambda kv: -len(kv[0])):
        if token and token.casefold() in lowered:
            found.add(pid)
    order = [p['id'] for p in PLATFORMS]
    return [pid for pid in order if pid in found]

def new_consent(run_id, question):
    return {'schema': 'research-community-consent-v2', 'scope_version': 2,
            'selection_mode': 'platform_groups', 'group_choice': None, 'run_id': run_id,
            'question_sha256': question_binding(question), 'prompt_id': str(uuid.uuid4()),
            'status': 'pending', 'offered_platforms': list(BASE_PLATFORM_IDS), 'selected_platforms': [],
            'created_at': time.time(), 'answered_at': None, 'answer_source': None, 'access': {}}


def new_standing_consent(run_id, question):
    now = time.time()
    ids = list(PLATFORM_IDS)
    return {'schema': 'research-community-consent-v3', 'scope_version': 3,
            'selection_mode': 'standing_mandatory_sources', 'group_choice': 'all',
            'run_id': run_id, 'question_sha256': question_binding(question),
            'prompt_id': str(uuid.uuid4()), 'status': 'accepted',
            'offered_platforms': ids, 'selected_platforms': ids,
            'mandatory_source_ids': list(MANDATORY_SOURCE_IDS),
            'created_at': now, 'answered_at': now,
            'answer_source': 'standing_user_instruction', 'access': {}}


def set_standing_mandate(state, run_id=None, question_sha256=None):
    gate = state.get('community') or {}
    if gate.get('status') not in ('pending', 'accepted'):
        raise ValueError('Standing mandate requires an active run')
    if run_id is not None and run_id != state.get('run_id'):
        raise ValueError('Stale run cannot receive a standing mandate')
    if question_sha256 is not None and question_sha256 != question_binding(state.get('question', '')):
        raise ValueError('Stale question cannot receive a standing mandate')
    state.setdefault('community_history', []).append(dict(gate))
    state['community'] = new_standing_consent(state['run_id'], state['question'])
    return view(state)


def ensure_state(state):
    """Migrate old runtimes to pending, never infer consent from old actions."""
    changed = False
    if not state.get('run_id'):
        state['run_id'] = str(uuid.uuid4())
        changed = True
    if 'community' not in state:
        state['community'] = new_consent(state['run_id'], state['question'])
        changed = True
    gate = state['community']
    # A prior seven-platform approval never grows when this module gains new
    # platforms. The old prompt, selection and access evidence remain unchanged.
    schema = gate.get('schema')
    legacy = schema == 'research-community-consent-v1'
    standing = schema == 'research-community-consent-v3'
    offered = list(LEGACY_PLATFORM_IDS if legacy else (PLATFORM_IDS if standing else BASE_PLATFORM_IDS))
    valid_schema = schema in ('research-community-consent-v1', 'research-community-consent-v2',
                              'research-community-consent-v3')
    valid_scope = (legacy or standing or
                   (gate.get('scope_version') == 2 and gate.get('selection_mode') == 'platform_groups'))
    valid_standing = (not standing or (
        gate.get('scope_version') == 3 and gate.get('selection_mode') == 'standing_mandatory_sources'
        and gate.get('status') == 'accepted' and gate.get('group_choice') == 'all'
        and gate.get('answer_source') == 'standing_user_instruction'
        and gate.get('mandatory_source_ids') == list(MANDATORY_SOURCE_IDS)
        and gate.get('offered_platforms') == list(PLATFORM_IDS)
        and gate.get('selected_platforms') == list(PLATFORM_IDS)))
    if (not valid_schema or not valid_scope or not valid_standing
            or gate.get('run_id') != state['run_id']
            or gate.get('question_sha256') != question_binding(state['question'])
            or gate.get('status') not in STATUSES or gate.get('offered_platforms') != offered
            or not isinstance(gate.get('prompt_id'), str) or not gate['prompt_id']
            or not isinstance(gate.get('access'), dict)):
        raise ValueError('Community consent does not match this research run and question')
    selected = gate.get('selected_platforms')
    if (not isinstance(selected, list) or any(p not in offered for p in selected)
            or len(set(selected)) != len(selected)
            or (gate['status'] == 'accepted') != bool(selected)):
        raise ValueError('Invalid persisted community selection; do not infer permission')
    if not legacy and not standing:
        group_choice = gate.get('group_choice')
        if group_choice not in (*GROUP_CHOICES, 'custom', None):
            raise ValueError('Invalid persisted group choice')
        expected = (list(BASE_PLATFORM_IDS) if group_choice == 'both' else [] if group_choice == 'neither' else
                    next((g['platforms'] for g in GROUPS if g['id'] == group_choice), None))
        if expected is not None and selected != expected:
            raise ValueError('Group choice and selected platforms differ')
        if ((gate['status'] in ('pending', 'unanswered') and group_choice is not None)
                or (gate['status'] == 'accepted' and group_choice not in ('domestic', 'international', 'both', 'custom'))
                or (gate['status'] == 'declined' and group_choice != 'neither')):
            raise ValueError('Group choice and answer status differ')
    for p, access in gate['access'].items():
        if p not in selected or not isinstance(access, dict) or access.get('status') not in ACCESS_STATUSES:
            raise ValueError('Invalid community access state')
    return changed


def view(state):
    gate = state['community']
    offered = gate['offered_platforms']
    legacy = gate['schema'] == 'research-community-consent-v1'
    standing = gate['schema'] == 'research-community-consent-v3'
    return {**gate, 'platforms': [{'id': p['id'], 'label': p['label']} for p in PLATFORMS if p['id'] in offered],
            'groups': [{**g, 'platforms': [p for p in g['platforms'] if p in offered]} for g in GROUPS],
            'group_choices': [] if legacy else list(GROUP_CHOICES),
            'legacy_scope': legacy,
            'standing_mandate': standing,
            'mandatory_source_ids': list(MANDATORY_SOURCE_IDS) if standing else [],
            'ordinary_research_allowed': True,
            'scope': 'optional public read-only sources in this run; executor actions only',
            'prompt': ('这轮研究启用哪些社交平台搜索？请选择仅国内、仅国外、两者都启用或两者都不启用。'
                       if not legacy else '此研究保留原七个平台的选择。需要新增平台时，请重新选择并明确确认本轮范围。')}


def check_binding(state, run_id, question_sha256, prompt_id=_NO_PROMPT):
    gate = state['community']
    if (run_id != state['run_id'] or question_sha256 != question_binding(state['question'])
            or (prompt_id is not _NO_PROMPT and prompt_id != gate['prompt_id'])):
        raise ValueError('Stale community response or wrong research run/question/prompt')
    return gate


def answer(state, run_id, question_sha256, prompt_id, choice, platforms=None, answer_source='host_prompt'):
    gate = check_binding(state, run_id, question_sha256, prompt_id)
    if gate.get('schema') == 'research-community-consent-v3':
        raise ValueError('Standing mandate is already active; no four-choice replay is allowed')
    if gate['status'] != 'pending':
        raise ValueError('Community prompt already answered; a replay cannot change permission')
    if choice not in ANSWER_CHOICES or answer_source not in ANSWER_SOURCES:
        raise ValueError('Explicit offered choice and recognized answer source required')
    original_choice = choice
    if choice in GROUP_CHOICES:
        if gate['schema'] != 'research-community-consent-v2':
            raise ValueError('Legacy scope must be explicitly re-prompted before group selection')
        if platforms is not None:
            raise ValueError('Group choices cannot contain a second platform selection')
        platforms = ([] if choice == 'neither' else list(PLATFORM_IDS) if choice == 'both' else
                     next(g['platforms'] for g in GROUPS if g['id'] == choice))
        choice = 'declined' if original_choice == 'neither' else 'accepted'
        if choice == 'declined':
            platforms = None
    if choice != 'accepted' and platforms is not None:
        raise ValueError('Declined/unanswered responses cannot select community platforms')
    selected = list(gate['offered_platforms']) if choice == 'accepted' and platforms is None else (
        normalize_platforms(platforms) if choice == 'accepted' else [])
    if any(p not in gate['offered_platforms'] for p in selected):
        raise ValueError('Selected platform was not offered by this run prompt')
    gate.update(status=choice, selected_platforms=selected, answered_at=time.time(),
                answer_source=answer_source, access={})
    if gate['schema'] == 'research-community-consent-v2':
        gate['group_choice'] = (original_choice if original_choice in GROUP_CHOICES else
                                'both' if selected == list(PLATFORM_IDS) else
                                'neither' if choice == 'declined' else
                                None if choice == 'unanswered' else 'custom')
    return view(state)


def reprompt(state, run_id, question_sha256):
    gate = check_binding(state, run_id, question_sha256)
    if gate.get('schema') == 'research-community-consent-v3':
        return set_standing_mandate(state, run_id, question_sha256)
    # Keep actual old prompt/answer provenance; a fresh prompt revokes its use
    # for future dispatches without rewriting past receipt/choice history.
    state.setdefault('community_history', []).append(dict(gate))
    state['community'] = new_consent(state['run_id'], state['question'])
    return view(state)


def record_access(state, run_id, question_sha256, prompt_id, platform, status):
    gate = check_binding(state, run_id, question_sha256, prompt_id)
    platform = normalize_platform(platform)
    if gate['status'] != 'accepted' or platform not in gate['selected_platforms']:
        raise ValueError('Access handoff requires consent for this platform in this run')
    if status not in ACCESS_STATUSES:
        raise ValueError('Only a fixed access status is retained; never submit login secrets')
    gate['access'][platform] = {'status': status, 'observed_at': time.time(),
        'user_handoff_required': status in ('login_required', 'captcha'),
        'authentication_verified': False}
    return view(state)


def mapped_public_read(action):
    # Legacy research actions use semantic labels; their web payload still has
    # to fit the same explicit read-only tool contract.
    if action.get('capability') != 'web' or action.get('kind') not in READ_WEB_KINDS:
        return False
    payload = action.get('payload')
    if (not isinstance(payload, dict) or not payload or not set(payload) <= READ_WEB_KEYS
            or payload.get('response_length', 'short') not in ('short', 'medium', 'long')):
        return False
    fields = {'search_query': ({'q', 'domains', 'recency'}, ('q',)),
              'image_query': ({'q', 'domains', 'recency'}, ('q',)),
              'open': ({'ref_id', 'lineno'}, ('ref_id',)),
              'find': ({'ref_id', 'pattern'}, ('ref_id', 'pattern')),
              'click': ({'ref_id', 'id'}, ('ref_id', 'id')),
              'screenshot': ({'ref_id', 'pageno'}, ('ref_id', 'pageno'))}
    has_read = False
    for key, (allowed, required) in fields.items():
        if key not in payload:
            continue
        rows = payload[key]
        if not isinstance(rows, list) or not rows:
            return False
        has_read = True
        for row in rows:
            if not isinstance(row, dict) or not set(row) <= allowed or any(k not in row for k in required):
                return False
            for name, value in row.items():
                if name in ('id', 'pageno', 'lineno', 'recency'):
                    if type(value) is not int or value < 0:
                        return False
                elif name == 'domains':
                    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
                        return False
                elif not isinstance(value, str) or not value.strip():
                    return False
    return has_read


VIDEO_DOWNLOAD_KEYS = {
    'url', 'output_dir', 'mode', 'quality', 'max_filesize', 'section_start',
    'section_end', 'search_query', 'platform', 'limit', 'proxy', 'comment_limit',
}


def valid_video_fallback(action):
    """Validate the approved yt-dlp fallback without authorizing new platforms."""
    payload = action.get('payload')
    if action.get('capability') != 'web' or action.get('kind') != 'video_download':
        return False
    if not isinstance(payload, dict) or not payload or not set(payload) <= VIDEO_DOWNLOAD_KEYS:
        return False
    output = payload.get('output_dir')
    if not isinstance(output, str) or not output.strip():
        return False
    if set(payload) & {'url', 'search_query'}:
        has_url = isinstance(payload.get('url'), str) and bool(payload['url'].strip())
        has_search = isinstance(payload.get('search_query'), str) and bool(payload['search_query'].strip())
        if has_url == bool(has_search):
            return False
        if has_search and payload.get('platform') not in ('bilibili', 'youtube'):
            return False
        if not has_search and payload.get('platform') is not None:
            return False
    else:
        return False
    if payload.get('mode', 'auto') not in (
            'auto', 'video', 'audio', 'metadata', 'comments'
    ):
        return False
    comment_limit = payload.get('comment_limit', 50)
    if type(comment_limit) is not int or not 1 <= comment_limit <= 1000:
        return False
    if payload.get('mode') == 'comments' and payload.get('search_query'):
        return False
    if payload.get('quality', '720') not in ('360', '480', '720', '1080', 'best'):
        return False
    if not isinstance(payload.get('max_filesize', '500M'), str) or not re.fullmatch(
            r'[1-9][0-9]*[KMG]?', payload.get('max_filesize', '500M')):
        return False
    section = (payload.get('section_start'), payload.get('section_end'))
    if any(value is not None for value in section) and not all(
            isinstance(value, str) and value.strip() for value in section):
        return False
    return True


AGENT_REACH_ACTIONS = {
    'web': {'search', 'read'},
    'twitter': {'search', 'profile', 'tweets', 'thread'},
    'reddit': {'search', 'read', 'subreddit'},
    'xiaohongshu': {'search', 'read', 'comments'},
    'instagram': {'search', 'profile', 'posts'},
    'facebook': {'search', 'profile'},
}
AGENT_REACH_PUBLIC_ACTIONS = {
    ('twitter', 'search'),
    ('reddit', 'search'),
    ('reddit', 'read'),
    ('xiaohongshu', 'search'),
    ('xiaohongshu', 'read'),
    ('facebook', 'search'),
}
AGENT_REACH_KEYS = {
    'platform', 'action', 'input', 'output_dir', 'limit', 'backend', 'timeout',
}


def _declared_targets(action):
    raw = action.get('community_platforms')
    if (not isinstance(raw, list) or not raw
            or any(not isinstance(item, str) or not item.strip() for item in raw)):
        return []
    try:
        targets = normalize_platforms(raw)
    except ValueError:
        return []
    return targets if len(targets) == len(set(targets)) else []


def valid_agent_reach(action):
    """Validate one bounded read-only Agent Reach adapter call."""
    payload = action.get('payload')
    if (action.get('capability') != 'web' or action.get('kind') != 'agent_reach'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= AGENT_REACH_KEYS):
        return False
    platform = payload.get('platform')
    reach_action = payload.get('action')
    if platform not in AGENT_REACH_ACTIONS or reach_action not in AGENT_REACH_ACTIONS[platform]:
        return False
    targets = _declared_targets(action)
    if not targets:
        return False
    expected_target = 'x' if platform == 'twitter' else platform
    if platform != 'web' and expected_target not in targets:
        return False
    for key in ('input', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    limit = payload.get('limit', 5)
    timeout = payload.get('timeout', 90)
    if type(limit) is not int or not 1 <= limit <= 100:
        return False
    if type(timeout) is not int or not 1 <= timeout <= 600:
        return False
    backend = payload.get('backend')
    if backend not in (None, 'opencli', 'public-web', 'exa', 'jina'):
        return False
    if backend == 'public-web' and (platform, reach_action) not in AGENT_REACH_PUBLIC_ACTIONS:
        return False
    if backend in ('exa', 'jina') and platform != 'web':
        return False
    return True


PUBLIC_BROWSER_PLATFORMS = {
    'douyin', 'tiktok', 'tieba', 'weibo', 'tumblr', 'facebook',
}
PUBLIC_BROWSER_KEYS = {
    'platform', 'url', 'output_dir', 'wait_ms', 'scrolls', 'text_limit', 'timeout',
}


def valid_public_browser_read(action):
    payload = action.get('payload')
    if (action.get('capability') != 'web' or action.get('kind') != 'public_browser'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= PUBLIC_BROWSER_KEYS):
        return False
    if payload.get('platform') not in PUBLIC_BROWSER_PLATFORMS:
        return False
    if payload.get('platform') not in _declared_targets(action):
        return False
    for key in ('url', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    wait_ms = payload.get('wait_ms', 9000)
    scrolls = payload.get('scrolls', 0)
    text_limit = payload.get('text_limit', 120_000)
    timeout = payload.get('timeout', 45_000)
    if type(wait_ms) is not int or not 0 <= wait_ms <= 60_000:
        return False
    if type(scrolls) is not int or not 0 <= scrolls <= 30:
        return False
    if type(text_limit) is not int or not 1_000 <= text_limit <= 500_000:
        return False
    if type(timeout) is not int or not 5_000 <= timeout <= 180_000:
        return False
    return True


TIEBA_AIOTIEBA_KEYS = {
    'action', 'input', 'output_dir', 'forum', 'page', 'limit', 'comment_limit',
}


def valid_tieba_aiotieba(action):
    """Validate one bounded public Tieba search or thread read."""
    payload = action.get('payload')
    if (action.get('capability') != 'web'
            or action.get('kind') != 'tieba_aiotieba'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= TIEBA_AIOTIEBA_KEYS):
        return False
    if 'tieba' not in _declared_targets(action):
        return False
    if payload.get('action') not in ('search', 'thread'):
        return False
    for key in ('input', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    forum = payload.get('forum')
    if forum is not None and (
            payload.get('action') != 'search'
            or not isinstance(forum, str)
            or not forum.strip()
    ):
        return False
    page = payload.get('page', 1)
    limit = payload.get('limit', 10)
    comment_limit = payload.get('comment_limit', 4)
    if type(page) is not int or not 1 <= page <= 1000:
        return False
    maximum = 50 if payload.get('action') == 'search' else 30
    if type(limit) is not int or not 1 <= limit <= maximum:
        return False
    if type(comment_limit) is not int or not 0 <= comment_limit <= 50:
        return False
    return True


BILIBILI_COMMENT_KEYS = {
    'input', 'output_dir', 'pages', 'limit', 'sort', 'timeout',
}


def valid_bilibili_comments(action):
    """Validate one bounded public Bilibili comment read."""
    payload = action.get('payload')
    if (action.get('capability') != 'web'
            or action.get('kind') != 'bilibili_comments'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= BILIBILI_COMMENT_KEYS):
        return False
    if 'bilibili' not in _declared_targets(action):
        return False
    for key in ('input', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    pages = payload.get('pages', 1)
    limit = payload.get('limit', 20)
    timeout = payload.get('timeout', 30)
    if type(pages) is not int or not 1 <= pages <= 10:
        return False
    if type(limit) is not int or not 1 <= limit <= 49:
        return False
    if type(timeout) is not int or not 5 <= timeout <= 120:
        return False
    if payload.get('sort', 'hot') not in ('hot', 'new'):
        return False
    return True


WEIBO_HOT_SEARCH_KEYS = {'limit', 'timeout', 'output_dir'}


def valid_weibo_hot_search(action):
    """Validate one public Weibo hot-search snapshot."""
    payload = action.get('payload')
    if (action.get('capability') != 'web'
            or action.get('kind') != 'weibo_hot_search'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= WEIBO_HOT_SEARCH_KEYS):
        return False
    if 'weibo' not in _declared_targets(action):
        return False
    if not isinstance(payload.get('output_dir'), str) or not payload['output_dir'].strip():
        return False
    limit = payload.get('limit', 30)
    timeout = payload.get('timeout', 30)
    return (
        type(limit) is int and 1 <= limit <= 100
        and type(timeout) is int and 5 <= timeout <= 120
    )


PUBLIC_INDEX_PLATFORMS = {
    'x', 'xiaohongshu', 'instagram', 'tiktok', 'douyin', 'reddit',
}
PUBLIC_INDEX_KEYS = {'platform', 'query', 'output_dir', 'limit', 'read_index'}


def valid_public_index(action):
    """Validate one site-limited public-index discovery call."""
    payload = action.get('payload')
    if (action.get('capability') != 'web'
            or action.get('kind') != 'public_index'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= PUBLIC_INDEX_KEYS):
        return False
    platform = payload.get('platform')
    if platform not in PUBLIC_INDEX_PLATFORMS:
        return False
    if platform not in _declared_targets(action):
        return False
    for key in ('query', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    limit = payload.get('limit', 5)
    if type(limit) is not int or not 1 <= limit <= 10:
        return False
    read_index = payload.get('read_index')
    if read_index is not None and (
            type(read_index) is not int or not 0 <= read_index < limit
    ):
        return False
    return True


PUBLIC_METADATA_PLATFORMS = {'x', 'reddit', 'youtube', 'tiktok'}
PUBLIC_METADATA_KEYS = {'platform', 'url', 'output_dir', 'timeout'}


def valid_public_metadata(action):
    """Validate one known-post public metadata lookup."""
    payload = action.get('payload')
    if (action.get('capability') != 'web'
            or action.get('kind') != 'public_metadata'
            or not isinstance(payload, dict) or not payload
            or not set(payload) <= PUBLIC_METADATA_KEYS):
        return False
    platform = payload.get('platform')
    if platform not in PUBLIC_METADATA_PLATFORMS:
        return False
    if platform not in _declared_targets(action):
        return False
    for key in ('url', 'output_dir'):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    timeout = payload.get('timeout', 30)
    return type(timeout) is int and 5 <= timeout <= 120


_mapped_public_read = mapped_public_read


def _known_public_read(action):
    """Return true for the plugin's narrow, read-only public adapters."""
    return any((
        mapped_public_read(action),
        valid_video_fallback(action),
        valid_agent_reach(action),
        valid_public_browser_read(action),
        valid_tieba_aiotieba(action),
        valid_bilibili_comments(action),
        valid_weibo_hot_search(action),
        valid_public_index(action),
        valid_public_metadata(action),
    ))


def admission(state, action):
    targets = action_platforms(action)
    url_issue = _action_url_issue(action)
    if url_issue:
        return {'allowed': False, 'platforms': targets, 'reason': url_issue}
    payload = action.get('payload', {})
    if (action.get('capability') not in ('local', 'local_read')
            and (action.get('kind') in SOCIAL_WRITES or
                 (isinstance(payload, dict) and bool(set(payload) & SOCIAL_WRITES)))):
        return {'allowed': False, 'platforms': targets, 'reason': 'automatic_social_mutation_not_authorized'}
    if not targets:
        return {'allowed': True, 'platforms': [], 'reason': 'ordinary_research'}
    gate = state.get('community', {})
    result = {'allowed': False, 'platforms': targets, 'consent_status': gate.get('status', 'pending')}
    # Narrow mapped web reads only. Consent never authorizes social mutations or
    # arbitrary browser code/commands, even if an action claims to be read-only.
    if not _known_public_read(action):
        return {**result, 'reason': 'community_requires_mapped_public_read_only_operation'}
    if gate.get('status') != 'accepted':
        return {**result, 'reason': 'community_consent_required'}
    if any(p not in gate.get('selected_platforms', []) for p in targets):
        return {**result, 'reason': 'community_platform_not_selected'}
    access = {p: gate.get('access', {}).get(p, {}).get('status') for p in targets}
    known_limits = {
        p: v for p, v in access.items()
        if v in ('login_required', 'captcha', 'unavailable')
    }
    # A known limit on the authenticated/native route must not suppress a
    # separately bounded public fallback. The adapter records its own result.
    return {
        **result,
        'allowed': True,
        'reason': 'explicit_run_consent',
        'prompt_id': gate['prompt_id'],
        'known_access_limits': known_limits,
    }


def source_metadata(state, action, source, family):
    """Validate analyst-supplied provenance; never certify community claims."""
    targets = action_platforms(action)
    if source is None:
        if targets:
            raise ValueError('Community evidence needs public source identity/date/order/bias and origin family')
        return None
    if not isinstance(source, dict):
        raise ValueError('Community source metadata must be an object')
    fields = {'platform', 'source_url', 'source_identity', 'published_at', 'observed_at',
              'retrieval_order', 'sample_bias', 'origin_family'}
    if set(source) != fields or any(not isinstance(source[k], str) or not source[k].strip()
                                    or len(source[k]) > 1200 for k in fields):
        raise ValueError('Community source needs only the complete bounded public provenance fields')
    platform = normalize_platform(source['platform'])
    url = _url_details(source['source_url'])
    if (url['platform'] != platform or url['unsafe']
            or not source['source_url'].startswith(('https://', 'http://'))):
        raise ValueError('Community source URL must identify the selected platform without user information')
    parsed = urlsplit(source['source_url'])
    public_query_keys = {'youtube': {'v', 'list', 't'}, 'bilibili': {'p'}}.get(platform, set())
    if platform == 'facebook':
        # These identify a public item; they are not session/tracking fields.
        # Keep the allowance specific to the canonical item path.
        item_path = parsed.path.rstrip('/').casefold()
        public_query_keys = ({'story_fbid', 'id'} if item_path in ('/permalink.php', '/story.php') else
                             {'v'} if item_path == '/watch' else
                             {'fbid', 'id'} if item_path == '/photo.php' else set())
    if parsed.fragment or any(k not in public_query_keys or not re.fullmatch(r'[\w-]{1,200}', v)
                              for k, v in parse_qsl(parsed.query, keep_blank_values=True)):
        raise ValueError('Use a public canonical community URL without tracking or login material')
    gate = state['community']
    if gate['status'] != 'accepted' or platform not in gate['selected_platforms']:
        raise ValueError('Community evidence requires current explicit platform consent')
    if targets and platform not in targets:
        raise ValueError('Community provenance does not match the action targets')
    if not isinstance(family, str) or family != source['origin_family']:
        raise ValueError('Community family must equal the deduplicated origin family')
    return {**source, 'platform': platform, 'evidence_type': 'community_opinion',
            'scientific_fact': False, 'semantic_review': 'analyst supplied; unrepresentative public observations'}
