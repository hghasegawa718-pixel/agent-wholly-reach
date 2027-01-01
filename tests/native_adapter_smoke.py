"""Offline native smoke checks. No host override, discovery-only passes or downloads."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from agent_wholly_reach import portable_runtime as rt
finally:
    sys.path.pop(0)

TRANSCRIPT = 'scripts/adapters/youtube/research_youtube_transcript.py'
SALT = 'scripts/adapters/zhihu/research_zhihu_salt_market.py'
MEDIA = 'scripts/runtime/research_media_full_read.py'


class CheckFailed(Exception):
    pass


def require(condition, label):
    if not condition:
        raise CheckFailed(label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(argv, cwd):
    import subprocess  # Not available in every embedded iOS interpreter.

    proc = subprocess.run(argv, cwd=cwd, timeout=90, capture_output=True,
                          stdin=subprocess.DEVNULL, check=False)
    require(proc.returncode == 0, f'{Path(argv[0]).name} exit {proc.returncode}')
    return proc.stdout


def adapter(path, work, *args):
    return json.loads(execute([sys.executable, '-B', '-I', '-X', 'utf8', ROOT / path, *args], work))


def transcript(work):
    source = work / '字幕 fixture.txt'
    source.write_bytes(('YouTube transcript\nVideo ID: Fixture_001\nLanguage: zh\n'
                        'Captions: manual\n\n[0:00] start\n[0:03] 本地窗口\n[0:06] end\n').encode())
    data = adapter(TRANSCRIPT, work, '--input', source, '--allowed-root', work,
                   '--source-url', 'https://www.youtube.com/watch?v=Fixture_001',
                   '--from-seconds', '3', '--to-seconds', '6', '--expected-language', 'zh')
    require(data['schema'] == 'youtube-browser-transcript-excerpt-candidate/1'
            and data['status'] == 'excerpt_read' and data['is_error'] is False
            and data['source_file_sha256'] == digest(source)
            and data['network_calls'] == 0 and data['local_file_reads'] == 1
            and data['returned_segments'] == 1 and len(data['segments']) == 1
            and data['segments'][0]['text'] == '本地窗口'
            and data['segments'][0]['start_seconds'] == 3, 'wrong local transcript window')
    return {'start_seconds': 3, 'segments': 1, 'source_sha256': digest(source)}


def local_audio(work):
    # Exercise only this adapter's local function, not its HTTP CLI.
    import runpy
    previous = sys.path[:]
    try:
        salt = runpy.run_path(str(ROOT / SALT))
    finally:
        sys.path[:] = previous
    source = work / '音轨 fixture.wav'
    with wave.open(str(source), 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(bytes(32000))
    data = salt['read_media'](source)
    require(data.get('ffprobe'), 'ffprobe missing or produced no WAV metadata')
    probe = data['ffprobe']
    stream, = probe['streams']
    require(data['sha256'] == digest(source) and data['bytes'] == source.stat().st_size
            and probe['format']['format_name'] == 'wav' and stream['codec_name'] == 'pcm_s16le'
            and stream['codec_type'] == 'audio' and int(stream['sample_rate']) == 16000
            and stream['channels'] == 1, 'wrong local audio metadata')
    return {'requests': salt['requests'].__version__, 'ffprobe': stream['codec_name'],
            'sample_rate': int(stream['sample_rate']), 'source_sha256': data['sha256']}


def media(work):
    ffmpeg_source, ffmpeg = rt.resolve('ffmpeg', ROOT)
    probe_source, ffprobe = rt.resolve('ffprobe', ROOT)
    require(ffmpeg, 'missing ffmpeg')
    require(ffprobe, 'missing ffprobe')
    source = work / '视频 fixture.mp4'
    execute([*ffmpeg, '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=96x64:r=8',
             '-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-t', '1',
             '-c:v', 'mpeg4', '-c:a', 'aac', source], work)
    out = work / '本地 output'
    summary = adapter(MEDIA, work, '--url', source.as_uri(), '--local-file', source,
                      '--output-dir', out, '--frame-count', '2', '--asr-seconds', '0',
                      '--ocr-timeout', '0', '--timeout', '30')
    data = json.loads((out / 'media-full-read-result.json').read_bytes())
    require(summary['ok'] is True and data['schema'] == summary['schema'] == 'research-media-full-read-v1'
            and data['acquisition'] == 'retained_local_bytes' and data['complete'] is False
            and data['media_files'][0]['sha256'] == digest(source)
            and {s['codec_type'] for s in data['probe']['streams']} == {'video', 'audio'}
            and len(data['frames']) == summary['frames'] == 2 and summary['audio'] is True,
            'incomplete local media extraction')
    for item in [*data['frames'], data['contact_sheet'], data['audio']]:
        path = out / item['file']
        require(path.resolve().is_relative_to(out) and path.stat().st_size == item['bytes'] > 0
                and digest(path) == item['sha256'], 'bad media output hash or size')
    audio = json.loads(execute([*ffprobe, '-v', 'error', '-show_streams', '-of', 'json',
                                out / data['audio']['file']], work))
    stream, = audio['streams']
    require(stream['codec_name'] == 'aac' and stream['codec_type'] == 'audio'
            and float(stream['duration']) > 0, 'invalid extracted audio')
    return {'ffmpeg_source': ffmpeg_source, 'ffprobe_source': probe_source,
            'frames': len(data['frames']), 'audio': stream['codec_name'],
            'contact_sheet_sha256': data['contact_sheet']['sha256']}


ACTIONS = ((TRANSCRIPT, 'local_excerpt', transcript), (SALT, 'read_media', local_audio),
           (MEDIA, 'local_av_extraction', media))


def check_action(path, name, function, work):
    row = {'adapter': path, 'action': name, 'status': 'FAIL'}
    try:
        row['evidence'] = function(work)
        require(row['evidence'], 'missing evidence')
        row['status'] = 'PASS'
    except Exception as exc:
        # CI artifacts must not include absolute paths, raw child output or environment data.
        row['reason'] = str(exc) if isinstance(exc, CheckFailed) else type(exc).__name__
    return row


@contextmanager
def isolated_home(work):
    settings = {name: str(work) for name in (
        'HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'DRL_STATE_HOME', 'XDG_DATA_HOME',
        'DEEP_RESEARCH_AGENT_REACH_HOME')}
    settings.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
                    AWR_BYPASS='0', AWR_NO_SIGN_REPLAY='1', AWR_NO_ESCALATE='1',
                    DRL_NO_EGRESS_RETRY='1', DRL_DASHBOARD='off')
    previous = {key: os.environ.get(key) for key in settings}
    try:
        os.environ.update(settings)
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def run(expect_host=None, expect_arch=None):
    system, arch = rt.host()
    report = {'schema': 'native-adapter-smoke/1', 'utc': datetime.now(timezone.utc).isoformat(),
              'host': {'system': system, 'arch': arch, 'platform': sys.platform,
                       'machine': platform.machine(), 'python': platform.python_version()},
              'scope': 'local_fixtures_only', 'actions': [], 'status': 'UNVERIFIED'}
    if (expect_host and system != expect_host) or (expect_arch and arch != expect_arch):
        report['reason'] = 'unexpected_native_host'
        return report
    if system == 'ios':
        closed = rt.restricted() and all(not rt.resolve(name, ROOT)[1] for name in ('ffmpeg', 'ffprobe'))
        report.update(status='UNVERIFIED' if closed else 'FAIL',
                      local_policy='restricted' if closed else 'unexpected_runtime',
                      handoff='manual_trusted_host_required')
        return report
    if rt.restricted():
        report['reason'] = 'restricted_host'
        return report
    if system == 'termux' and 'com.termux/files/usr' not in os.path.realpath(sys.executable):
        report['reason'] = 'native_termux_interpreter_not_confirmed'
        return report
    with tempfile.TemporaryDirectory(prefix='native-smoke-') as tmp:
        work = Path(tmp).resolve()
        with isolated_home(work):
            report['actions'] = [check_action(*case, work) for case in ACTIONS]
    report['status'] = 'PASS' if report['actions'] and all(
        row['status'] == 'PASS' for row in report['actions']) else 'FAIL'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expect-host', help='Check, never override, the detected OS')
    parser.add_argument('--expect-arch', help='Check, never override, the detected CPU')
    parser.add_argument('--output', type=Path, help='New JSON file; refuses to overwrite existing evidence')
    args = parser.parse_args()
    report = run(args.expect_host, args.expect_arch)
    text = json.dumps(report, indent=2, allow_nan=False)
    print(text)
    if args.output:
        with args.output.open('x', encoding='utf-8') as handle:
            handle.write(text + '\n')
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
