"""Read-only parser for visible-youtube-video-v1; no fetch, files or hidden state.

This validates supplied visible-export consistency. It cannot attest the UI
observation, infer authors, or turn selected paragraphs/comments into full media.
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
from urllib.parse import parse_qsl, urlencode, urlsplit

SCHEMA='visible-youtube-video-v1'
MAX_BYTES=2_000_000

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

def _https_url(value):
    value=_text(value,'public URL',limit=4096)
    if re.search(r'[\x00-\x20\x7f\\]',value):raise ValueError('Ambiguous URL characters')
    try:parsed=urlsplit(value)
    except (ValueError,UnicodeError):raise ValueError('Malformed public URL authority') from None
    if (parsed.scheme!='https' or parsed.netloc!='www.youtube.com' or parsed.fragment
            or value!=parsed.geturl()):
        raise ValueError('Expected canonical public YouTube authority without userinfo, port or fragment')
    return parsed

def canonical_watch(value,*,comment=False):
    parsed=_https_url(value)
    if parsed.path!='/watch':raise ValueError('Expected a normal YouTube watch URL')
    try:pairs=parse_qsl(parsed.query,keep_blank_values=True,strict_parsing=True)
    except ValueError:raise ValueError('Malformed watch URL query') from None
    keys=[key for key,_ in pairs]
    allowed={'v','lc'} if comment else {'v'}
    if set(keys)!=allowed or len(keys)!=len(allowed) or len(set(keys))!=len(keys):
        raise ValueError('Only one v and, for comments, one lc are allowed; no extra or secret query keys')
    values=dict(pairs)
    video_id=values['v']
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',video_id):raise ValueError('Invalid public video ID')
    locator=values.get('lc')
    if comment and not re.fullmatch(r'[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*',locator or ''):
        raise ValueError('Invalid public comment URL locator')
    query=[('v',video_id)]+([('lc',locator)] if comment else [])
    return {'url':'https://www.youtube.com/watch?'+urlencode(query),'video_id':video_id,'lc':locator}

def _author_url(value):
    if value is None:return None
    parsed=_https_url(value)
    if parsed.query:raise ValueError('Author profile links cannot contain query parameters')
    if not (re.fullmatch(r'/@[A-Za-z0-9_.-]{1,100}/?',parsed.path)
            or re.fullmatch(r'/channel/[A-Za-z0-9_-]{24}/?',parsed.path)):
        raise ValueError('Expected an explicitly supplied public channel profile link')
    return value

def _displayed_handle(value):
    value=_text(value,'visible author handle',nullable=True,limit=101)
    if value is not None and (not value.startswith('@') or len(value)<2 or any(
            char.isspace() or unicodedata.category(char) in {'Cc','Cf'} for char in value)):
        raise ValueError('Invalid explicitly displayed author handle')
    return value

def _chapter_seconds(value):
    value=_text(value,'chapter time',limit=30)
    if not re.fullmatch(r'[0-9]+:[0-9]{2}(?::[0-9]{2})?',value):raise ValueError('Invalid displayed chapter time')
    parts=[int(part) for part in value.split(':')]
    if parts[-1]>59 or (len(parts)==3 and parts[-2]>59):raise ValueError('Invalid chapter clock component')
    return parts[0]*60+parts[1] if len(parts)==2 else parts[0]*3600+parts[1]*60+parts[2]

def _count(coverage,key):
    value=coverage.get(key)
    if value is not None and (type(value) is not int or value<0):raise ValueError('Invalid capture count: '+key)
    return value

def parse_visible_youtube(value):
    value=_object(value,'visible export')
    if value.get('schema')!=SCHEMA:raise ValueError('Unsupported visible YouTube schema')
    if len(json.dumps(value,ensure_ascii=False).encode('utf-8'))>MAX_BYTES:raise ValueError('Visible export too large')
    source=canonical_watch(value.get('source_url'))
    post=_object(value.get('post'),'visible video metadata')
    if post.get('video_id')!=source['video_id']:raise ValueError('Post video ID disagrees with requested source')
    if post.get('url') is not None and canonical_watch(post['url'])!=source:
        raise ValueError('Post URL disagrees with requested source')
    if post.get('media_watched') is not False:raise ValueError('This schema is selected metadata/text, not watched media')
    coverage=_object(value.get('coverage'),'visible selection coverage')
    if coverage.get('description_auto_summary_excluded') is not True:
        raise ValueError('Selected uploader paragraphs require explicit automatic-summary exclusion')
    for owner in (value,post):
        if any(owner.get(key) for key in ('automatic_summary','auto_summary','description_auto_summary')):
            raise ValueError('Automatic summaries are outside this selected-uploader-text schema')
    description=_text(post.get('description_selection'),'selected uploader description')
    selection_scope=_text(post.get('description_selection_scope'),'description selection scope',limit=2000)
    if not selection_scope.strip():raise ValueError('Description selection scope must be explicit')
    rows=value.get('comments')
    if not isinstance(rows,list) or len(rows)>200:raise ValueError('Invalid selected comment list')
    comments=[];seen=set()
    for index,row in enumerate(rows):
        row=_object(row,'selected visible comment')
        identity=canonical_watch(row.get('url'),comment=True)
        if identity['video_id']!=source['video_id']:raise ValueError('Selected comment belongs to a different video')
        if identity['lc'] in seen:raise ValueError('Duplicate public lc locator in selected comments')
        seen.add(identity['lc'])
        if row.get('server_parent_id') is not None or row.get('parent_id') is not None:
            raise ValueError('This visible schema does not verify server-side comment ancestry')
        group_url=row.get('displayed_under_url')
        group=canonical_watch(group_url,comment=True) if group_url is not None else None
        if group and (group['video_id']!=source['video_id'] or group['lc']==identity['lc']):
            raise ValueError('Displayed UI group is another video or self-referential')
        body=_text(row.get('body'),'selected visible comment body')
        handle=_displayed_handle(row.get('author_handle'))
        comments.append({'url':identity['url'],'observed_url':row['url'],'public_comment_locator':identity['lc'],
            'comment_id':None,'comment_id_basis':'Observed public URL lc; not verified through a platform API',
            'author_handle':handle,'author_id':None,'author_profile_url':None,
            'author_attribution':('explicitly supplied visible handle only; not inferred from URL or surrounding author' if handle is not None else 'not_provided'),
            'text':body,'body_visible':_body_visible(body),
            'body_kind':'visible_text' if _body_visible(body) else 'empty_or_unavailable',
            'displayed_time':_text(row.get('displayed_time'),'displayed comment time',nullable=True,limit=200),
            'absolute_published_at':None,'displayed_under_url':group['url'] if group else None,
            'ui_group_locator':group['lc'] if group else None,'server_parent_id':None,'server_depth':None,
            'parent_relation_verified':False,'source_locator':f'comments[{index}]'})
    by_locator={row['public_comment_locator']:row for row in comments}
    for row in comments:
        group=row['ui_group_locator']
        row['ui_group_in_returned_subset']=group in by_locator if group is not None else None
        visited={row['public_comment_locator']}
        while group in by_locator:
            if group in visited:raise ValueError('Contradictory cyclic UI grouping')
            visited.add(group);group=by_locator[group]['ui_group_locator']
    ungrouped=sum(row['displayed_under_url'] is None for row in comments)
    grouped=len(comments)-ungrouped
    saved_top=_count(coverage,'selected_top_comments_saved')
    saved_replies=_count(coverage,'selected_expanded_replies_saved')
    if saved_top is not None and saved_top!=ungrouped:raise ValueError('Saved ungrouped selection count disagrees with selected rows')
    if saved_replies is not None and saved_replies!=grouped:raise ValueError('Saved grouped selection count disagrees with selected rows')
    observed_top=_count(coverage,'top_threads_observed')
    if observed_top is not None and observed_top<ungrouped:raise ValueError('Selected ungrouped rows exceed the declared observed top-thread count')
    reported=_count(coverage,'reported_comments')
    button_count=_count(coverage,'expanded_button_reported_replies')
    chapters=post.get('chapters')
    if not isinstance(chapters,list) or len(chapters)>200:raise ValueError('Invalid selected chapter list')
    parsed_chapters=[];previous=-1
    for chapter in chapters:
        chapter=_object(chapter,'displayed chapter');seconds=_chapter_seconds(chapter.get('time'))
        if seconds<=previous:raise ValueError('Chapter times are duplicated or out of order')
        previous=seconds
        title=_text(chapter.get('title'),'displayed chapter title',limit=1000)
        if not title.strip():raise ValueError('Empty chapter title')
        parsed_chapters.append({'time':chapter['time'],'time_seconds':seconds,'title':title,'media_observed':False})
    return {'schema':'visible-youtube-content-v1','platform':'youtube','source_kind':'supplied_normal_browser_visible_export',
        'source_capture_schema':SCHEMA,'source_url':source['url'],'video_id':source['video_id'],
        'browser_observation_attested_by_parser':False,
        'post':{'video_id':source['video_id'],'url':source['url'],
            'title':_text(post.get('title'),'visible video title',limit=2000),
            'author_name':_text(post.get('author'),'visible uploader name',nullable=True,limit=200),
            'author_url':_author_url(post.get('author_url')),'author_id':None,
            'displayed_publication':_text(post.get('displayed_publication'),'displayed publication string',nullable=True,limit=500),
            'absolute_published_at':None,'description_selection':description,'description_body_visible':_body_visible(description),
            'description_selection_scope':selection_scope,'description_complete':False,
            'description_kind':'selected_uploader_paragraphs','automatic_summary_included':False,
            'chapters':parsed_chapters,'chapter_count':len(parsed_chapters),
            'media_watched':False,'video_content_read':False,'transcript_read':False},
        'comments':comments,'selected_comment_items':len(comments),
        'selected_text_comment_bodies':sum(row['body_visible'] for row in comments),
        'selected_ungrouped_comment_items':ungrouped,'selected_ui_grouped_reply_items':grouped,
        'server_parent_relations_verified':0,'server_completeness':'unknown','complete':False,
        'coverage':{'capture_reported_comment_count':reported,'capture_reported_top_threads_observed':observed_top,
            'selected_top_comments_saved':saved_top,'selected_expanded_replies_saved':saved_replies,
            'expanded_button_reported_replies':button_count,
            'selected_grouped_count_matches_button_reported':grouped==button_count if button_count is not None else None,
            'comments_complete':False,'description_complete':False,'description_auto_summary_excluded':True,
            'server_completeness':'unknown'},
        'limitations':['Uploader description is a selected text excerpt; omitted promotional/signature text does not become a complete description.',
            'Chapter labels, video metadata and description text do not prove video/audio content was read.',
            'Comment lc values are public URL locators; their punctuation is not used to infer authors or server parent IDs.',
            'Displayed grouping is a UI association only. Missing parents stay outside the selected subset.',
            'Reported totals, observed thread counts and reply-button counts are separate from the selected returned bodies.',
            'Displayed relative dates and mixed view/date strings are retained without inferring absolute publication times.']}
