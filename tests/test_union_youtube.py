"""Public YouTube business fixtures: watch, caption and flat search; no live requests."""
import io
import json
import subprocess
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

import research_youtube_subtitle as legacy
import research_youtube_video as yt

VID = 'abc123_D-45'
WATCH = yt.WATCH + VID
CAPTION = 'https://www.youtube.com/api/timedtext?v=' + VID + '&sig=never-archive'
VTT = ('WEBVTT\r\nKind: captions\r\n\r\nNOTE header\n00:00.000 --> 00:02.000\nignore me\n\n'
       'c001\n00:01.025 --> 00:03.500 align:start\n<c>Research &amp; data</c>\n\n'
       '00:02.125 --> 00:04.050\nResearch &amp; data\n2026\n\n'
       '00:05.000 --> 00:03.000\ninvalid\n\n01:01:01.999 --> 01:01:02.000\n结束')


def track(code, label, auto=False):
    return dict(languageCode=code, name={'runs': [{'text': label}]}, kind='asr' if auto else '',
                baseUrl=CAPTION + '&lang=' + code)


def watch(*tracks, initial=None, **details):
    player = dict(playabilityStatus={'status': 'OK'},
                  videoDetails=dict(videoId=VID, title='课程', shortDescription='公开简介', author='研究组',
                                    keywords=['data', 'science'], channelId='UC1', lengthSeconds='4000',
                                    viewCount='123', **details),
                  microformat={'playerMicroformatRenderer': {'category': 'Education', 'publishDate': '2026-09-05',
                                                             'uploadDate': '2026-09-01'}},
                  captions={'playerCaptionsTracklistRenderer': {'captionTracks': tracks}})
    return ('<script>var ytInitialPlayerResponse = ' + json.dumps(player) + ';</script>'
            '<script>var ytInitialData = ' + json.dumps(initial) + ';</script>')


@pytest.fixture
def wire(monkeypatch):
    opener = Mock()
    monkeypatch.setattr(yt, 'build_opener', lambda *handlers: opener)
    monkeypatch.setattr(yt.shutil, 'which', lambda name: pytest.fail('unexpected extractor'))

    def load(*responses):
        opener.open.side_effect = [io.BytesIO(x.encode()) if isinstance(x, str) else x for x in responses]
        return opener.open

    return load


def run(tmp_path, *args, module=yt):
    code = module.main(['--output-dir', str(tmp_path), *args])
    raw = (tmp_path / 'result.json').read_text(encoding='utf-8')
    assert 'never-archive' not in raw and 'timedtext' not in raw
    assert (tmp_path / 'run-summary.json').read_text(encoding='utf-8') == raw
    receipt = json.loads(raw)
    assert receipt['ok'] == bool(receipt['items']) == (code == 0)
    assert not receipt['complete'] and receipt['access_mode'] == 'anonymous'
    return receipt


@pytest.mark.parametrize('module', [legacy, yt])
def test_timed_captions_preserve_rolling_cues_and_labels(module, tmp_path, wire):
    tracks = [track('en', 'English', True), track('zh-Hant', '繁體中文')]
    http = wire(watch(*tracks), VTT)
    flags = [] if module is legacy else ['--action', 'subtitle']
    result = run(tmp_path, '--video-id', VID, '--lang', 'en,zh.*', *flags, module=module)
    assert result['schema'] == (legacy.SCHEMA if module is legacy else 'research-youtube-video-v1')
    item, = result['items']
    assert result['tracks_available'] == item['tracks_available'] == [
        dict(language_code='en', label='English', automatic=True),
        dict(language_code='zh-Hant', label='繁體中文', automatic=False)]
    assert item['label'] == '繁體中文' and item['text'] == 'Research & data\n2026\n结束'
    assert item['segments'] == [
        dict(start_seconds=1.025, end_seconds=3.5, text='Research & data', locator_url=WATCH + '&t=1s'),
        dict(start_seconds=2.125, end_seconds=4.05, text='Research & data\n2026', locator_url=WATCH + '&t=2s'),
        dict(start_seconds=3661.999, end_seconds=3662.0, text='结束', locator_url=WATCH + '&t=3661s')]
    assert [c.args[0].full_url for c in http.call_args_list] == [WATCH, CAPTION + '&lang=zh-Hant&fmt=vtt']
    assert legacy.vtt_segments(VTT, WATCH) == item['segments']
    assert legacy.vtt_to_text(VTT) == item['text']


@pytest.mark.parametrize('lang,expected', [('all,-de', 'fr'), ('fr,de', 'fr'), ('DE', 'de'),
                                           ('French', 'fr'), ('ja-orig', 'ja'), ('', 'ja')])
