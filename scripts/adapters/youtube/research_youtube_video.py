"""Public YouTube search, video descriptions and a single caption track.

Search, caption preferences and VTT parsing adapted from Agent Reach 1.6.3
channels/youtube.py (MIT). Read the public watch document directly: a general
media extractor may switch player clients even when its retry count is zero.
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil  # Retain the shared which() patch point for offline adapter tests.
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

_SKILL_ROOT = Path(__file__).resolve().parents[3]
if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))
from agent_wholly_reach import portable_runtime as rt
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'runtime'))
from research_public_json import NoRedirect

WATCH = 'https://www.youtube.com/watch?v='
VID = re.compile(r'[A-Za-z0-9_-]{11}')
PLAYER = re.compile(r'(?:\b(?:var\s+)?ytInitialPlayerResponse|window\[["\']ytInitialPlayerResponse["\']\])\s*=\s*(?=\{)')
INITIAL = re.compile(r'(?:\b(?:var\s+)?ytInitialData|window\[["\']ytInitialData["\']\])\s*=\s*(?=\{)')
STAMP = r'(?:[0-9]{2,6}:)?[0-5][0-9]:[0-5][0-9]\.[0-9]{3}'
TIMING = re.compile(rf'^({STAMP})\s+-->\s+({STAMP})(?:\s|$)')
DEFAULT_LANGS = ['zh-Hans', 'zh', 'en', 'en-orig']


class Stop(Exception):
    """A fixed diagnostic; do not persist remote URLs, headers or stderr."""


def video_id(value):
    value = value.strip()
    if VID.fullmatch(value):
        return value
    if re.search(r'[\x00-\x20\\]', value):
        return ''
    try:
        p = urlsplit(value if '://' in value else 'https://' + value)
        if p.scheme != 'https' or p.username is not None or p.port not in (443, None):
            return ''
    except ValueError:
        return ''
    if p.hostname == 'youtu.be':
        vid = p.path[1:].removesuffix('/')
    elif p.hostname in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'}:
        if p.path in ('/watch', '/watch/'):
            values = parse_qs(p.query, keep_blank_values=True).get('v', [])
            vid = values[0] if len(values) == 1 else ''
        else:
            m = re.fullmatch(r'/(?:shorts|live|embed)/([^/]+)/?', p.path)
            vid = m[1] if m else ''
    else:
        return ''
    return vid if VID.fullmatch(vid) else ''


def _seconds(stamp):
    clock, millis = stamp.split('.')
    total = 0
    for part in clock.split(':'):
        total = total * 60 + int(part)
    return (total * 1000 + int(millis)) / 1000


def vtt_segments(vtt, source_url=''):
    """Keep each timed cue, including repeated speech. Only the plain text is deduplicated."""
    segments = []
    vtt = vtt.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    for block in re.split(r'\n[ \t]*\n', vtt):
        cue = block.strip().splitlines()
        if not cue or re.match(r'^(?:WEBVTT|NOTE|STYLE|REGION)(?:\s|$)', cue[0]):
            continue
        if not TIMING.match(cue[0]):
            cue = cue[1:]  # optional cue identifier
        if not cue or not (match := TIMING.match(cue[0].strip())):
            continue
        start, end = map(_seconds, match.groups())
        lines = [html.unescape(re.sub('<[^>]+>', '', line)).strip() for line in cue[1:]]
        text = '\n'.join(filter(None, lines))
        if text and end > start:
            segment = dict(start_seconds=start, end_seconds=end, text=text)
            if source_url:
                segment['locator_url'] = f'{source_url}&t={int(start)}s'
            segments.append(segment)
    return segments


def _plain_text(segments, automatic):
    lines = []
    for segment in segments:
        for line in segment['text'].splitlines():
            if lines and (line == lines[-1] or (automatic and lines[-1].endswith(' ' + line))):
                continue
            lines.append(line)
    return '\n'.join(lines)


def vtt_to_text(vtt):
    return _plain_text(vtt_segments(vtt), automatic=True)


def boundary(message):
    message = message.lower()
    code = re.search(r'(?:^|http(?: error)?[ :]+)(401|403|404|410|429)\b', message)
    if code:
        return {'401': 'LOGIN_REQUIRED', '403': 'ACCESS_DENIED', '429': 'RATE_LIMITED'}.get(code[1], 'NOT_FOUND')
    for reason, hints in [
        ('RATE_LIMITED', ('too many requests', 'rate limit')),
        ('PLATFORM_BLOCKED', ('captcha', 'not a bot', 'unusual traffic', 'sign in to confirm', 'before you continue to youtube',
                              'verifying your browser', 'just a moment', '__cf_chl', 'cf-challenge')),
        ('LOGIN_REQUIRED', ('login_required', 'login required', 'sign in', 'age_check_required', 'age_verification_required')),
        ('ACCESS_DENIED', ('forbidden', 'members only', 'members-only', 'private video', 'paywall', 'payment required')),
        ('NOT_FOUND', ('video unavailable', 'has been removed')),
        ('TIMEOUT', ('timed out', 'timeout')),
    ]:
        if any(s in message for s in hints):
            return reason
    return None


def _iso_date(value):
    value = str(value or '')
    if re.fullmatch('[0-9]{8}', value):
        return f'{value[:4]}-{value[4:6]}-{value[6:]}'
    return None


def search(query, limit, timeout):
    if not query or len(query) > 500 or re.search(r'[\x00-\x1f]', query):
        raise Stop('BAD_INPUT')
    cmd_prefix = [] if rt.restricted() else rt.resolve('yt-dlp', _SKILL_ROOT)[1]
    if not cmd_prefix or Path(cmd_prefix[0]).suffix.lower() in ('.bat', '.cmd'):
        raise Stop('NEED_SETUP')
    cmd = [*cmd_prefix, '--ignore-config', '--no-plugin-dirs', '--no-playlist', '--flat-playlist',
           '--skip-download', '--dump-json', '--no-cache-dir', '--no-js-runtimes',
           '--no-remote-components', '--proxy', '', '--no-geo-bypass', '--retries', '0',
           '--extractor-retries', '0', '--extractor-args', 'youtubetab:skip=webpage',
           '--socket-timeout', str(timeout), '--', f'ytsearch{limit}:{query}']
    env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'LANG') if key in os.environ}
    env.update(YTDLP_NO_PLUGINS='1', PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    proc = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, encoding='utf-8', errors='replace')
    reason = boundary(proc.stderr)
    if reason or proc.returncode:
        raise Stop(reason or 'UPSTREAM_ERROR')
    items = {}
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        info = json.loads(line)
        vid = info.get('id') or ''
        if (not VID.fullmatch(vid) or vid in items or not info.get('title')
                or info.get('_type') in ('playlist', 'multi_video')
                or (info.get('ie_key') and info['ie_key'].lower() != 'youtube')):
            continue
        items[vid] = dict(id=vid, url=WATCH + vid, kind='video', title=info['title'],
                          text=info.get('description') or '', author=info.get('channel') or info.get('uploader'),
                          duration=info.get('duration'), view_count=info.get('view_count'),
                          channel_id=info.get('channel_id'), like_count=info.get('like_count'),
                          tags=info.get('tags'), categories=info.get('categories'),
                          published_at=_iso_date(info.get('upload_date')))
        if len(items) >= limit:
            break
    return list(items.values())


def get_text(url, deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise Stop('TIMEOUT')
    request = Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                      '(KHTML, like Gecko) Chrome/146.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9,zh;q=0.8'})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=seconds) as response:
            raw = response.read(6_000_001)
    except HTTPError as exc:
        with exc:
            if 300 <= exc.code < 400:
                raise Stop('PLATFORM_BLOCKED')
            raise Stop(boundary(str(exc.code)) or f'HTTP_{exc.code}')
    if len(raw) > 6_000_000:
        raise Stop('RESPONSE_TOO_LARGE')
    return raw.decode('utf-8-sig')


def player_response(page):
    match = PLAYER.search(page)
    if not match:
        wall = re.sub(r'<[^>]*>', '', page[:4000]).strip()
        raise Stop(boundary(wall) or 'INVALID_RESPONSE')
    data, _ = json.JSONDecoder().raw_decode(page, match.end())
    state = data.get('playabilityStatus') or {}
    if state.get('status') != 'OK':
        message = f"{state.get('status')} {state.get('reason')}"
        raise Stop(boundary(message) or ('ACCESS_DENIED' if state else 'INVALID_RESPONSE'))
    return data


def _caption_tracks(data):
    renderer = (data.get('captions') or {}).get('playerCaptionsTracklistRenderer') or {}
    return [t for t in renderer.get('captionTracks') or [] if isinstance(t, dict)
            and isinstance(t.get('languageCode'), str) and re.fullmatch(r'[A-Za-z0-9-]{1,32}', t['languageCode'])
            and isinstance(t.get('baseUrl'), str) and t['baseUrl'] and t.get('kind') != 'live_chat']


def _track_info(track):
    name = track.get('name')
    if isinstance(name, dict):
        name = name.get('simpleText') or ''.join(run['text'] for run in name.get('runs') or []
                                                if isinstance(run, dict) and isinstance(run.get('text'), str))
    label = name if isinstance(name, str) and name.strip() else track['languageCode']
    return dict(language_code=track['languageCode'], label=label,
                automatic=track.get('kind') == 'asr')


def _lang_patterns(lang):
    wanted = [x.strip() for x in lang.split(',') if x.strip()] or DEFAULT_LANGS
    if len(lang) > 500:
        raise Stop('BAD_INPUT')
    patterns = []
    for entry in wanted:
        pattern = entry.removeprefix('-')
        if not pattern:
            raise Stop('BAD_INPUT')
        try:
            regex = re.compile('.*' if pattern == 'all' else pattern, re.I)
        except (re.error, OverflowError, RecursionError):
            raise Stop('BAD_INPUT') from None
        patterns.append((entry.startswith('-'), regex))
    return patterns, wanted == DEFAULT_LANGS


def pick_track(data, lang):
    """Prefer authored captions, then original ASR; select locally before any track request."""
    patterns, defaults = _lang_patterns(lang)
    tracks = _caption_tracks(data)
    for auto in (False, True):
        pool = [t for t in tracks if (t.get('kind') == 'asr') == auto]
        picked = []
        for exclude, regex in patterns:
            matches = []
            for track in pool:
                code = track['languageCode'].lower()
                # Watch exposes 'en' where an extractor may call the same ASR track 'en-orig'.
                base = code.removesuffix('-orig')
                if regex.fullmatch(code) or (auto and (regex.fullmatch(base) or regex.fullmatch(base + '-orig'))):
                    matches.append(track)
            if not matches and re.fullmatch('[A-Za-z]{2,3}', regex.pattern):
                matches = [t for t in pool if t['languageCode'].lower().startswith(regex.pattern.lower() + '-')]
            if not matches and not defaults and (len(regex.pattern) >= 3 or not regex.pattern.isascii()):
                matches = [t for t in pool if regex.pattern.casefold() in _track_info(t)['label'].casefold()]
            if exclude:
                picked = [t for t in picked if t not in matches]
            else:
                picked.extend(t for t in matches if t not in picked)
        if picked:
            return picked[0]
    if defaults and tracks:
        spoken = next((t for t in tracks if t.get('kind') == 'asr'), None)
        if spoken:
            code = spoken['languageCode'].lower().removesuffix('-orig')
            return next((t for t in tracks if t.get('kind') != 'asr' and t['languageCode'].lower() == code), spoken)
        return tracks[0]
    raise Stop('SUBTITLE_UNAVAILABLE')


def subtitle(data, item, lang, deadline):
    track = pick_track(data, lang)
    url = track['baseUrl']
    p = urlsplit(url)
    params = parse_qs(p.query, keep_blank_values=True)
    if (p.scheme != 'https' or p.netloc not in ('www.youtube.com', 'youtube.com')
            or p.path != '/api/timedtext' or p.fragment or re.search(r'[\x00-\x20\\]', url)
            or params.get('v') != [item['id']] or 'tlang' in params
            or ('lang' in params and [s.lower() for s in params['lang']] not in
                ([track['languageCode'].lower()], [track['languageCode'].lower().removesuffix('-orig')]))
            or params.get('fmt', ['vtt']) != ['vtt']):
        raise Stop('INVALID_SUBTITLE_URL')
    body = get_text(url if 'fmt' in params else url + '&fmt=vtt', deadline)
    if not re.match(r'WEBVTT(?:\s|$)', body.lstrip()):
        raise Stop(boundary(body[:4000]) or 'SUBTITLE_UNAVAILABLE')
    segments = vtt_segments(body, item['url'])
    if not segments:
        raise Stop('SUBTITLE_UNAVAILABLE')
    details = _track_info(track)
    item.update(id='youtube-subtitle:' + item['id'], kind='document', segments=segments,
                text=_plain_text(segments, details['automatic']), **details)
    return item


def _watch_likes(page, vid):
    """Read only exact English counts on the primary video's like control, never comments."""
    match = INITIAL.search(page)
    if not match:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(page, match.end())
        current = data.get('currentVideoEndpoint', {}).get('watchEndpoint', {}).get('videoId')
        if current and current != vid:
            return None
        contents = data['contents']['twoColumnWatchNextResults']['results']['results']['contents']
        primary = next(row['videoPrimaryInfoRenderer'] for row in contents if 'videoPrimaryInfoRenderer' in row)
        buttons = primary['videoActions']['menuRenderer']['topLevelButtons']
        for button in buttons:
            old = button.get('segmentedLikeDislikeButtonRenderer', {}).get('likeButton', {})
            toggle = old.get('toggleButtonRenderer', {})
            model = button.get('segmentedLikeDislikeButtonViewModel', {})
            for key in ('likeButtonViewModel', 'toggleButtonViewModel', 'defaultButtonViewModel', 'buttonViewModel'):
                model = model.get(key, {})
                model = model.get(key, model)  # Some player versions double-wrap the view model.
            text = toggle.get('defaultText', {}).get('accessibility', {})
            accessibility = toggle.get('accessibilityData', {})
            for label in (model.get('accessibilityText'), text.get('accessibilityData', {}).get('label'),
                          accessibility.get('accessibilityData', {}).get('label')):
                count = re.search(r'(?<![\d.,])([0-9]+(?:,[0-9]{3})*) (?:likes?|people)\b', label or '', re.I)
                if count:
                    return int(count[1].replace(',', ''))
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration, RecursionError):
        pass  # Secondary UI metadata is optional.
    return None


