"""Deterministic, I/O-free observation of a single local AWR evidence package.

Input is UTF-8 JSON: {schema:'awr-evidence-v1', object_url, need, rows}.
Every row repeats the exact object_url. URL and media timestamps are supplied
labels. No signature, platform origin, completeness or semantic media claims.
"""
import base64
import hashlib
import ipaddress
import json
import re
import struct
from urllib.parse import urlsplit

SUPPORTED_NEEDS = ('comments', 'roots', 'replies', 'subtitles', 'frames', 'audio')
MAX_BYTES = 8 * 1024 * 1024
MAX_ROWS = 20000


def _check(condition, code):
    if not condition:
        raise ValueError(code)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _check(key not in result, 'DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError('INVALID_NUMBER')


def _json(raw):
    try:
        return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=_unique,
                          parse_constant=_invalid_number)
    except RecursionError as exc:
        raise ValueError('JSON_NESTING_LIMIT') from exc


def _url(url):
    _check(type(url) is str and 0 < len(url) <= 8192 and '\\' not in url and
           '#' not in url and not any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url), 'INVALID_URL')
    url.encode('utf-8')
    parts = urlsplit(url)
    host = parts.hostname or ''
    _check(parts.scheme == 'https' and parts.username is None and parts.port in (None, 443)
           and host and '%' not in host, 'INVALID_URL')
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        host = host.encode('idna').decode('ascii').lower().rstrip('.')
        _check('.' in host and not host.endswith(('.local', '.localhost', '.internal'))
               and re.fullmatch(r'[a-z][a-z0-9-]*', host.rsplit('.', 1)[1])
               and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part)
                       for part in host.split('.')), 'INVALID_HOST')
    else:
        _check(addr.is_global and not addr.is_multicast, 'INVALID_HOST')


def _string(value, limit):
    _check(type(value) is str and 0 < len(value) <= limit and value.strip() and
           not any(ord(c) < 32 and c not in '\t\n\r' for c in value), 'INVALID_TEXT')
    value.encode('utf-8')
    return value


def _ms(value):
    _check(type(value) is int and 0 <= value <= 2**53 - 1, 'INVALID_TIME')
    return value


def _bmp(raw):
    _check(len(raw) >= 54 and raw[:2] == b'BM', 'INVALID_BMP')
    size, reserved, offset, dib, width, height, planes, bits, compression, image_size = struct.unpack_from('<IIIIiiHHII', raw, 2)
    stride = (width * 3 + 3) & ~3
    n = stride * abs(height)
    _check(size == len(raw) == n + 54 and reserved == 0 and offset == 54 and
           dib == 40 and planes == 1 and bits == 24 and compression == 0 and
           image_size in (0, n) and 0 < width <= 8192 and 0 < abs(height) <= 8192
           and raw[46:54] == bytes(8), 'INVALID_BMP_LAYOUT')
    # Hash active BGR pixels in display order, omitting scanline padding.
    pixels = hashlib.sha256()
    view = memoryview(raw)
    for y in range(abs(height)):
        index = abs(height) - 1 - y if height > 0 else y
        start = 54 + index * stride
        pixels.update(view[start:start + width * 3])
    return {'format': 'bmp-bgr24', 'width': width, 'height': abs(height),
            'pixel_sha256': pixels.hexdigest()}


