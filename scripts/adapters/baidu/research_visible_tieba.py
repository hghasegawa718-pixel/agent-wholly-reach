"""Pure stdlib parser for explicitly supplied normal-browser Tieba exports.

No file, network, account or environment access. Supplied GUI grouping, visible
reply labels and integrity hashes never attest server-side ancestry or browser
authenticity. The parser does not classify stances or verify participant claims.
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
import hashlib
import json
import re
import unicodedata
from urllib.parse import unquote, urlsplit

MAX_BYTES = 2_000_000
TIEBA_SCHEMA = 'visible-tieba-thread-v1'
OBSERVATION_SCHEMA = 'normal-tieba-visible-observation-v1'
TIEBA_SCHEMAS = (TIEBA_SCHEMA, OBSERVATION_SCHEMA)
_LOCATOR = re.compile(r'comment_dom\[(?:0|[1-9][0-9]{0,5})\]')
_CONTROLS = re.compile(r'^(?:回复|点赞|分享|转发|展开|收起|查看更多|加载更多|暂时没有更多评论|暂无评论|全部回复|正序|倒序|展开\s*\d+\s*条回复|\d+\s*条回复)(?:\s*[（(]\d+[）)])?$')


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError('Expected ' + label + ' object')
    return value


def _secret_reference(text):
    decoded = text
    for _ in range(3):
        decoded = unquote(decoded)
    secret_key = re.compile(r'token|secret|session|cookie|pass(?:word|wd)|signature|(?:api|access).?key|auth|bearer|csrf|xsrf|jwt|(?:^|[_-])(?:sig|ticket|a[_-]?bogus|x[_-]?bogus|w[_-]?rid)(?:$|[_-])', re.I)
    if any(secret_key.search(key) for key in re.findall(r'[?&#]([^?&#=\s]+)=', decoded)):
        return True
    for candidate in re.findall(r'https?://[^\s<>"\']+', decoded, re.I):
        try:
            parsed = urlsplit(candidate)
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


def _rendering(text):
    return ''.join(char for char in text if unicodedata.category(char) not in {'Cc', 'Cf'}
                   and not 0xFE00 <= ord(char) <= 0xFE0F
                   and not 0xE0100 <= ord(char) <= 0xE01EF)


def _body(value, label):
    value = _text(value, label)
    if _CONTROLS.fullmatch(_rendering(value).strip()):
        raise ValueError('Standalone GUI control is not a comment body')
    return value


def _bounded(value):
    _object(value, 'visible export')
    if value.get('schema') not in TIEBA_SCHEMAS:
        raise ValueError('Unsupported Tieba visible schema')
    try:
        data = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, RecursionError, UnicodeError):
        raise ValueError('Expected finite, acyclic UTF-8 JSON') from None
    if len(data) > MAX_BYTES:
        raise ValueError('Visible export too large')


def canonical_tieba_url(value):
    raw = _text(value, 'source URL', limit=4096)
    if re.search(r'[\x00-\x20\x7f\\]', raw):
        raise ValueError('Ambiguous canonical source URL')
    try:
        parsed = urlsplit(raw)
        match = re.fullmatch(r'/p/([1-9][0-9]{0,24})/?', parsed.path)
        if (parsed.scheme != 'https' or parsed.hostname != 'tieba.baidu.com'
                or parsed.netloc != 'tieba.baidu.com' or parsed.query or parsed.fragment
                or raw != parsed.geturl() or not match):
            raise ValueError
    except ValueError:
        raise ValueError('Expected canonical HTTPS tieba.baidu.com/p/threadID without query or fragment') from None
    thread_id = match.group(1)
    return {'url': 'https://tieba.baidu.com/p/' + thread_id, 'id': thread_id}


def _identity(value, key, expected, *, required=False):
    given = value.get(key)
    if required or given is not None:
        if not isinstance(given, str) or given != expected:
            raise ValueError('Explicit ' + key + ' conflicts with canonical thread identity')


def _same_thread(value, source):
    for key in ('url', 'source_url', 'post_url', 'thread_url'):
        if value.get(key) is not None and canonical_tieba_url(value[key]) != source:
            raise ValueError('Supplied row URL conflicts with containing thread')
    for key in ('thread_id', 'source_thread_id'):
        _identity(value, key, source['id'])


def _no_invented_identity(value):
    for key in ('author_id', 'author_profile_url', 'server_comment_id', 'comment_id', 'server_parent_id',
                'parent_id', 'parent_url', 'server_depth', 'depth'):
        if value.get(key) is not None:
            raise ValueError('This visible schema does not verify profile, comment or parent identities')
    if value.get('parent_relation_verified') is not None and value['parent_relation_verified'] is not False:
        raise ValueError('Supplied GUI relationships are not verified server parents')


def _false_claims(value, *keys):
    for key in keys:
        if value.get(key) is not None and value[key] is not False:
            raise ValueError('Unsupported verification/completeness claim: ' + key)


def _boolean(value, key, *, required=False, default=None):
    result = value.get(key, default)
    if result is None and not required:
        return None
    if type(result) is not bool:
        raise ValueError('Expected observed boolean: ' + key)
    return result


def _count(value, key, *, maximum=1_000_000_000):
    result = value.get(key)
    if result is not None and (type(result) is not int or not 0 <= result <= maximum):
        raise ValueError('Invalid supplied count: ' + key)
    return result


def _capture_date(value):
    value = _text(value, 'observation date', nullable=True, limit=10)
    if value is not None:
        try:
            if datetime.date.fromisoformat(value).isoformat() != value:
                raise ValueError
        except ValueError:
            raise ValueError('Expected exact ISO observation date') from None
    return value


def _fnv1a64_utf8(text):
    result = 0xcbf29ce484222325
    for byte in text.encode('utf-8'):
        result = ((result ^ byte) * 0x100000001b3) & 0xffffffffffffffff
    return format(result, '016x')


def _check_fnv(value, field, text):
    supplied = value.get(field)
    if supplied is None:
        return None
    if not isinstance(supplied, str) or not re.fullmatch(r'[0-9a-f]{16}', supplied):
        raise ValueError('Invalid supplied FNV1a64 integrity value')
    if _fnv1a64_utf8(text) != supplied:
        raise ValueError('Supplied text differs from its supplied FNV1a64 value')
    return True


def _reply_prose(rendered, label):
    if label is None:
        return {'prose': rendered, 'removed_reply_prefix': None, 'reply_prefix_span': None,
                'reply_prefix_matched': False, 'prose_basis': 'rendered_body_retained_no_explicit_reply_label'}
    if not _visible(label) or re.search(r'[\r\n\x00]', label):
        raise ValueError('Visible reply label must contain one visible label')
    # Only this explicit, exact label at the start is removed. Never resolve its
    # display name to an author ID or remove later occurrences of the word 回复.
    match = re.match(r'^回复[^\S\r\n]+' + re.escape(label) + r'[^\S\r\n]*[:：][^\S\r\n]*', rendered)
    if not match:
        raise ValueError('Explicit reply label does not match the rendered leading reply prefix')
    return {'prose': rendered[match.end():], 'removed_reply_prefix': rendered[:match.end()],
            'reply_prefix_span': {'start': 0, 'end': match.end()}, 'reply_prefix_matched': True,
            'prose_basis': 'removed_only_exact_explicit_leading_reply_label'}


def parse_tieba_visible(value):
    _bounded(value)
    source = canonical_tieba_url(value.get('source_url'))
    _identity(value, 'thread_id', source['id'], required=True)
    post = _object(value.get('post'), 'visible original post')
    _same_thread(post, source); _no_invented_identity(post)
    if post.get('body_kind') not in (None, 'visible_post_text'):
        raise ValueError('Unsupported visible post body kind')
    _false_claims(post, 'media_read', 'video_transcript_read')
    if post.get('absolute_published_at') is not None:
        raise ValueError('This capture contract preserves display dates without an absolute publication time')
    author = _text(post.get('author_name'), 'post display author', nullable=True, limit=300)
    title = _text(post.get('title'), 'post title', nullable=True, limit=2000)
    body = _body(post.get('body'), 'post visible body')
    post_image = _boolean(post, 'unread_image_observed')
    rows = value.get('comments')
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError('Expected at most 100 supplied visible comment rows')
    comments = []; seen = set(); provided_fnv = 0
    for row in rows:
        row = _object(row, 'visible comment')
        _same_thread(row, source); _no_invented_identity(row)
        if row.get('body_kind') not in (None, 'visible_rendered_comment_body'):
            raise ValueError('Unsupported rendered comment body kind')
        _false_claims(row, 'media_read')
        if row.get('absolute_published_at') is not None:
            raise ValueError('Comment absolute publication time is not established by this visible contract')
        locator = _text(row.get('locator'), 'capture-local comment locator', limit=100)
        if not _LOCATOR.fullmatch(locator) or locator in seen:
            raise ValueError('Invalid or duplicate capture-local locator')
        seen.add(locator)
        nested = _boolean(row, 'is_nested_UI_item', required=True)
        group = _text(row.get('displayed_under_locator'), 'displayed GUI group locator', nullable=True, limit=100)
        if group is not None and (not _LOCATOR.fullmatch(group) or group == locator):
            raise ValueError('Invalid or self-referential displayed GUI group')
        if not nested and group is not None:
            raise ValueError('A GUI root row cannot be displayed under another root locator')
        floor = _text(row.get('observed_UI_floor_label'), 'observed GUI floor label', nullable=True, limit=100)
        if floor is not None and not re.fullmatch(r'第[1-9][0-9]{0,6}楼', floor):
            raise ValueError('Expected an observed GUI floor label, not a server identifier')
        name = _text(row.get('author_name'), 'comment display author', nullable=True, limit=300)
        rendered = _body(row.get('rendered_body'), 'rendered visible comment body')
        label = _text(row.get('visible_reply_to_label'), 'visible reply-to label', nullable=True, limit=300)
        if label is not None and not nested:
            raise ValueError('The supplied floor-root contract does not contain a nested reply label')
        prose_info = _reply_prose(rendered, label)
        if _CONTROLS.fullmatch(_rendering(prose_info['prose']).strip()):
            raise ValueError('GUI control text cannot become reply prose')
        images = _count(row, 'body_image_elements', maximum=100)
        if images is None:
            raise ValueError('Expected observed body image element count')
        alts = row.get('body_image_alts')
        if not isinstance(alts, list) or len(alts) != images:
            raise ValueError('Body image alt list must match observed image element count')
        alts = [_text(alt, 'observed body image alt', limit=2000) for alt in alts]
        literal_visible = _visible(rendered); prose_visible = _visible(prose_info['prose'])
        prefix_only = prose_info['reply_prefix_matched'] and literal_visible and not prose_visible
        image_only = images > 0 and not literal_visible
        body_fnv = _check_fnv(row, 'body_fnv1a64_from_CUA', rendered)
        author_fnv = _check_fnv(row, 'author_fnv1a64_from_CUA', name) if name is not None else None
        if name is None and row.get('author_fnv1a64_from_CUA') is not None:
            raise ValueError('Author FNV requires a supplied display author string')
        provided_fnv += (body_fnv is not None) + (author_fnv is not None)
        comments.append({'locator': locator, 'source_locator': locator, 'author_name': name,
            'author_id': None, 'author_profile_url': None, 'rendered_body': rendered, **prose_info,
            'text': prose_info['prose'], 'rendered_body_visible': literal_visible, 'body_visible': prose_visible,
            'substantive_text_body_visible': prose_visible, 'reply_target_only': prefix_only,
            'reply_target_only_with_unread_image': prefix_only and images > 0,
            'body_kind': ('visible_prose' if prose_visible else 'reply_target_only_with_unread_image' if prefix_only and images > 0
                          else 'reply_target_only' if prefix_only else 'image_only_unread' if image_only else 'empty_or_unavailable'),
            'visible_reply_to_label': label, 'reply_label_author_identity_resolved': False,
            'is_nested_UI_item': nested, 'displayed_under_locator': group, 'observed_UI_floor_label': floor,
            'ui_nesting_level': 2 if nested else 1, 'server_depth': None,
            'comment_id': None, 'server_parent_id': None, 'parent_relation_verified': False,
            'published_display': _text(row.get('published_display'), 'comment displayed date and region', nullable=True, limit=200),
            'absolute_published_at': None, 'body_image_elements': images, 'body_image_alts': alts,
            'unread_image_present': images > 0, 'media_read': False, 'image_only': image_only,
            'image_alt_used_as_prose': False, 'supplied_body_fnv1a64_matches_rendered_body': body_fnv,
            'supplied_author_fnv1a64_matches_author_name': author_fnv,
            'rendered_body_sha256': hashlib.sha256(rendered.encode('utf-8')).hexdigest()})
    by_locator = {row['locator']: row for row in comments}
    for row in comments:
        group = row['displayed_under_locator']; root = by_locator.get(group)
        row['ui_group_in_returned_subset'] = group in by_locator if group is not None else None
        if root is not None:
            if root['is_nested_UI_item']:
                raise ValueError('A displayed GUI group target must be a supplied GUI root row')
            if row['observed_UI_floor_label'] is not None and root['observed_UI_floor_label'] is not None and row['observed_UI_floor_label'] != root['observed_UI_floor_label']:
                raise ValueError('Nested GUI floor label conflicts with its displayed group root')
    roots = [row for row in comments if not row['is_nested_UI_item']]
    nested_rows = [row for row in comments if row['is_nested_UI_item']]
    floor_labels = [row['observed_UI_floor_label'] for row in roots if row['observed_UI_floor_label'] is not None]
    if len(floor_labels) != len(set(floor_labels)):
        raise ValueError('Duplicate observed GUI root floor label in this single capture')
    literal = sum(row['rendered_body_visible'] for row in comments)
    prose_count = sum(row['body_visible'] for row in comments)
    image_only_count = sum(row['image_only'] for row in comments)
    prefix_image_count = sum(row['reply_target_only_with_unread_image'] for row in comments)
    supplied = _object(value.get('coverage', {}), 'visible coverage')
    _false_claims(supplied, 'complete', 'comments_complete', 'server_tree_complete')
    counts = {key: _count(supplied, key) for key in ('search_snapshot_candidates', 'search_reported_replies',
        'thread_reported_replies', 'initial_comment_DOM_rows', 'after_expansion_DOM_rows', 'UI_root_rows', 'UI_nested_rows',
        'first_UI_root_nested_rows', 'second_UI_root_nested_rows', 'literal_text_rows', 'text_after_reply_prefix_rows',
        'image_only_rows', 'reply_target_only_with_image_rows')}
    actual_counts = {'after_expansion_DOM_rows': len(comments), 'UI_root_rows': len(roots), 'UI_nested_rows': len(nested_rows),
        'literal_text_rows': literal, 'text_after_reply_prefix_rows': prose_count, 'image_only_rows': image_only_count,
        'reply_target_only_with_image_rows': prefix_image_count}
    for key, actual in actual_counts.items():
        if counts[key] is not None and counts[key] != actual:
            raise ValueError('Declared returned capture count conflicts with supplied rows: ' + key)
    if counts['initial_comment_DOM_rows'] is not None and counts['initial_comment_DOM_rows'] > len(comments):
        raise ValueError('Initial DOM count is greater than this expanded capture subset')
    for index, key in [(0, 'first_UI_root_nested_rows'), (1, 'second_UI_root_nested_rows')]:
        if counts[key] is not None:
            if len(roots) <= index or counts[key] != sum(row['displayed_under_locator'] == roots[index]['locator'] for row in nested_rows):
                raise ValueError('Declared per-GUI-group nested count conflicts with supplied grouping')
    clicks = _count(supplied, 'expansion_clicks', maximum=100)
    nonproof = _boolean(supplied, 'button_label_does_not_certify_returned_total')
    if nonproof is False:
        raise ValueError('Expand control label cannot certify the returned total')
    expand_label = _text(supplied.get('expand_control_label'), 'observed expand control label', nullable=True, limit=200)
    if expand_label is not None and not _visible(expand_label):
        raise ValueError('An observed expand control label must contain visible text')
    return {'schema': 'visible-social-content-v1', 'platform': 'tieba',
        'source_kind': 'supplied_normal_browser_visible_export', 'source_url': source['url'],
        'observed_source_url': value['source_url'], 'requested_source_thread_id': source['id'],
        'source_capture_schema': value['schema'], 'observed_date': _capture_date(value.get('observed_date')),
        'forum_name': _text(value.get('forum_name'), 'displayed forum name', nullable=True, limit=300),
        'browser_observation_attested_by_parser': False, 'stance_analysis_performed': False,
        'post': {'id': source['id'], 'url': source['url'], 'author_name': author, 'author_id': None,
            'author_profile_url': None, 'title': title, 'title_visible': _visible(title) if title is not None else False,
            'text': body, 'rendered_body': body, 'body_visible': _visible(body), 'body_kind': 'visible_post_text',
            'published_display': _text(post.get('published_display'), 'post displayed date and region', nullable=True, limit=200),
            'search_published_display': _text(post.get('search_published_display'), 'search displayed date', nullable=True, limit=200),
            'absolute_published_at': None, 'date_reconciliation_performed': False, 'media_read': False,
            'unread_image_observed': post_image, 'claims_independently_verified': False},
        'comments': comments, 'visible_comment_DOM_rows': len(comments), 'visible_GUI_root_rows': len(roots),
        'visible_GUI_nested_rows': len(nested_rows), 'visible_literal_text_rows': literal,
        'visible_text_comment_bodies': prose_count, 'visible_substantive_text_comment_bodies': prose_count,
        'reply_target_only_with_unread_image_rows': prefix_image_count, 'visible_image_only_rows': image_only_count,
        'empty_or_unavailable_body_rows': sum(not row['rendered_body_visible'] and not row['unread_image_present'] for row in comments),
        'server_comment_ids_verified': False, 'hierarchy_complete': False, 'complete': False,
        'server_completeness': 'unknown',
        'integrity': {'algorithm': 'supplied_fnv1a64_over_utf8_bytes', 'provided_checks': provided_fnv,
            'matching_checks': provided_fnv, 'checks_authenticate_browser_or_author': False,
            'meaning': 'Only consistency of supplied hash and supplied text; FNV is not a cryptographic authenticity proof.'},
        'coverage': {**counts, 'selected_tab_display': _text(supplied.get('selected_tab'), 'selected tab displayed label', nullable=True, limit=200),
            'sort_display': _text(supplied.get('displayed_sort'), 'sort controls observation', nullable=True, limit=300),
            'selected_sort_verified': False, 'expand_control_label': expand_label, 'expansion_clicks': clicks,
            'button_label_does_not_certify_returned_total': True,
            'search_and_thread_reported_counts_agree': counts['search_reported_replies'] == counts['thread_reported_replies']
                if counts['search_reported_replies'] is not None and counts['thread_reported_replies'] is not None else None,
            'observed_DOM_row_count_difference': len(comments) - counts['initial_comment_DOM_rows']
                if counts['initial_comment_DOM_rows'] is not None else None,
            'count_difference_does_not_verify_new_or_complete_comments': True,
            'comments_complete': False, 'server_tree_complete': False},
        'limitations': ['The parser reads only supplied visible text and never accesses files, sessions, browser state or a network.',
            'Only an exact explicitly labelled leading reply prefix is removed. Original rendered_body and removed prefix are preserved.',
            'Displayed reply-to names and floor/group locators are GUI observations, not verified profile IDs or direct server parents.',
            'Image elements and even empty alt attributes are retained without reading images or counting alt text as comment prose.',
            'Search and thread counts, tab labels and expand controls do not certify exported bodies or server completeness.',
            'Display dates and regions are not converted into absolute publication times or identity claims.',
            'Petition counts, overseas-market explanations, preferences and other participant statements are not verified facts.']}


def parse_tieba_json(text):
    if not isinstance(text, str):
        raise ValueError('Expected UTF-8 JSON text')
    try:
        if len(text.encode('utf-8')) > MAX_BYTES:
            raise ValueError('Visible JSON text too large')
        def pairs(items):
            result = {}
            for key, value in items:
                if key in result:
                    raise ValueError('Duplicate JSON key')
                result[key] = value
            return result
        value = json.loads(text, object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON number')))
    except (TypeError, RecursionError, UnicodeError, json.JSONDecodeError):
        raise ValueError('Invalid visible JSON text') from None
    return parse_tieba_visible(value)