def _ytdlp_video(vid, timeout):
    """Fall back to yt-dlp for logged-out watch metadata when the HTML page refuses."""
    cmd_prefix = [] if rt.restricted() else rt.resolve('yt-dlp', _SKILL_ROOT)[1]
    if not cmd_prefix or Path(cmd_prefix[0]).suffix.lower() in ('.bat', '.cmd'):
        raise Stop('NEED_SETUP')
    cmd = [*cmd_prefix, '--ignore-config', '--no-plugin-dirs', '--no-playlist',
           '--skip-download', '--dump-json', '--no-cache-dir', '--no-js-runtimes',
           '--no-remote-components', '--proxy', '',
           '--extractor-args', 'youtube:player_client=web_embedded,tv_embedded,android_vr',
           '--socket-timeout', str(timeout), '--', WATCH + vid]
    env = {key: os.environ[key] for key in ('PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'LANG') if key in os.environ}
    env.update(YTDLP_NO_PLUGINS='1', PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    proc = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, encoding='utf-8', errors='replace')
    if proc.returncode:
        raise Stop(boundary(proc.stderr) or 'UPSTREAM_ERROR')
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if not lines:
        raise Stop('INVALID_RESPONSE')
    info = json.loads(lines[-1])
    if info.get('id') != vid:
        raise Stop('IDENTITY_MISMATCH')
    if not info.get('title'):
        raise Stop('INVALID_RESPONSE')
    return dict(id=vid, kind='video', title=info['title'], url=WATCH + vid,
                author=info.get('channel') or info.get('uploader'),
                channel_id=info.get('channel_id'),
                text=info.get('description') or '',
                duration=info.get('duration'), view_count=info.get('view_count'),
                published_at=_iso_date(info.get('upload_date')), upload_date=_iso_date(info.get('upload_date')),
                tags=info.get('tags'), categories=info.get('categories'),
                like_count=info.get('like_count'),
                tracks_available=[])


def read_video(vid, action, lang, timeout):
    if action == 'subtitle':
        _lang_patterns(lang)  # Reject invalid selectors before contacting YouTube.
    deadline = time.monotonic() + timeout
    try:
        page = get_text(WATCH + vid, deadline)
        data = player_response(page)
    except Stop as exc:
        if action == 'read':
            return [_ytdlp_video(vid, timeout)]
        raise
    info = data.get('videoDetails') or {}
    if info.get('videoId') != vid:
        raise Stop('IDENTITY_MISMATCH')
    if not isinstance(info.get('title'), str) or not info['title'].strip():
        raise Stop('INVALID_RESPONSE')
    meta = (data.get('microformat') or {}).get('playerMicroformatRenderer') or {}
    item = dict(id=vid, kind='video', title=info['title'], url=WATCH + vid,
                author=info.get('author') or meta.get('ownerChannelName'),
                channel_id=info.get('channelId') or meta.get('externalChannelId'),
                text=info.get('shortDescription') or (meta.get('description') or {}).get('simpleText') or '',
                duration=info.get('lengthSeconds', meta.get('lengthSeconds')),
                view_count=info.get('viewCount', meta.get('viewCount')),
                published_at=meta.get('publishDate') or meta.get('uploadDate'), upload_date=meta.get('uploadDate'),
                tags=info.get('keywords'), categories=[meta['category']] if meta.get('category') else None,
                like_count=info.get('likeCount', meta.get('likeCount')),
                tracks_available=[_track_info(t) for t in _caption_tracks(data)])
    if item['like_count'] is None:
        item['like_count'] = _watch_likes(page, vid)
    if action == 'subtitle':
        item = subtitle(data, item, lang, deadline)
    return [item]


def build_parser(legacy=False):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    if legacy:
        parser.set_defaults(action='subtitle')
        for key in ('instance', 'proxy', 'cookies-from-browser', 'cookies-file'):
            parser.add_argument('--' + key, default='', help='unsupported: public access only')
    else:
        parser.add_argument('--action', choices=('read', 'search', 'subtitle'), default='read')
    parser.add_argument('--url', '--video-id', default='')
    parser.add_argument('--lang', default='', help='One track: comma-separated language patterns, e.g. zh.*,en or all,-fr; manual before ASR')
    parser.add_argument('--query', default='')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--timeout', type=float, default=25)
    parser.add_argument('--output-dir', type=Path, required=True)
    return parser


def run(args, legacy=False):
    items, error, vid = [], None, ''
    try:
        if legacy and any((args.instance, args.proxy, args.cookies_from_browser, args.cookies_file)):
            raise Stop('UNSUPPORTED_ACCESS_MODE')
        if not 0 < args.timeout <= 600 or not 1 <= args.limit <= 50:
            raise Stop('BAD_INPUT')
        if args.action == 'search' and not args.url:
            items = search(args.query.strip(), args.limit, args.timeout)
        elif args.action != 'search' and not args.query and (vid := video_id(args.url)):
            items = read_video(vid, args.action, args.lang, args.timeout)
        else:
            raise Stop('BAD_INPUT')
    except Stop as exc:
        error = str(exc)
    except (TimeoutError, subprocess.TimeoutExpired):
        error = 'TIMEOUT'
    except (OSError, EOFError):
        error = 'NETWORK_ERROR'
    except (ValueError, AttributeError, KeyError, TypeError, RecursionError):
        error = 'INVALID_RESPONSE'
    receipt = dict(schema='research-youtube-subtitle-v1' if legacy else 'research-youtube-video-v1',
                   platform='youtube', action=args.action, access_mode='anonymous', video_id=vid,
                   backend='yt-dlp' if args.action == 'search' else 'youtube-watch',
                   retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   ok=bool(items), status='ok' if items else ('failed' if error else 'empty'),
                   complete=False, rows_returned=len(items), items=items, stop_reason=error or (None if items else 'EMPTY'))
    if args.action == 'subtitle':
        if items:
            receipt['tracks_available'] = items[0]['tracks_available']
        receipt['limitations'] = ['One published caption track only; automatic captions can misrecognize speech.',
                                  'Locators seek to whole seconds; segment times retain milliseconds.']
    if legacy:
        receipt['attempts'] = ([] if error in {'BAD_INPUT', 'UNSUPPORTED_ACCESS_MODE'} else
                               [dict(backend=receipt['backend'], note=error or 'ok')])
        if error:
            receipt['error'] = dict(code=error)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name in ('result.json', 'run-summary.json'):
        (args.output_dir / name).write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'items'}))
    return 0 if items else 2


def main(argv=None):
    return run(build_parser().parse_args(argv))


if __name__ == '__main__':
    raise SystemExit(main())