def _wav(raw):
    _check(len(raw) >= 44 and raw[:4] == b'RIFF' and raw[8:16] == b'WAVEfmt '
           and raw[36:40] == b'data', 'INVALID_WAV')
    fmt_size, fmt, channels, rate, bps, align, bits = struct.unpack_from('<IHHIIHH', raw, 16)
    n = len(raw) - 44
    _check(int.from_bytes(raw[4:8], 'little') == len(raw)-8 and fmt_size == 16 and fmt == 1
           and channels in (1, 2) and bits == 16 and align == 2 * channels and
           1 <= rate <= 384000 and bps == rate * align and n > 0 and n % align == 0 and
           int.from_bytes(raw[40:44], 'little') == n, 'INVALID_WAV_LAYOUT')
    pcm = memoryview(raw)[44:]
    peak = max(abs(x) for (x,) in struct.iter_unpack('<h', pcm))
    return {'format': 'wav-pcm16le', 'channels': channels, 'sample_rate_hz': rate,
            'sample_frames': n // align, 'peak_abs': peak, 'pcm_sha256': hashlib.sha256(pcm).hexdigest()}


def observe(raw: bytes, need: str, object_url: str) -> dict:
    """Return repeatable facts about bytes. Invalid input raises ValueError."""
    _check(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'INVALID_PACKAGE_SIZE')
    _check(need in SUPPORTED_NEEDS, 'UNSUPPORTED_NEED')
    _url(object_url)
    package = _json(raw)
    _check(isinstance(package, dict) and package.get('schema') == 'awr-evidence-v1'
           and set(package) in ({'schema', 'object_url', 'need', 'rows'},
                                {'schema', 'object_url', 'need', 'rows', 'archive_digests'}), 'INVALID_PACKAGE')
    _check(package['object_url'] == object_url and package['need'] == need, 'OBJECT_OR_NEED_MISMATCH')
    if 'archive_digests' in package:
        refs = package['archive_digests']
        _check(need == 'comments' and type(refs) is dict and set(refs) ==
               {'receipt.json', 'comments.jsonl', 'analytics.json', 'stratified-sample.jsonl'}
               and all(type(h) is str and re.fullmatch('[0-9a-f]{64}', h) for h in refs.values()), 'INVALID_ARCHIVE_DIGESTS')
    rows = package['rows']
    _check(type(rows) is list and 0 < len(rows) <= MAX_ROWS, 'INVALID_ROW_COUNT')
    samples, ids, last_time = [], set(), -1
    for row in rows:
        _check(type(row) is dict and row.get('object_url') == object_url, 'ROW_OBJECT_MISMATCH')
        if need in ('roots', 'replies', 'comments'):
            required = {'object_url', 'id', 'text'}
            optional = {'platform', 'kind', 'parent_id'}
            if need == 'comments':
                optional.add('likes')
            _check(required <= row.keys() <= required | optional, 'INVALID_COMMENT_FIELDS')
            if 'likes' in row:
                _check(type(row['likes']) is int and 0 <= row['likes'] <= 10**12, 'INVALID_COMMENT_LIKES')
            rid = _string(row['id'], 1024)
            platform = _string(row.get('platform', 'unknown'), 128)
            kind = row.get('kind', 'comment')
            _check(kind in ('comment', 'root_comment', 'reply') and
                   (need == 'comments' or kind == {'roots':'root_comment','replies':'reply'}[need]), 'INVALID_COMMENT_KIND')
            if 'parent_id' in row or need == 'replies':
                _check(kind == 'reply' and _string(row.get('parent_id'), 1024) != rid, 'INVALID_COMMENT_PARENT')
            _check((platform, rid) not in ids, 'DUPLICATE_COMMENT_ID')
            ids.add((platform, rid))
            _string(row['text'], MAX_BYTES)
            sample = {k: v for k, v in row.items() if k != 'object_url'}
        elif need == 'subtitles':
            _check(row.keys() == {'object_url', 'start_ms', 'end_ms', 'text'}, 'INVALID_CUE_FIELDS')
            start, end = _ms(row['start_ms']), _ms(row['end_ms'])
            _check(last_time <= start < end, 'INVALID_CUE_INTERVAL')
            last_time = start
            sample = {'start_ms':start, 'end_ms':end, 'text':_string(row['text'], MAX_BYTES)}
        else:
            _check(row.keys() == {'object_url', 'at_ms', 'data_b64'}, 'INVALID_MEDIA_FIELDS')
            at = _ms(row['at_ms'])
            _check(at > last_time and type(row['data_b64']) is str, 'INVALID_MEDIA_ROW')
            last_time = at
            media = base64.b64decode(row['data_b64'], validate=True)
            sample = (_bmp if need == 'frames' else _wav)(media)
            sample.update(at_ms=at, media_sha256=hashlib.sha256(media).hexdigest())
        samples.append(sample)
    return {'scope':'local-artifact-only', 'object_binding':'supplier-declared',
            'remote_origin_verified':False, 'complete':False, 'count':len(samples), 'samples':samples}
