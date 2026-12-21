"""Pure stdlib parser for supplied visible-tumblr-conversation-v1 captures.

No network, files, RSS, hidden browser state or credentials. Consistency checks
do not attest that the caller actually observed the normal browser page.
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

import json
import re
import unicodedata
from urllib.parse import unquote, urlsplit

SCHEMA='visible-tumblr-conversation-v1'
MAX_BYTES=2_000_000
BLOG=r'[A-Za-z0-9-]{1,64}'
POST_ID=r'[1-9][0-9]{0,19}'
LOCATOR=r'comment\[(?:0|[1-9][0-9]{0,5})\]'

def _object(value,label):
    if not isinstance(value,dict):raise ValueError('Expected '+label+' object')
    return value

def _text(value,label,*,nullable=False,limit=200_000):
    if nullable and value is None:return None
    if not isinstance(value,str) or len(value)>limit:raise ValueError('Invalid '+label)
    return value

def _body_visible(text):
    return any(not char.isspace() and unicodedata.category(char) not in {'Cc','Cf'}
        and not 0xFE00<=ord(char)<=0xFE0F and not 0xE0100<=ord(char)<=0xE01EF for char in text)

def _blog(value):
    value=_text(value,'explicit blog identifier',limit=64)
    if not re.fullmatch(BLOG,value):raise ValueError('Invalid explicit blog identifier')
    return value.casefold()

def _url(value):
    value=_text(value,'public Tumblr URL',limit=4096)
    if re.search(r'[\x00-\x20\x7f\\]',value):raise ValueError('Ambiguous public URL characters')
    try:parsed=urlsplit(value)
    except (ValueError,UnicodeError):raise ValueError('Malformed public URL authority') from None
    if (parsed.scheme!='https' or not parsed.hostname or parsed.netloc!=parsed.hostname
            or parsed.query or parsed.fragment or parsed.geturl()!=value):
        raise ValueError('Public URL must be HTTPS without userinfo, port, query or fragment')
    return parsed

def canonical_tumblr_post(value):
    parsed=_url(value)
    if parsed.hostname=='www.tumblr.com':
        match=re.fullmatch(r'/('+BLOG+r')/('+POST_ID+r')(?:/([A-Za-z0-9_%~.+-]+))?/?',parsed.path)
        if not match:raise ValueError('Expected a normal Tumblr post permalink')
        blog=match.group(1).casefold();post_id=match.group(2);slug=match.group(3)
    else:
        host=re.fullmatch('('+BLOG+r')\.tumblr\.com',parsed.hostname)
        match=re.fullmatch(r'/post/('+POST_ID+r')(?:/([A-Za-z0-9_%~.+-]+))?/?',parsed.path)
        if not host or not match:raise ValueError('Expected a first-party public Tumblr post permalink')
        blog=host.group(1).casefold();post_id=match.group(1);slug=match.group(2)
    if slug:
        for _ in range(2):slug=unquote(slug)
        if re.search(r'[/\\?#\x00-\x20\x7f]',slug):raise ValueError('Encoded post path delimiters are not accepted')
    return {'blog':blog,'id':post_id,'url':f'https://www.tumblr.com/{blog}/{post_id}'}

def canonical_tumblr_profile(value):
    parsed=_url(value)
    if parsed.hostname=='www.tumblr.com':
        match=re.fullmatch(r'/('+BLOG+r')/?',parsed.path)
        if not match:raise ValueError('Expected a normal public blog profile URL')
        blog=match.group(1).casefold()
    else:
        match=re.fullmatch('('+BLOG+r')\.tumblr\.com',parsed.hostname)
        if not match or parsed.path not in ('','/'):raise ValueError('Expected a normal public blog profile URL')
        blog=match.group(1).casefold()
    return {'blog':blog,'url':f'https://www.tumblr.com/{blog}'}

def _post(value,label):
    value=_object(value,label)
    identity=canonical_tumblr_post(value.get('url'))
    if value.get('id')!=identity['id'] or _blog(value.get('blog'))!=identity['blog']:
        raise ValueError('Explicit post blog/ID disagrees with permalink')
    if value.get('media_read') is not False:raise ValueError('This visible-text schema does not verify media content')
    body=_text(value.get('body'),'visible post body')
    return identity,{'id':identity['id'],'blog':identity['blog'],'url':identity['url'],'observed_url':value['url'],
        'body':body,'body_visible':_body_visible(body),'media_read':False,'absolute_published_at':None}

def _count(value,key):
    item=value.get(key)
    if item is not None and (type(item) is not int or item<0):raise ValueError('Invalid captured count: '+key)
    return item

def parse_visible_tumblr(value):
    value=_object(value,'visible capture')
    if value.get('schema')!=SCHEMA:raise ValueError('Unsupported visible Tumblr schema')
    if len(json.dumps(value,ensure_ascii=False).encode('utf-8'))>MAX_BYTES:raise ValueError('Visible capture too large')
    source=canonical_tumblr_post(value.get('source_url'))
    page,parsed_page=_post(value.get('page_post'),'page post')
    original,parsed_original=_post(value.get('original_post'),'visible original post')
    if source!=page:raise ValueError('Requested source does not match the displayed page post')
    reblog=value['page_post'].get('is_reblog_visible')
    if type(reblog) is not bool:raise ValueError('is_reblog_visible must be an observed boolean')
    if reblog==(page==original):raise ValueError('Original/reblog flag contradicts page and original identities')
    if page['id']==original['id'] and page['blog']!=original['blog']:
        raise ValueError('One post ID cannot have conflicting supplied blog identities')
    if page==original and parsed_page['body']!=parsed_original['body']:
        raise ValueError('This schema requires one consistent visible body for the same original post identity')
    family=_object(value.get('source_family'),'visible source family')
    if (_blog(family.get('visible_original_blog'))!=original['blog']
            or family.get('visible_original_post_id')!=original['id']):
        raise ValueError('Visible original family anchor disagrees with the original post')
    if family.get('comments_directly_target_page_post_verified') is not False:
        raise ValueError('This schema does not establish direct response to page-post wording')
    separately=value['original_post'].get('separately_read_original_url')
    if separately is not None and canonical_tumblr_post(separately)!=original:
        raise ValueError('Separate original observation refers to another post')
    parsed_page.update(is_reblog_visible=reblog,body_attributed_blog=page['blog'],
        body_kind='visible_reblog_added_text' if reblog else 'visible_original_text',
        displayed_time=_text(value['page_post'].get('displayed_time'),'displayed page time',nullable=True,limit=300))
    parsed_original.update(body_attributed_blog=original['blog'],body_kind='visible_original_text',
        title=_text(value['original_post'].get('title'),'visible original title',nullable=True,limit=1000),
        separately_read_original_url=separately,
        body_basis=_text(value['original_post'].get('body_basis'),'original body observation basis',nullable=True,limit=2000),
        displayed_time_on_original_blog=_text(value['original_post'].get('displayed_time_on_original_blog'),'original-blog displayed time',nullable=True,limit=300),
        displayed_time_on_reblog_trail=_text(value['original_post'].get('displayed_time_on_reblog_trail'),'trail displayed time',nullable=True,limit=300))
    coverage=_object(value.get('coverage'),'visible comments coverage')
    if coverage.get('selected_tab')!='comments' or coverage.get('recommended_posts_included') is not False:
        raise ValueError('Only the selected comments panel without recommended posts is supported')
    rows=value.get('comments')
    if not isinstance(rows,list) or len(rows)>300:raise ValueError('Invalid visible comment list')
    comments=[];seen=set()
    for index,row in enumerate(rows):
        row=_object(row,'visible comment')
        locator=_text(row.get('locator'),'visible comment locator',limit=100)
        if not re.fullmatch(LOCATOR,locator) or locator in seen:raise ValueError('Invalid or duplicate visible comment locator')
        seen.add(locator)
        for key in ('kind','type','note_type'):
            if key in row and row[key] not in ('comment','reply'):
                raise ValueError('Like/reblog/original-post markers are not comment bodies')
        profile=canonical_tumblr_profile(row.get('author_url'))
        author=_blog(row.get('author_blog'))
        if author!=profile['blog']:raise ValueError('Comment author blog disagrees with visible profile URL')
        badge=row.get('is_original_author_badge_visible')
        if type(badge) is not bool or (badge and author!=original['blog']):
            raise ValueError('Original-author badge contradicts the visible original author')
        if row.get('server_comment_id') is not None or row.get('server_parent_id') is not None:
            raise ValueError('Visible locators/UI groups do not verify server comment or parent IDs')
        group=row.get('displayed_under_locator')
        if group is not None and (not isinstance(group,str) or not re.fullmatch(LOCATOR,group) or group==locator):
            raise ValueError('Invalid or self-referential UI group locator')
        body=_text(row.get('body'),'visible comment body');visible=_body_visible(body)
        comments.append({'locator':locator,'author_blog':author,'author_url':profile['url'],
            'body':body,'body_visible':visible,'body_kind':'visible_text' if visible else 'empty_or_unavailable',
            'is_original_author_badge_visible':badge,'displayed_under_locator':group,
            'server_comment_id':None,'server_parent_id':None,'server_depth':None,'parent_relation_verified':False,
            'notes_display_family_anchor':original['url'],'direct_response_to_page_post_verified':False,
            'displayed_time':_text(row.get('displayed_time'),'displayed comment time',nullable=True,limit=300),
            'absolute_published_at':None,'interpretation':'not_evaluated','source_locator':f'comments[{index}]'})
    by_locator={row['locator']:row for row in comments}
    for row in comments:
        group=row['displayed_under_locator'];row['ui_group_in_returned_subset']=group in by_locator if group else None
        visited={row['locator']}
        while group in by_locator:
            if group in visited:raise ValueError('Contradictory cyclic UI grouping')
            visited.add(group);group=by_locator[group]['displayed_under_locator']
    bodies=sum(row['body_visible'] for row in comments)
    top=sum(row['displayed_under_locator'] is None for row in comments);grouped=len(comments)-top
    for key,actual in [('visible_comment_bodies',bodies),('visible_top_level_items',top),('visible_grouped_replies',grouped)]:
        captured=_count(coverage,key)
        if captured is not None and captured!=actual:raise ValueError('Captured visible count disagrees with supplied comment rows: '+key)
    counts={key:_count(coverage,key) for key in ('reported_notes','reported_comments','reported_reblogs','reported_likes',
        'reply_expansions_performed','more_reply_buttons_visible_after')}
    parts=[counts[key] for key in ('reported_comments','reported_reblogs','reported_likes')]
    components=sum(parts) if all(part is not None for part in parts) else None
    pagination=value.get('notes_pagination_observation')
    parsed_pagination=None
    if pagination is not None:
        pagination=_object(pagination,'separate notes pagination observation')
        target=pagination.get('separate_original_blog_page')
        if target is not None and canonical_tumblr_post(target)!=original:raise ValueError('Notes pagination observation refers to another original')
        duplicate=pagination.get('duplicate_original_marker_possible')
        if duplicate is not None and type(duplicate) is not bool:raise ValueError('Invalid marker observation flag')
        excluded=pagination.get('not_counted_as_two_comments')
        # This is a capture-exporter flag; no numeric marker count is assumed.
        if excluded is not None and excluded is not True:
            raise ValueError('Capture does not affirm that original-post markers were excluded from comment rows')
        parsed_pagination={'separate_original_blog_page':target,'more_notes_clicks':_count(pagination,'more_notes_clicks'),
            'original_post_marker_dom_rows':_count(pagination,'original_post_marker_DOM_rows_after'),
            'duplicate_original_marker_possible':duplicate,'capture_marker_exclusion_asserted':excluded,
            'original_post_markers_counted_as_comment_bodies':False}
    tags=value.get('tags_read',[])
    if not isinstance(tags,list) or len(tags)>100 or any(not isinstance(tag,str) or len(tag)>500 for tag in tags):
        raise ValueError('Invalid supplied visible tag list')
    return {'schema':'visible-tumblr-content-v1','platform':'tumblr','source_capture_schema':SCHEMA,
        'source_kind':'supplied_normal_browser_visible_export','browser_observation_attested_by_parser':False,
        'source_url':source['url'],'observed_source_url':value['source_url'],
        'page_post':parsed_page,'original_post':parsed_original,
        'source_family':{'visible_original_blog':original['blog'],'visible_original_post_id':original['id'],
            'notes_display_family_anchor':original['url'],'server_family_id':None,
            'comments_directly_target_page_post_verified':False,
            'basis':_text(family.get('basis'),'visible family observation basis',nullable=True,limit=2000)},
        'comments':comments,'comment_items_returned':len(comments),'visible_text_comment_bodies':bodies,
        'visible_ui_ungrouped_items':top,'visible_ui_grouped_items':grouped,
        'ui_group_links_in_returned_subset':sum(row['ui_group_in_returned_subset'] is True for row in comments),
        'server_parent_relations_verified':0,'complete':False,'server_completeness':'unknown',
        'coverage':{**counts,'selected_tab':'comments','sort_display':_text(coverage.get('sort'),'displayed sort',nullable=True,limit=300),
            'reported_note_components_sum':components,
            'reported_notes_match_components':components==counts['reported_notes'] if components is not None and counts['reported_notes'] is not None else None,
            'visible_bodies_match_reported_comments':bodies==counts['reported_comments'] if counts['reported_comments'] is not None else None,
            'comments_complete':False,'server_completeness':'unknown','recommended_posts_included':False,
            'comment_display_scope':'Visible notes/comments on page post with the supplied original-family anchor; direct response to page-post wording is unverified.'},
        'notes_pagination_observation':parsed_pagination,'tags_read':list(tags),'tag_authorship_attested_by_parser':False,
        'limitations':['Original text, page reblog-added text and each comment retain separate author attribution.',
            'A visible original-post family anchor does not establish that comments directly answer the page reblog wording.',
            'UI grouping, body mentions and displayed ordering never become server parent IDs.',
            'Zero remaining expansion buttons and matching displayed counts do not establish server-side completeness.',
            'Original-post markers, likes and reblogs are not counted as textual comments.',
            'No media, absolute date or stance is inferred from caption/tag/comment text.']}