def test_one_language_only(tmp_path, wire, lang, expected):
    http = wire(watch(track('de', 'German'), track('fr', 'French'), track('ja', '日本語', True)), VTT)
    receipt = run(tmp_path, '--action', 'subtitle', '--url', VID, '--lang', lang)
    assert receipt['items'][0]['language_code'] == expected
    assert http.call_count == 2


@pytest.mark.parametrize('lang', ['中文', 'zh'])
def test_legacy_label_or_language_family(tmp_path, wire, lang):
    http = wire(watch(track('de', 'German'), track('zh-Hant', '繁體中文')), VTT)
    result = run(tmp_path, '--url', VID, '--lang', lang, module=legacy)
    assert result['items'][0]['language_code'] == 'zh-Hant'
    assert http.call_count == 2


@pytest.mark.parametrize('query', ['&lang=fr', '&lang=en&tlang=de', '&lang=en&lang=fr'])
def test_language_mismatch_or_machine_translation_is_not_requested(tmp_path, wire, query):
    http = wire(watch(dict(languageCode='en', baseUrl=CAPTION + query)))
    result = run(tmp_path, '--url', VID, module=legacy)
    assert result['stop_reason'] == 'INVALID_SUBTITLE_URL'
    http.assert_called_once()


def test_invalid_pattern_is_local_and_missing_language_does_not_fetch(tmp_path, wire):
    http = wire(watch(track('en', 'English')))
    for lang, reason in [('[', 'BAD_INPUT'), ('es', 'SUBTITLE_UNAVAILABLE')]:
        result = run(tmp_path / reason, '--url', VID, '--lang', lang, module=legacy)
        assert result['error']['code'] == result['stop_reason'] == reason
        assert len(result['attempts']) == (0 if lang == '[' else 1)
    http.assert_called_once()


@pytest.mark.parametrize('failure,reason', [(HTTPError(CAPTION, 403, '', {}, None), 'ACCESS_DENIED'),
                                           ('<html>Verifying your browser...</html>', 'PLATFORM_BLOCKED'),
                                           ('<html>members-only</html>', 'ACCESS_DENIED'),
                                           ('<html>Too many requests</html>', 'RATE_LIMITED')])
def test_caption_denial_never_tries_the_other_track(tmp_path, wire, failure, reason):
    http = wire(watch(track('en', 'English'), track('fr', 'French')), failure)
    result = run(tmp_path, '--url', VID, module=legacy)
    assert result['stop_reason'] == reason and not result['items']
    assert http.call_count == 2


def test_watch_projects_only_video_metadata_and_primary_likes(tmp_path, wire):
    toggle = {'defaultText': {'accessibility': {'accessibilityData': {'label': '1,204 likes'}}}}
    button = {'segmentedLikeDislikeButtonRenderer': {'likeButton': {'toggleButtonRenderer': toggle}}}
    primary = {'videoPrimaryInfoRenderer': {'videoActions': {'menuRenderer': {'topLevelButtons': [button]}}}}
    initial = dict(contents={'twoColumnWatchNextResults': {'results': {'results': {'contents': [primary]}}}},
                   other={'likeCount': 444, 'url': 'never-archive'})
    http = wire(watch(track('ja', 'Japanese'), initial=initial))
    receipt = run(tmp_path, '--url', 'youtu.be/' + VID + '?si=never-archive')
    item, = receipt['items']
    assert item['url'] == WATCH and item['text'] == '公开简介' and 'segments' not in item
    assert item['tags'] == ['data', 'science'] and item['categories'] == ['Education']
    assert (item['view_count'], item['like_count'], item['channel_id']) == ('123', 1204, 'UC1')
    assert (item['published_at'], item['upload_date']) == ('2026-09-05', '2026-09-01')
    assert item['tracks_available'] == [dict(language_code='ja', label='Japanese', automatic=False)]
    http.assert_called_once()


def test_flat_search_preserves_public_metadata_without_unfiltered_dump(tmp_path, wire, monkeypatch):
    http = wire()
    info = dict(id=VID, title='课程', channel='研究组', channel_id='UC1', upload_date='20260901',
                like_count=0, view_count=1, tags=['science'], categories=['Education'], duration=300,
                formats=[{'url': 'never-archive'}])
    proc = Mock(return_value=subprocess.CompletedProcess([], 0, json.dumps(info), ''))
    monkeypatch.setattr(yt.shutil, 'which', lambda name: 'yt-dlp.exe')
    monkeypatch.setattr(yt.subprocess, 'run', proc)
    receipt = run(tmp_path, '--action', 'search', '--query', 'Science')
    row, = receipt['items']
    assert row['published_at'] == '2026-09-01'
    for field in ('channel_id', 'duration', 'like_count', 'view_count', 'tags', 'categories'):
        assert row[field] == info[field]
    proc.assert_called_once()
    http.assert_not_called()
