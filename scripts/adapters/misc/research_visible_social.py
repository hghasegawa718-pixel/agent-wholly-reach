"""Parse explicitly supplied normal-browser visible exports. No fetch or hidden state.

Source JSON is untrusted material. URL/author/ID consistency can be validated;
this module cannot attest that a caller actually observed a browser page.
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

import datetime
import json
import re
import unicodedata
from urllib.parse import parse_qsl, unquote, urlsplit
from research_visible_domestic import DOMESTIC_SCHEMA_PLATFORMS, parse_domestic_visible
from research_visible_tieba import TIEBA_SCHEMAS, parse_tieba_visible, parse_tieba_json

MAX_BYTES=2_000_000
X_SCHEMA='visible-x-conversation-v1'
TIKTOK_SCHEMA='visible-tiktok-post-v1'
XHS_SCHEMA='visible-xiaohongshu-note-v1'
VISIBLE_SCHEMA_PLATFORMS={X_SCHEMA:'x',TIKTOK_SCHEMA:'tiktok',XHS_SCHEMA:'xiaohongshu',**DOMESTIC_SCHEMA_PLATFORMS,
                          **{schema:'tieba' for schema in TIEBA_SCHEMAS}}
_X_RELATION='visible_conversation_item_parent_unverified'

def _text(value,label,*,nullable=False,limit=200_000):
    if nullable and value is None:return None
    if not isinstance(value,str) or len(value)>limit:raise ValueError('Invalid '+label)
    return value

def _object(value,label):
    if not isinstance(value,dict):raise ValueError('Expected '+label+' object')
    return value

def _body_visible(text):
    return any(not char.isspace() and unicodedata.category(char) not in {'Cc','Cf'}
        and not 0xFE00<=ord(char)<=0xFE0F and not 0xE0100<=ord(char)<=0xE01EF for char in text)

def _secret_bearing_reference(text):
    if not text:return False
    decoded=text
    for _ in range(2):decoded=unquote(decoded)
    secret=re.compile(r'token|secret|session|cookie|pass(?:word|wd)|signature|(?:api|access).?key|auth|bearer|csrf|xsrf|jwt',re.I)
    if any(secret.search(key) for key in re.findall(r'[?&#]([^?&#=\s]+)=',decoded)):
        return True
    for candidate in re.findall(r'https?://[^\s<>"\']+',decoded,re.I):
        try:
            parsed=urlsplit(candidate)
            if parsed.username is not None or parsed.password is not None:return True
        except ValueError:return True
    return False

def _strict_url(value):
    value=_text(value,'URL',limit=4096)
    if re.search(r'[\x00-\x20\x7f\\]',value):raise ValueError('Ambiguous URL characters')
    parsed=urlsplit(value)
    if (parsed.scheme!='https' or not parsed.hostname or parsed.netloc!=parsed.hostname
            or parsed.query or parsed.fragment or value!=parsed.geturl()):
        raise ValueError('Expected canonical HTTPS URL without userinfo, port, query or fragment')
    return parsed

def canonical_x_url(value):
    parsed=_strict_url(value)
    match=re.fullmatch(r'/([A-Za-z0-9_]{1,15})/status/([1-9][0-9]{0,24})/?',parsed.path)
    if parsed.hostname!='x.com' or not match:raise ValueError('Expected canonical X post URL')
    handle=match.group(1).casefold();post_id=match.group(2)
    return {'url':f'https://x.com/{handle}/status/{post_id}','handle':handle,'id':post_id}

def canonical_tiktok_url(value):
    """Validate the normal public canonical video URL, without any fetch."""
    parsed=_strict_url(value)
    match=re.fullmatch(r'/@([A-Za-z0-9._]{1,64})/video/([1-9][0-9]{0,24})/?',parsed.path)
    if parsed.hostname!='www.tiktok.com' or not match:raise ValueError('Expected canonical TikTok video URL')
    handle=match.group(1).casefold();post_id=match.group(2)
    return {'url':f'https://www.tiktok.com/@{handle}/video/{post_id}','handle':handle,'id':post_id}

def canonical_tiktok_profile(value):
    parsed=_strict_url(value)
    match=re.fullmatch(r'/@([A-Za-z0-9._]{1,64})/?',parsed.path)
    if parsed.hostname!='www.tiktok.com' or not match:raise ValueError('Expected canonical TikTok profile URL')
    handle=match.group(1).casefold()
    return {'url':f'https://www.tiktok.com/@{handle}','handle':handle}

def canonical_xiaohongshu_url(value):
    """Normal note URL aliases share a 24-hex note identity; queries are refused."""
    parsed=_strict_url(value)
    match=re.fullmatch(r'/(?:explore|search_result|discovery/item)/([0-9A-Fa-f]{24})/?',parsed.path)
    if parsed.hostname!='www.xiaohongshu.com' or not match:raise ValueError('Expected canonical Xiaohongshu note URL')
    note_id=match.group(1).lower()
    return {'url':f'https://www.xiaohongshu.com/explore/{note_id}','id':note_id}

def canonical_xiaohongshu_profile(value):
    parsed=_strict_url(value)
    match=re.fullmatch(r'/user/profile/([0-9A-Fa-f]{24})/?',parsed.path)
    if parsed.hostname!='www.xiaohongshu.com' or not match:raise ValueError('Expected canonical Xiaohongshu profile URL')
    profile_id=match.group(1).lower()
    return {'url':f'https://www.xiaohongshu.com/user/profile/{profile_id}','id':profile_id}

def platform_for_visible_schema(schema):
    if not isinstance(schema,str) or schema not in VISIBLE_SCHEMA_PLATFORMS:
        raise ValueError('Unsupported visible schema')
    return VISIBLE_SCHEMA_PLATFORMS[schema]

def _outbound_links(values):
    if not isinstance(values,list) or len(values)>100:raise ValueError('Invalid outbound_links list')
    result=[]
    for value in values:
        value=_object(value,'outbound link')
        url=_text(value.get('url'),'outbound link URL',limit=4096)
        label=_text(value.get('label'),'outbound displayed label',nullable=True,limit=4096)
        title=_text(value.get('title'),'outbound displayed title',nullable=True,limit=4096)
        try:
            parsed=urlsplit(url)
            secret=_secret_bearing_reference(url)
            unsafe=(parsed.scheme!='https' or not parsed.hostname or parsed.netloc!=parsed.hostname or secret
                    or bool(re.search(r'[\x00-\x20\x7f\\]',url)))
        except ValueError:unsafe=True
        title_omitted=_secret_bearing_reference(title)
        label_omitted=_secret_bearing_reference(label)
        if title_omitted:title=None
        if label_omitted:label=None
        if unsafe:
            result.append({'url':None,'reference_verified':False,'reference_fetched':False,'omission_reason':'unsafe_or_secret_bearing_reference'})
        else:result.append({'url':url,'observed_label':label,'observed_title':title,
                           'reference_verified':False,'reference_fetched':False,'title_target_verified':False,
                           'title_omitted_if_secret_bearing':title_omitted,'label_omitted_if_secret_bearing':label_omitted})
    return result

def _x_datetime_attribute(value):
    value=_text(value,'visible time datetime attribute',nullable=True,limit=64)
    if value is None:return None
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})',value):
        raise ValueError('Expected ISO time datetime attribute with an explicit timezone')
    try:
        observed=datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
        zone=value[-6:] if not value.endswith('Z') else None
        if observed.utcoffset() is None or (zone and (int(zone[1:3])>23 or int(zone[4:6])>59)):
            raise ValueError
    except ValueError:
        raise ValueError('Invalid calendar date, time or timezone in visible datetime attribute') from None
    return value

def parse_x_visible(value):
    value=_object(value,'visible export')
    if value.get('schema')!=X_SCHEMA:raise ValueError('Unsupported visible X schema')
    if len(json.dumps(value,ensure_ascii=False).encode('utf-8'))>MAX_BYTES:raise ValueError('Visible export too large')
    source=canonical_x_url(value.get('source_url'))
    if value.get('root_url') is not None and canonical_x_url(value['root_url'])!=source:
        raise ValueError('Explicit root URL differs from the requested source')
    prompt=value.get('login_prompt_visible')
    if prompt is not None and type(prompt) is not bool:raise ValueError('login_prompt_visible must be boolean')
    items=value.get('items')
    if not isinstance(items,list) or not 1<=len(items)<=100:raise ValueError('Expected 1..100 visible items')
    parsed=[];seen=set()
    for index,item in enumerate(items):
        item=_object(item,'visible item')
        identity=canonical_x_url(item.get('url'))
        handle=_text(item.get('author_handle'),'author handle',limit=16).removeprefix('@').casefold()
        if handle!=identity['handle']:raise ValueError('Visible author handle disagrees with item URL')
        explicit_id=item.get('post_id')
        if explicit_id is not None and (not isinstance(explicit_id,str) or explicit_id!=identity['id']):
            raise ValueError('Explicit post ID disagrees with item URL')
        if identity['id'] in seen:raise ValueError('Duplicate post ID in visible export')
        seen.add(identity['id'])
        relation=_text(item.get('relation'),'visible relation',limit=120)
        if relation!=_X_RELATION:raise ValueError('This schema does not verify direct X reply relations')
        body=_text(item.get('text'),'visible text')
        display=_text(item.get('published_display'),'displayed publication time',nullable=True,limit=200)
        absolute=_x_datetime_attribute(item.get('published_datetime_attribute'))
        text_truncated=item.get('visible_text_truncated')
        if text_truncated is not None and type(text_truncated) is not bool:
            raise ValueError('visible_text_truncated must be an observed boolean or null')
        name=_text(item.get('author_name'),'display name',nullable=True,limit=200)
        image_visible=item.get('image_visible',False)
        if type(image_visible) is not bool:raise ValueError('image_visible must be an observed boolean')
        parent_url=item.get('parent_url')
        parent=canonical_x_url(parent_url) if parent_url is not None else None
        if parent and parent['id']==identity['id']:raise ValueError('An item cannot be its own parent')
        has_body=_body_visible(body)
        is_source=identity==source
        parsed.append({'id':identity['id'],'url':identity['url'],'observed_url':item['url'],
            'author_handle':handle,'author_display_name':name,'text':body,
            'published_display':display,'published_datetime_attribute':absolute,'absolute_published_at':absolute,
            'absolute_published_at_basis':'supplied_visible_time_datetime' if absolute is not None else None,
            'absolute_publication_time_independently_verified':False,'visible_text_truncated':text_truncated,
            'is_requested_source':is_source,'observed_relation':relation,
            'parent_id':parent['id'] if parent else None,'parent_url':parent['url'] if parent else None,
            'parent_relation_verified':False,'depth':None,
            'body_visible':has_body,'image_visible':image_visible,'image_only':image_visible and not has_body,
            'body_kind':'visible_text' if has_body else ('image_only_visible' if image_visible else 'empty_or_unavailable'),
            'outbound_links':_outbound_links(item.get('outbound_links')),
            'source_locator':f'items[{index}]','source_capture_schema':X_SCHEMA})
    roots=[item for item in parsed if item['is_requested_source']]
    if len(roots)!=1:raise ValueError('Exactly one item must match the requested source URL and author')
    supplied=_object(value.get('coverage',{}),'visible coverage')
    pages=supplied.get('pages_read')
    if pages is not None and (type(pages) is not int or not 1<=pages<=100):raise ValueError('Invalid observed pages_read')
    ids={item['id'] for item in parsed}
    by_id={item['id']:item for item in parsed}
    for item in parsed:
        if item['parent_id'] in by_id and item['parent_url']!=by_id[item['parent_id']]['url']:
            raise ValueError('Known parent ID has a conflicting canonical URL/author identity')
        item['parent_in_returned_subset']=item['parent_id'] in ids if item['parent_id'] is not None else None
        visited={item['id']};parent_id=item['parent_id']
        while parent_id in by_id:
            if parent_id in visited:raise ValueError('Contradictory cyclic parent references')
            visited.add(parent_id);parent_id=by_id[parent_id]['parent_id']
    others=[item for item in parsed if not item['is_requested_source']]
    return {'schema':'visible-social-content-v1','platform':'x','source_kind':'supplied_normal_browser_visible_export',
        'source_url':source['url'],'observed_source_url':value['source_url'],'requested_source_post_id':source['id'],
        'source_capture_schema':X_SCHEMA,'browser_observation_attested_by_parser':False,
        'login_prompt_visible':prompt,'items':parsed,'source_post':roots[0],
        'source_text_body_verified':roots[0]['body_visible'],
        'visible_conversation_items':len(others),
        'visible_text_conversation_items':sum(item['body_visible'] for item in others),
        'visible_image_only_conversation_items':sum(item['image_only'] for item in others),
        'direct_replies_verified':0,'hierarchy_complete':False,'complete':False,
        'coverage':{'scope':'Only supplied visible items; conversation-area placement does not prove direct reply ancestry.',
                    'global_thread_root_verified':False,'expanded_all_replies':False,'pages_read':pages,
                    'sort_display':_text(supplied.get('sort'),'displayed conversation sort',nullable=True,limit=200)},
        'limitations':['The requested source is an anchor, not a verified global conversation root.',
            'No parent, ID, absolute publication time or unseen text is inferred from appearance/order. A supplied time datetime attribute is retained without independent publication-time verification.',
            'Per-item text truncation is only a supplied visible control observation; null does not establish complete text, and ellipses are not interpreted.',
            'Blank text is not counted as a visible comment body; image-only requires an explicit observed image flag.',
            'Outbound links are unverified references and are never fetched.']}

def _tiktok_comment(value,*,locator_set,parent_locator=None):
    value=_object(value,'visible TikTok comment')
    locator=_text(value.get('locator'),'visible comment locator',limit=100)
    pattern=(re.escape(parent_locator)+r'/expanded_reply\[[1-9][0-9]{0,5}\]' if parent_locator
             else r'comment\[[1-9][0-9]{0,5}\]')
    if not re.fullmatch(pattern,locator) or locator in locator_set:
        raise ValueError('Invalid, duplicated or cross-group visible comment locator')
    locator_set.add(locator)
    # This observed schema contains UI locators, not server-assigned IDs.
    if value.get('comment_id') is not None or value.get('parent_id') is not None:
        raise ValueError('This visible schema does not verify TikTok server comment IDs')
    author=canonical_tiktok_profile(value.get('author_profile_url'))
    body=_text(value.get('text'),'visible comment body')
    media=value.get('has_media')
    if type(media) is not bool:raise ValueError('has_media must be an observed boolean')
    display=_text(value.get('published_display'),'displayed comment time',nullable=True,limit=200)
    if parent_locator:
        if value.get('displayed_under_top_level_locator')!=parent_locator:
            raise ValueError('Expanded reply UI group disagrees with its containing top-level block')
        if value.get('server_parent_relation')!='unverified':
            raise ValueError('This schema does not verify server-side reply ancestry')
        if value.get('expanded_replies'):
            raise ValueError('Nested expansion beyond this observed two-level UI schema is unsupported')
    if value.get('parent_locator') is not None and value.get('parent_locator')!=parent_locator:
        raise ValueError('Explicit UI parent locator disagrees with observed nesting')
    visible=_body_visible(body)
    result={'locator':locator,'comment_id':None,'parent_id':None,
        'author_handle':author['handle'],'author_profile_url':author['url'],
        'author_name':_text(value.get('author_name'),'comment display name',nullable=True,limit=200),
        'text':body,'body_visible':visible,'has_media':media,'media_only':media and not visible,
        'body_kind':'visible_text' if visible else ('media_only_visible' if media else 'empty_or_unavailable'),
        'published_display':display,'absolute_published_at':None,
        'displayed_under_top_level_locator':parent_locator,'ui_nesting_level':2 if parent_locator else 1,
        'server_parent_relation':'unverified','parent_relation_verified':False,'server_depth':None}
    if parent_locator:result['expanded_replies']=[]
    else:
        replies=value.get('expanded_replies')
        if not isinstance(replies,list) or len(replies)>100:raise ValueError('Invalid expanded reply list')
        result['expanded_replies']=[_tiktok_comment(item,locator_set=locator_set,parent_locator=locator) for item in replies]
    return result

def parse_tiktok_visible(value):
    value=_object(value,'visible export')
    if value.get('schema')!=TIKTOK_SCHEMA:raise ValueError('Unsupported visible TikTok schema')
    if len(json.dumps(value,ensure_ascii=False).encode('utf-8'))>MAX_BYTES:raise ValueError('Visible export too large')
    source=canonical_tiktok_url(value.get('source_url'))
    post=_object(value.get('post'),'visible TikTok post')
    if canonical_tiktok_url(post.get('url'))!=source:raise ValueError('Post URL differs from requested source')
    author=canonical_tiktok_profile(post.get('author_profile_url'))
    if author['handle']!=source['handle']:raise ValueError('Post author profile disagrees with video URL')
    if post.get('post_id') is not None and post['post_id']!=source['id']:raise ValueError('Explicit video ID disagrees with URL')
    if post.get('body_kind')!='visible_video_caption' or post.get('video_transcript_read') is not False:
        raise ValueError('Visible video caption must not be presented as a video transcript')
    caption=_text(post.get('text'),'visible video caption')
    rows=value.get('comments')
    if not isinstance(rows,list) or len(rows)>100:raise ValueError('Invalid visible comment block list')
    locators=set()
    comments=[_tiktok_comment(item,locator_set=locators) for item in rows]
    replies=[reply for comment in comments for reply in comment['expanded_replies']]
    supplied=_object(value.get('coverage',{}),'visible coverage')
    pages=supplied.get('pages_read')
    if pages is not None and (type(pages) is not int or not 1<=pages<=100):raise ValueError('Invalid observed pages_read')
    reported=supplied.get('reported_comment_count')
    if reported is not None and (type(reported) is not int or reported<0):raise ValueError('Invalid displayed comment count')
    drawer=supplied.get('drawer_reported_comment_count')
    if drawer is not None and (type(drawer) is not int or drawer<0):raise ValueError('Invalid displayed drawer count')
    agree=supplied.get('displayed_counts_agree')
    if agree is not None and type(agree) is not bool:raise ValueError('displayed_counts_agree must be boolean')
    computed_agreement=(reported==drawer) if reported is not None and drawer is not None else None
    if agree is not None and computed_agreement is not None and agree!=computed_agreement:
        raise ValueError('Declared displayed-count agreement contradicts the two captured counters')
    discovery=value.get('discovery_source_url')
    if discovery is not None:
        discovery=_text(discovery,'visible search discovery URL',limit=4096)
        parsed_discovery=urlsplit(discovery)
        pairs=parse_qsl(parsed_discovery.query,keep_blank_values=True)
        if (parsed_discovery.scheme!='https' or parsed_discovery.netloc!='www.tiktok.com'
                or parsed_discovery.path!='/search' or parsed_discovery.fragment
                or len(pairs)!=1 or pairs[0][0]!='q' or not pairs[0][1].strip()
                or re.search(r'[\x00-\x20\x7f\\]',discovery)):
            raise ValueError('Expected a normal TikTok search discovery URL with only q')
    return {'schema':'visible-social-content-v1','platform':'tiktok','source_kind':'supplied_normal_browser_visible_export',
        'source_url':source['url'],'observed_source_url':value['source_url'],'requested_source_post_id':source['id'],
        'source_capture_schema':TIKTOK_SCHEMA,'browser_observation_attested_by_parser':False,
        'discovery_source_url':discovery,'discovery_reference_verified':False,
        'post':{'id':source['id'],'url':source['url'],'author_handle':author['handle'],
            'author_profile_url':author['url'],'author_name':_text(post.get('author_name'),'post display name',nullable=True,limit=200),
            'text':caption,'body_kind':'visible_video_caption','body_visible':_body_visible(caption),
            'published_display':_text(post.get('published_display'),'displayed post time',nullable=True,limit=200),
            'published_display_basis':_text(post.get('published_display_basis'),'displayed publication basis',nullable=True,limit=300),
            'absolute_published_at':None,'video_transcript_read':False},
        'comments':comments,'visible_top_level_blocks':len(comments),
        'visible_top_level_text_comments':sum(c['body_visible'] for c in comments),
        'visible_top_level_media_only_blocks':sum(c['media_only'] for c in comments),
        'visible_expanded_reply_blocks':len(replies),'visible_expanded_reply_text_comments':sum(c['body_visible'] for c in replies),
        'visible_text_comment_bodies':sum(c['body_visible'] for c in comments+replies),
        'server_comment_ids_available':False,'hierarchy_complete':False,'complete':False,
        'coverage':{'pages_read':pages,'reported_comment_count':reported,'comments_complete':False,
            'drawer_reported_comment_count':drawer,'displayed_counts_agree':computed_agreement,
            'sort_display':_text(supplied.get('sort'),'displayed comment sort',nullable=True,limit=200),
            'ui_group_relationships_observed':len(replies),'server_parent_relations_verified':0},
        'limitations':['Caption text is not an audio/video transcript.',
            'A displayed total is not the number of comment bodies returned.',
            'Expanded replies are grouped under an observed top-level UI block; their server-side direct parent is unknown.',
            'UI locators identify only this capture and never become invented platform comment IDs.',
            'Media-only blocks are preserved without OCR or invented text; unseen comments and dates are not inferred.']}

def parse_xiaohongshu_visible(value):
    value=_object(value,'visible export')
    if value.get('schema')!=XHS_SCHEMA:raise ValueError('Unsupported visible Xiaohongshu schema')
    if len(json.dumps(value,ensure_ascii=False).encode('utf-8'))>MAX_BYTES:raise ValueError('Visible export too large')
    source=canonical_xiaohongshu_url(value.get('source_url'))
    post=_object(value.get('post'),'visible Xiaohongshu note')
    if canonical_xiaohongshu_url(post.get('url'))!=source:raise ValueError('Note URL differs from requested source')
    if post.get('note_id')!=source['id']:raise ValueError('Explicit note ID disagrees with source URL')
    author=canonical_xiaohongshu_profile(post.get('author_profile_url'))
    if post.get('author_id') is not None and post['author_id']!=author['id']:
        raise ValueError('Explicit note author ID disagrees with the visible profile link')
    if post.get('body_kind')!='visible_note_text' or post.get('media_read') is not False:
        raise ValueError('This schema verifies visible note text, not image/video content')
    rows=value.get('comments')
    if not isinstance(rows,list) or len(rows)>100:raise ValueError('Invalid visible comment block list')
    comments=[];locators=set();dom_ids=set()
    for index,row in enumerate(rows):
        row=_object(row,'visible Xiaohongshu comment')
        locator=_text(row.get('locator'),'visible comment locator',limit=100)
        dom_id=_text(row.get('dom_comment_id'),'observed DOM comment ID',limit=24)
        if (not re.fullmatch(r'comment\[[1-9][0-9]{0,5}\]',locator) or locator in locators
                or not re.fullmatch(r'[0-9a-f]{24}',dom_id) or dom_id in dom_ids):
            raise ValueError('Invalid or duplicate observed comment locator/DOM ID')
        locators.add(locator);dom_ids.add(dom_id)
        if row.get('server_parent_id') is not None or row.get('comment_id') is not None:
            raise ValueError('DOM IDs must not be promoted into unverified server comment/parent IDs')
        profile=canonical_xiaohongshu_profile(row.get('author_profile_url'))
        sub=row.get('is_sub_reply');is_author=row.get('is_author');media=row.get('has_media')
        if any(type(flag) is not bool for flag in (sub,is_author,media)):
            raise ValueError('Expected observed boolean comment flags')
        if is_author and profile['id']!=author['id']:
            raise ValueError('Visible author badge contradicts the note author profile')
        group=row.get('displayed_under_comment_id')
        if group is not None and (not isinstance(group,str) or not re.fullmatch(r'[0-9a-f]{24}',group) or group==dom_id):
            raise ValueError('Invalid or self-referential UI group ID')
        if not sub and group is not None:raise ValueError('A top-level block cannot claim another top-level UI group')
        body=_text(row.get('text'),'visible comment text');visible=_body_visible(body)
        comments.append({'locator':locator,'dom_comment_id':dom_id,'dom_id_basis':'observed DOM attribute; not a verified server comment ID',
            'comment_id':None,'server_parent_id':None,'parent_relation_verified':False,'server_depth':None,
            'author_id':profile['id'],'author_profile_url':profile['url'],
            'author_name':_text(row.get('author_name'),'visible comment author',nullable=True,limit=200),
            'is_author_badge_visible':is_author,'text':body,'body_visible':visible,'has_media':media,'media_only':media and not visible,
            'body_kind':'visible_text' if visible else ('media_only_visible' if media else 'empty_or_unavailable'),
            'published_display':_text(row.get('published_display'),'displayed comment time',nullable=True,limit=200),
            'absolute_published_at':None,'is_sub_reply_ui':sub,'displayed_under_comment_id':group,
            'ui_nesting_level':2 if sub else 1,'source_locator':f'comments[{index}]'})
    by_id={row['dom_comment_id']:row for row in comments}
    for row in comments:
        parent=by_id.get(row['displayed_under_comment_id'])
        row['ui_group_in_returned_subset']=row['displayed_under_comment_id'] in by_id if row['displayed_under_comment_id'] else None
        row['ui_group_locator']=parent['locator'] if parent else None
        if parent and parent['is_sub_reply_ui']:raise ValueError('Displayed group root must be a top-level visible block')
    supplied=_object(value.get('coverage',{}),'visible coverage')
    pages=supplied.get('pages_read');reported=supplied.get('reported_comment_count')
    if pages is not None and (type(pages) is not int or not 1<=pages<=100):raise ValueError('Invalid observed pages_read')
    if reported is not None and (type(reported) is not int or reported<0):raise ValueError('Invalid displayed comment count')
    for key in ('ui_end_marker_present','ui_end_marker'):
        if supplied.get(key) is not None and type(supplied[key]) is not bool:
            raise ValueError('Every end-marker alias must be an observed boolean')
    for key in ('loaded_comment_nodes','loaded_comment_dom_nodes'):
        if supplied.get(key) is not None and type(supplied[key]) is not int:
            raise ValueError('Every loaded-node alias must be an integer')
    ui_end=supplied.get('ui_end_marker_present',supplied.get('ui_end_marker'))
    if ui_end is not None and type(ui_end) is not bool:raise ValueError('ui_end_marker must be an observed boolean')
    if 'ui_end_marker_present' in supplied and 'ui_end_marker' in supplied and supplied['ui_end_marker_present']!=supplied['ui_end_marker']:
        raise ValueError('End-marker aliases disagree')
    thread_end=supplied.get('visible_ui_thread_end_observed')
    if thread_end is not None and type(thread_end) is not bool:raise ValueError('UI thread-end observation must be boolean')
    loaded=supplied.get('loaded_comment_nodes',supplied.get('loaded_comment_dom_nodes'))
    if loaded is not None and (type(loaded) is not int or loaded!=len(comments)):
        raise ValueError('Declared loaded DOM count differs from the supplied comment nodes')
    if 'loaded_comment_nodes' in supplied and 'loaded_comment_dom_nodes' in supplied and supplied['loaded_comment_nodes']!=supplied['loaded_comment_dom_nodes']:
        raise ValueError('Loaded-node aliases disagree')
    discovery=_object(value.get('discovery',{}),'visible discovery metadata')
    discovery_path=discovery.get('source_path')
    if discovery_path is not None and discovery_path not in ('/search_result','/explore','/discovery/item'):
        raise ValueError('Unknown visible note discovery path')
    body=_text(post.get('text'),'visible note text')
    return {'schema':'visible-social-content-v1','platform':'xiaohongshu','source_kind':'supplied_normal_browser_visible_export',
        'source_url':source['url'],'observed_source_url':value['source_url'],'requested_source_post_id':source['id'],
        'source_capture_schema':XHS_SCHEMA,'browser_observation_attested_by_parser':False,
        'discovery':{'query':_text(discovery.get('query'),'visible search query',nullable=True,limit=200),
            'source_path':discovery_path,'selected_title':_text(discovery.get('selected_title'),'selected search title',nullable=True,limit=500)},
        'post':{'id':source['id'],'url':source['url'],'title':_text(post.get('title'),'visible note title',nullable=True,limit=1000),
            'author_id':author['id'],'author_profile_url':author['url'],
            'author_name':_text(post.get('author_name'),'visible note author',nullable=True,limit=200),
            'text':body,'body_visible':_body_visible(body),'body_kind':'visible_note_text','media_read':False,
            'published_display':_text(post.get('published_display'),'displayed note time',nullable=True,limit=200),
            'absolute_published_at':None},
        'comments':comments,'visible_comment_dom_nodes':len(comments),
        'visible_top_level_dom_nodes':sum(not row['is_sub_reply_ui'] for row in comments),
        'visible_text_comment_bodies':sum(row['body_visible'] for row in comments),
        'visible_media_only_blocks':sum(row['media_only'] for row in comments),
        'empty_or_unavailable_body_blocks':sum(not row['body_visible'] and not row['has_media'] for row in comments),
        'visible_sub_reply_dom_nodes':sum(row['is_sub_reply_ui'] for row in comments),
        'ui_group_links_in_returned_subset':sum(row['ui_group_in_returned_subset'] is True for row in comments),
        'server_comment_ids_verified':False,'hierarchy_complete':False,'complete':False,'server_completeness':'unknown',
        'coverage':{'pages_read':pages,'reported_comment_count':reported,'comments_complete':False,
            'ui_end_marker':ui_end,'ui_end_marker_present':ui_end,'visible_ui_thread_end_observed':thread_end,
            'loaded_comment_dom_nodes':len(comments),'loaded_comment_nodes':len(comments),
            'loaded_dom_nodes_match_reported_count':len(comments)==reported if reported is not None else None,
            'server_completeness':'unknown',
            'sort_display':_text(supplied.get('sort'),'displayed comment sort',nullable=True,limit=200),
            'capture_authentication_note':_text(supplied.get('authentication'),'capture authentication note',nullable=True,limit=300)},
        'limitations':['The export contains supplied normal-browser visible text; the parser does not read a session or attest the original browser observation.',
            'DOM comment IDs and visible UI grouping are retained separately from unverified server-side comment and parent IDs.',
            'Blank text without observed media stays unavailable, not an invented image-only comment.',
            'A visible end marker and matching UI counts do not establish server-side completeness.',
            'Relative dates/regions are preserved exactly; no year, absolute timestamp, unseen replies or completeness is inferred.']}

def parse_visible_social(value):
    if not isinstance(value,dict):raise ValueError('Expected visible export object')
    if isinstance(value.get('schema'),str) and value['schema'] in TIEBA_SCHEMAS:return parse_tieba_visible(value)
    if isinstance(value.get('schema'),str) and value['schema'] in DOMESTIC_SCHEMA_PLATFORMS:return parse_domestic_visible(value)
    if value.get('schema')==X_SCHEMA:return parse_x_visible(value)
    if value.get('schema')==TIKTOK_SCHEMA:return parse_tiktok_visible(value)
    if value.get('schema')==XHS_SCHEMA:return parse_xiaohongshu_visible(value)
    raise ValueError('Unsupported visible export schema; no platform content was inferred')

def parse_visible_json(text):
    if not isinstance(text,str) or len(text.encode('utf-8'))>MAX_BYTES:raise ValueError('Invalid visible JSON text')
    value=json.loads(text)
    if isinstance(value,dict) and isinstance(value.get('schema'),str) and value['schema'] in TIEBA_SCHEMAS:
        return parse_tieba_json(text)
    return parse_visible_social(value)
