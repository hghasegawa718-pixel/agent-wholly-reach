"""Pure parsers for supplied Weibo/Douyin visible exports; no I/O or inference.

The parser checks supplied identity and capture consistency. It does not attest
the browser observation, read media, verify allegations, or classify stances.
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

MAX_BYTES = 2_000_000
WEIBO_SCHEMA = 'visible-weibo-post-v1'
DOUYIN_SCHEMA = 'visible-douyin-post-v1'
DOMESTIC_SCHEMA_PLATFORMS = {WEIBO_SCHEMA: 'weibo', DOUYIN_SCHEMA: 'douyin'}
_CONTROL = re.compile(r'^(?:回复|点赞|分享|转发|评论|展开|收起|查看更多|加载更多|暂时没有更多评论|暂无评论|展开\s*\d+\s*条回复|\d+\s*条回复)(?:\s*[（(]\d+[）)])?$')


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError('Expected ' + label + ' object')
    return value


def _secret_reference(text):
    decoded = text
    for _ in range(3):
        decoded = unquote(decoded)
    key = re.compile(r'token|secret|session|cookie|pass(?:word|wd)|signature|(?:api|access).?key|auth|bearer|csrf|xsrf|jwt|(?:^|[_-])(?:sig|ticket|a[_-]?bogus|x[_-]?bogus|w[_-]?rid)(?:$|[_-])', re.I)
    if any(key.search(part) for part in re.findall(r'[?&#]([^?&#=\s]+)=', decoded)):
        return True
    for url in re.findall(r'https?://[^\s<>"\']+', decoded, re.I):
        try:
            parsed = urlsplit(url)
            if parsed.username is not None or parsed.password is not None:
                return True
        except ValueError:
            return True
    return False


def _text(value, label, *, nullable=False, limit=200_000):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError('Invalid ' + label)
    if _secret_reference(value):
        raise ValueError('Secret-bearing reference in ' + label + '; remove it before parsing')
    return value


def _visible(text):
    return any(not char.isspace() and unicodedata.category(char) not in {'Cc', 'Cf'}
               and not 0xFE00 <= ord(char) <= 0xFE0F
               and not 0xE0100 <= ord(char) <= 0xE01EF for char in text)


def _substantive(text):
    # A standalone visible @mention remains visible text, but not substantive
    # comment prose. This never extracts or verifies the mentioned identity.
    # Punctuation terminates this conservative lexical mention span. Without
    # DOM mention boundaries, adjacent prose after punctuation must stay prose.
    return _visible(re.sub(r'@[^\s@，,。!！?？:：;；、<>\[\]{}()（）“”‘’]+', '', text))


def _body(value, label):
    result = _text(value, label)
    rendered = ''.join(char for char in result if unicodedata.category(char) not in {'Cc', 'Cf'}
                       and not 0xFE00 <= ord(char) <= 0xFE0F
                       and not 0xE0100 <= ord(char) <= 0xE01EF)
    if _CONTROL.fullmatch(rendered.strip()):
        raise ValueError('Ambiguous standalone UI control in ' + label)
    return result


def _bounded(value, schema):
    _object(value, 'visible export')
    if value.get('schema') != schema:
        raise ValueError('Unsupported visible domestic schema')
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise ValueError('Visible export must be finite, acyclic UTF-8 JSON') from None
    if len(encoded) > MAX_BYTES:
        raise ValueError('Visible export too large')


def _url(value):
    value = _text(value, 'URL', limit=4096)
    if re.search(r'[\x00-\x20\x7f\\]', value):
        raise ValueError('Ambiguous URL characters')
    try:
        parsed = urlsplit(value)
        invalid = (parsed.scheme != 'https' or not parsed.hostname or parsed.netloc != parsed.hostname
                   or parsed.query or parsed.fragment or value != parsed.geturl())
    except ValueError:
        raise ValueError('Invalid canonical URL') from None
    if invalid:
        raise ValueError('Expected canonical HTTPS URL without userinfo, port, query or fragment')
    return parsed


def canonical_weibo_url(value):
    parsed = _url(value)
    match = re.fullmatch(r'/([1-9][0-9]{0,24})/([A-Za-z0-9]{1,32})/?', parsed.path)
    if parsed.hostname != 'weibo.com' or not match:
        raise ValueError('Expected canonical Weibo author/post URL')
    uid, bid = match.groups()
    return {'url': f'https://weibo.com/{uid}/{bid}', 'author_id': uid, 'id': bid}


def canonical_weibo_profile(value):
    parsed = _url(value)
    match = re.fullmatch(r'/u/([1-9][0-9]{0,24})/?', parsed.path)
    if parsed.hostname != 'weibo.com' or not match:
        raise ValueError('Expected canonical Weibo numeric profile URL')
    uid = match.group(1)
    return {'url': f'https://weibo.com/u/{uid}', 'id': uid}


def canonical_douyin_url(value):
    parsed = _url(value)
    match = re.fullmatch(r'/video/([1-9][0-9]{0,24})/?', parsed.path)
    if parsed.hostname != 'www.douyin.com' or not match:
        raise ValueError('Expected canonical Douyin video URL')
    post_id = match.group(1)
    return {'url': 'https://www.douyin.com/video/' + post_id, 'id': post_id}


def _optional_identity(value, field, expected):
    supplied = value.get(field)
    if supplied is not None and (not isinstance(supplied, str) or supplied != expected):
        raise ValueError('Explicit ' + field + ' disagrees with source identity')


def _associated_post(row, source, canonical):
    for field in ('post_url', 'source_url'):
        if row.get(field) is not None and canonical(row[field]) != source:
            raise ValueError('Comment source URL disagrees with containing post')
    _optional_identity(row, 'source_post_id', source['id'])


def _no_server_identity(row):
    for field in ('server_comment_id', 'server_parent_id', 'comment_id', 'parent_id',
                  'parent_locator', 'parent_url', 'displayed_under_comment_id', 'server_depth'):
        if row.get(field) is not None:
            raise ValueError('This capture schema does not verify comment IDs or parent relations')
    if row.get('parent_relation_verified') is not None and row['parent_relation_verified'] is not False:
        raise ValueError('This capture schema does not verify parent relations')


def _count(value, key):
    result = value.get(key)
    if result is not None and (type(result) is not int or not 0 <= result <= 1_000_000_000):
        raise ValueError('Invalid observed count: ' + key)
    return result


def _false_or_absent(value, *keys):
    for key in keys:
        if value.get(key) is not None and value[key] is not False:
            raise ValueError('Unsupported verification/completeness claim: ' + key)


def _observed_bool(value, key, *, default=None):
    result = value.get(key, default)
    if result is not None and type(result) is not bool:
        raise ValueError('Invalid observed boolean: ' + key)
    return result


def _base(platform, source, schema, observed):
    return {'schema': 'visible-social-content-v1', 'platform': platform,
            'source_kind': 'supplied_normal_browser_visible_export', 'source_url': source['url'],
            'observed_source_url': observed, 'requested_source_post_id': source['id'],
            'source_capture_schema': schema, 'browser_observation_attested_by_parser': False,
            'server_comment_ids_verified': False, 'hierarchy_complete': False, 'complete': False,
            'server_completeness': 'unknown', 'stance_analysis_performed': False}


def parse_weibo_visible(value):
    _bounded(value, WEIBO_SCHEMA)
    source = canonical_weibo_url(value.get('source_url'))
    post = _object(value.get('post'), 'visible Weibo post')
    if post.get('url') is not None and canonical_weibo_url(post['url']) != source:
        raise ValueError('Post URL differs from requested source')
    author = canonical_weibo_profile(post.get('author_url'))
    if author['id'] != source['author_id']:
        raise ValueError('Post author profile disagrees with source author ID')
    _optional_identity(post, 'author_id', author['id'])
    _optional_identity(post, 'post_id', source['id'])
    if post.get('body_kind') not in (None, 'visible_post_text'):
        raise ValueError('Unsupported visible Weibo post body kind')
    _false_or_absent(post, 'media_read', 'video_transcript_read')
    body = _body(post.get('body'), 'visible post body')
    rows = value.get('comments')
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError('Expected at most 100 supplied visible comment rows')
    comments = []; seen = set()
    for row in rows:
        row = _object(row, 'visible Weibo comment')
        locator = _text(row.get('source_locator'), 'visible comment locator', limit=100)
        if not re.fullmatch(r'visible_comment\[(?:0|[1-9][0-9]{0,5})\]', locator) or locator in seen:
            raise ValueError('Invalid or duplicate visible comment locator')
        seen.add(locator)
        _no_server_identity(row); _associated_post(row, source, canonical_weibo_url)
        profile = canonical_weibo_profile(row.get('author_url'))
        _optional_identity(row, 'author_id', profile['id'])
        badge = _observed_bool(row, 'is_author')
        if badge and profile['id'] != author['id']:
            raise ValueError('Comment author badge conflicts with post author')
        text = _body(row.get('body'), 'visible comment body')
        image = _observed_bool(row, 'has_unread_image', default=False)
        visible = _visible(text); substantive = _substantive(text)
        kind = row.get('body_kind')
        if kind not in (None, 'visible_comment_text', 'mention_only_with_unread_image', 'unread_image_only', 'unavailable'):
            raise ValueError('Unsupported comment body kind; UI controls are not comments')
        if kind == 'mention_only_with_unread_image' and (not image or not visible or substantive):
            raise ValueError('Mention/image classification contradicts supplied body')
        if kind == 'unread_image_only' and (not image or visible):
            raise ValueError('Image-only classification contradicts supplied body')
        if kind == 'unavailable' and (visible or image):
            raise ValueError('Unavailable classification contradicts supplied body')
        comments.append({'source_locator': locator, 'comment_id': None, 'server_parent_id': None,
                         'parent_relation_verified': False, 'server_depth': None,
                         'author_id': profile['id'], 'author_profile_url': profile['url'],
                         'author_name': _text(row.get('author'), 'comment display name', nullable=True, limit=200),
                         'is_author_badge_visible': badge, 'text': text, 'body_visible': visible,
                         'substantive_text_body_visible': substantive, 'has_unread_image': image,
                         'media_read': False, 'media_only': bool(image and not visible),
                         'body_kind': ('mention_only_with_unread_image' if image and visible and not substantive else
                                       'visible_text' if substantive else 'mention_only' if visible else
                                       'unread_image_only' if image else 'empty_or_unavailable'),
                         'published_display': _text(row.get('displayed_time'), 'comment displayed time', nullable=True, limit=200),
                         'absolute_published_at': None})
    coverage = _object(value.get('coverage', {}), 'visible coverage')
    _false_or_absent(coverage, 'comments_complete', 'server_tree_complete')
    counts = {key: _count(coverage, key) for key in ('reported_comments', 'visible_comment_rows', 'substantive_text_bodies', 'mention_plus_unread_image')}
    substantive_count = sum(row['substantive_text_body_visible'] for row in comments)
    mention_images = sum(row['body_kind'] == 'mention_only_with_unread_image' for row in comments)
    for key, actual in [('visible_comment_rows', len(comments)), ('substantive_text_bodies', substantive_count), ('mention_plus_unread_image', mention_images)]:
        if counts[key] is not None and counts[key] != actual:
            raise ValueError('Declared supplied row count contradicts parsed bodies: ' + key)
    result = _base('weibo', source, WEIBO_SCHEMA, value['source_url'])
    result.update(post={'id': source['id'], 'url': source['url'], 'author_id': author['id'],
                        'author_profile_url': author['url'], 'author_name': _text(post.get('author'), 'post display name', nullable=True, limit=200),
                        'text': body, 'body_visible': _visible(body), 'body_kind': 'visible_post_text',
                        'published_display': _text(post.get('displayed_time'), 'post displayed time', nullable=True, limit=200),
                        'absolute_published_at': None, 'media_read': False}, comments=comments,
                  visible_comment_rows=len(comments), visible_text_comment_bodies=substantive_count,
                  visible_literal_text_comment_rows=sum(row['body_visible'] for row in comments),
                  mention_only_with_unread_image_rows=mention_images,
                  visible_media_only_blocks=sum(row['media_only'] for row in comments),
                  empty_or_unavailable_body_blocks=sum(not row['body_visible'] and not row['has_unread_image'] for row in comments),
                  coverage={'reported_comment_count': counts['reported_comments'], 'supplied_comment_rows': len(comments),
                            'sort_display': _text(coverage.get('selected_sort'), 'displayed sort', nullable=True, limit=200),
                            'comments_complete': False, 'server_tree_complete': False, 'server_completeness': 'unknown'},
                  limitations=['Only supplied visible text is parsed; the parser does not attest a browser observation.',
                               'An @mention with unread image is retained separately from substantive comment prose; no image text is inferred.',
                               'UI locators are capture-local and do not establish server comment IDs, parents or depth.',
                               'Displayed times and participant accusations remain unverified; no stance, year or regulatory action is inferred.'])
    return result


def _douyin_discovery(value, source):
    value = _object(value, 'visible discovery metadata')
    raw = value.get('source_url')
    if raw is not None:
        raw = _text(raw, 'visible search discovery URL', limit=4096)
        try:
            parsed = urlsplit(raw); pairs = parse_qsl(parsed.query, keep_blank_values=True)
        except ValueError:
            raise ValueError('Invalid visible search discovery URL') from None
        if (parsed.scheme != 'https' or parsed.netloc != 'www.douyin.com' or parsed.fragment
                or not re.fullmatch(r'/jingxuan/search/[^/]+', parsed.path)
                or pairs not in ([], [('type', 'general')]) or raw != parsed.geturl()
                or re.search(r'[\x00-\x20\x7f\\]', raw)):
            raise ValueError('Expected normal Douyin visible search URL with only optional type=general')
    query = _text(value.get('query'), 'visible search query', nullable=True, limit=200)
    if raw and query is not None and unquote(urlsplit(raw).path.rsplit('/', 1)[1]) != query:
        raise ValueError('Search query disagrees with visible search path')
    ids = value.get('candidate_video_dom_ids', [])
    if not isinstance(ids, list) or len(ids) > 100 or any(not isinstance(item, str) or not re.fullmatch(r'[1-9][0-9]{0,24}', item) for item in ids) or len(set(ids)) != len(ids):
        raise ValueError('Invalid observed search candidate DOM IDs')
    count = _count(value, 'candidate_count')
    if count is not None and count != len(ids):
        raise ValueError('Search candidate count differs from supplied DOM IDs')
    if ids and source['id'] not in ids:
        raise ValueError('Followed source is not among the supplied discovery candidates')
    return {'source_url': raw, 'query': query, 'candidate_video_dom_ids': ids,
            'candidate_count': count, 'candidate_originals_read_verified': False,
            'candidate_ids_basis': 'supplied visible search DOM identifiers; not original-post reads'}


def _projection(value):
    if value is None:
        return None
    value = _object(value, 'projection provenance')
    if value.get('kind') != 'local_contract_projection':
        raise ValueError('Unsupported projection provenance kind')
    digest = value.get('source_file_sha256')
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('Invalid source artifact SHA256')
    artifact = _text(value.get('source_artifact'), 'projection source artifact label', limit=200)
    if not re.fullmatch(r'[A-Za-z0-9_.-]+\.json', artifact):
        raise ValueError('Expected artifact basename, not a local path or URL')
    return {'kind': 'local_contract_projection', 'source_artifact': artifact,
            'source_file_sha256': digest, 'source_capture_schema': _text(value.get('source_schema'), 'projection source schema', limit=100),
            'projection_verified_by_parser': False, 'source_file_read_by_parser': False}


def parse_douyin_visible(value):
    _bounded(value, DOUYIN_SCHEMA)
    source = canonical_douyin_url(value.get('source_url'))
    post = _object(value.get('post'), 'visible Douyin post')
    if canonical_douyin_url(post.get('url')) != source:
        raise ValueError('Post URL differs from requested source')
    _optional_identity(post, 'video_id', source['id'])
    _optional_identity(post, 'observed_modal_video_id', source['id'])
    source_basis = value.get('source_url_basis', 'supplied_canonical_video_url')
    if source_basis not in ('supplied_canonical_video_url', 'canonical_identity_url_constructed_from_observed_modal_id'):
        raise ValueError('Unsupported canonical source URL basis')
    if value.get('projection') is not None and source_basis != 'canonical_identity_url_constructed_from_observed_modal_id':
        raise ValueError('This observation projection constructs its canonical identity URL from the observed modal ID')
    if source_basis == 'canonical_identity_url_constructed_from_observed_modal_id' and post.get('observed_modal_video_id') != source['id']:
        raise ValueError('Constructed canonical identity URL requires its matching observed modal ID')
    # This deliberately narrow AX contract never fabricates absent profile URLs.
    if post.get('author_profile_url') is not None or post.get('author_id') is not None:
        raise ValueError('This AX capture contract does not verify Douyin author profile identity')
    if post.get('body_kind') != 'visible_video_caption' or post.get('video_transcript_read') is not False or post.get('media_semantics_read') is not False:
        raise ValueError('Visible caption is not a video transcript or media-semantic read')
    body = _body(post.get('text'), 'visible video caption')
    rows = value.get('comments')
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError('Expected at most 100 supplied selected AX comment rows')
    comments = []; seen = set()
    for row in rows:
        row = _object(row, 'selected visible AX comment')
        locator = _text(row.get('source_locator'), 'selected AX locator', limit=100)
        if not re.fullmatch(r'selected_ax_text\[(?:0|[1-9][0-9]{0,5})\]', locator) or locator in seen:
            raise ValueError('Invalid or duplicate selected AX comment locator')
        seen.add(locator); _no_server_identity(row); _associated_post(row, source, canonical_douyin_url)
        if row.get('author_profile_url') is not None or row.get('author_id') is not None:
            raise ValueError('Selected AX text does not verify a Douyin author URL or ID')
        if row.get('body_kind') != 'selected_visible_comment_text' or row.get('source_kind') != 'normal_browser_accessibility_text':
            raise ValueError('Expected selected AX comment text, excluding controls and unexported DOM nodes')
        text = _body(row.get('text'), 'selected AX comment text')
        media = _observed_bool(row, 'has_media')
        if media is not None:
            raise ValueError('This selected AX text contract does not observe comment media presence')
        comments.append({'source_locator': locator, 'source_kind': 'normal_browser_accessibility_text',
                         'comment_id': None, 'server_parent_id': None, 'parent_relation_verified': False,
                         'server_depth': None, 'ui_nesting_level': None, 'author_id': None, 'author_profile_url': None,
                         'author_name': _text(row.get('author_name'), 'comment display name', nullable=True, limit=200),
                         'text': text, 'body_visible': _visible(text), 'substantive_text_body_visible': _substantive(text),
                         'body_kind': 'visible_text' if _visible(text) else 'empty_or_unavailable',
                         'has_media': None, 'media_only': False, 'media_read': False,
                         'author_liked_badge_visible': _observed_bool(row, 'author_liked_badge_visible'),
                         'published_display': _text(row.get('published_display'), 'comment displayed time', nullable=True, limit=200),
                         'absolute_published_at': None})
    coverage = _object(value.get('coverage', {}), 'visible coverage')
    _false_or_absent(coverage, 'full_body_export_verified', 'comments_complete', 'server_complete', 'server_parent_ids_verified')
    counts = {key: _count(coverage, key) for key in ('reported_comments', 'initial_visible_rows', 'observed_dom_rows_after_scroll', 'selected_ax_text_rows', 'other_initial_emoji_only_rows', 'other_initial_blank_or_unavailable_rows')}
    if counts['selected_ax_text_rows'] is not None and counts['selected_ax_text_rows'] != len(comments):
        raise ValueError('Selected AX row count differs from supplied rows')
    initial = counts['initial_visible_rows']; dom = counts['observed_dom_rows_after_scroll']
    if initial is not None and initial < len(comments):
        raise ValueError('Initial visible row count is smaller than selected initial AX rows')
    if dom is not None and dom < len(comments):
        raise ValueError('Observed DOM row count is smaller than supplied selected rows')
    emoji = counts['other_initial_emoji_only_rows']; blank = counts['other_initial_blank_or_unavailable_rows']
    if initial is not None and emoji is not None and blank is not None and initial != len(comments) + emoji + blank:
        raise ValueError('Initial row breakdown contradicts the selected AX subset')
    end_text = _text(coverage.get('ui_end_text'), 'observed UI end label', nullable=True, limit=200)
    if end_text is not None and not _visible(end_text):
        raise ValueError('Observed UI end label must contain visible text')
    capture_date = _text(value.get('capture_date'), 'capture date', nullable=True, limit=10)
    if capture_date is not None:
        try:
            if datetime.date.fromisoformat(capture_date).isoformat() != capture_date:
                raise ValueError
        except ValueError:
            raise ValueError('Expected an exact ISO capture date') from None
    tail = _text(value.get('unattributed_tail_text_observation'), 'unattributed tail text observation', nullable=True, limit=2000)
    result = _base('douyin', source, DOUYIN_SCHEMA, value['source_url'])
    if source_basis == 'canonical_identity_url_constructed_from_observed_modal_id':
        result['observed_source_url'] = None
    result.update(source_url_basis=source_basis, capture_date=capture_date, projection=_projection(value.get('projection')),
                  unattributed_visible_text_observations=([{'text': tail, 'author_id': None, 'author_profile_url': None,
                      'published_display': None, 'comment_id': None, 'parent_relation_verified': False,
                      'usable_as_attributed_comment': False, 'excluded_from_selected_comment_body_count': True}]
                      if tail is not None else []),
                  discovery=_douyin_discovery(value.get('discovery', {}), source),
                  post={'id': source['id'], 'url': source['url'], 'url_basis': source_basis, 'observed_modal_video_id': post.get('observed_modal_video_id'),
                        'author_name': _text(post.get('author_name'), 'post display name', nullable=True, limit=200),
                        'author_id': None, 'author_profile_url': None, 'author_identity_verified': False,
                        'text': body, 'body_visible': _visible(body), 'body_kind': 'visible_video_caption',
                        'published_display': _text(post.get('published_display'), 'post displayed time', nullable=True, limit=200),
                        'absolute_published_at': None, 'video_transcript_read': False, 'media_semantics_read': False},
                  comments=comments, visible_selected_comment_rows=len(comments),
                  visible_text_comment_bodies=sum(row['body_visible'] for row in comments),
                  visible_substantive_text_comment_bodies=sum(row['substantive_text_body_visible'] for row in comments),
                  empty_or_unavailable_body_blocks=sum(not row['body_visible'] for row in comments),
                  coverage={'scope': 'Only supplied selected initial AX text rows; DOM counts and end label do not export other bodies.',
                            **counts, 'ui_end_text': end_text, 'ui_end_label_observed': end_text is not None,
                            'comments_complete': False, 'full_body_export_verified': False,
                            'server_complete': False, 'server_parent_ids_verified': False,
                            'dom_rows_equal_reported_ui_total': dom == counts['reported_comments'] if dom is not None and counts['reported_comments'] is not None else None},
                  limitations=['The video caption is not an audio transcript; autoplay does not establish viewing or media comprehension.',
                               'Only selected AX text rows are returned; search cards and observed DOM row totals are separate metadata.',
                               'A UI end label or matching displayed totals does not prove full body export or server completeness.',
                               'Author display names are not verified profile identities; comment IDs, parent relationships and depth remain unknown.',
                               'Relative dates/regions remain display text. The parser performs no stance classification or allegation verification.'])
    return result


def parse_domestic_visible(value):
    _object(value, 'visible export')
    if value.get('schema') == WEIBO_SCHEMA:
        return parse_weibo_visible(value)
    if value.get('schema') == DOUYIN_SCHEMA:
        return parse_douyin_visible(value)
    raise ValueError('Unsupported visible domestic schema')


def parse_domestic_json(text):
    if not isinstance(text, str):
        raise ValueError('Expected UTF-8 JSON text')
    try:
        if len(text.encode('utf-8')) > MAX_BYTES:
            raise ValueError('Visible JSON text too large')
        def pairs(items):
            result = {}
            for key, value in items:
                if key in result:
                    raise ValueError('Duplicate JSON object key')
                result[key] = value
            return result
        value = json.loads(text, object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON number')))
    except (TypeError, UnicodeError, RecursionError, json.JSONDecodeError):
        raise ValueError('Invalid visible JSON text') from None
    return parse_domestic_visible(value)
