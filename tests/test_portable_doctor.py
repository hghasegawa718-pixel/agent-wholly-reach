"""Offline diagnostics: no network, no real runtime tool or credential store."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent_wholly_reach import cli, doctor, portable_runtime as rt


@pytest.fixture(autouse=True)
def local_only(monkeypatch):
    monkeypatch.setattr(cli.auth, 'status', lambda: [])
    monkeypatch.setattr(cli.proxy, 'system_proxy', lambda: None)
    monkeypatch.setattr(cli.bypass_kernel, 'matrix_summary', lambda: {'measured': False})
    monkeypatch.setattr(doctor, 'preflight', lambda: {'ok': True, 'failed': [], 'required_count': 11})


def invoke(*args):
    out = io.StringIO()
    with redirect_stdout(out):
        rc = cli.main(list(args))
    return rc, json.loads(out.getvalue())


def test_check_without_scripts(monkeypatch):
    monkeypatch.setattr(cli.locate, 'scripts_root', lambda: None)
    rc, data = invoke('channels', '--check', '--platform', 'youtube')
    assert rc == cli.EXIT_ERROR and data['error']['code'] == 'ADAPTER_MISSING'
    assert data['skill_scripts'] is None and data['missing']
    assert all(not row['script_present'] for row in data['channels'])


@pytest.mark.parametrize('os_id', ['ios', 'android', 'unknown'])
def test_restricted_host_never_spawns(monkeypatch, os_id):
    monkeypatch.setattr(rt, 'host', lambda: (os_id, 'arm64'))
    monkeypatch.setattr(rt, 'resolve', lambda *a: pytest.fail('must not resolve tools'))
    monkeypatch.setattr(cli.subprocess, 'Popen', lambda *a, **kw: pytest.fail('must not spawn'))
    rc, data = invoke('doctor')
    assert rc == cli.EXIT_OK and data['host'] == {'os': os_id, 'arch': 'arm64', 'restricted': True}
    tools = [r for r in data['checks'] if r.get('required_for')]
    assert len(tools) == 11 and all(r['source'] == 'restricted' and not r['ok'] for r in tools)
    assert invoke('route', '--platform', 'youtube')[0] == cli.EXIT_OK
    assert invoke('channels', '--check', '--platform', 'youtube')[1]['restricted']
    for args in [('run', 'youtube'), ('platforms', '--probe'), ('check', 'youtube')]:
        rc, data = invoke(*args)
        assert rc == cli.EXIT_ERROR and data['error']['code'] == 'UNSUPPORTED_PLATFORM'
    assert cli._spawn(['example'], {}, 1)[0] == cli.EXIT_ERROR


def test_missing_process_support(monkeypatch):
    monkeypatch.setattr(doctor, 'subprocess', None)
    assert invoke('doctor')[1]['host']['restricted']
    assert invoke('run', 'youtube')[1]['error']['code'] == 'UNSUPPORTED_PLATFORM'


@pytest.mark.parametrize('os_id', ['linux', 'macos', 'termux', 'windows'])
def test_tool_prefix_and_local_root(monkeypatch, os_id):
    own = Path(doctor.__file__).resolve().parents[1]
    monkeypatch.setattr(rt, 'host', lambda: (os_id, 'arm64'))
    monkeypatch.setattr(doctor, 'script_roots', lambda: [own.parent, own / 'scripts'])
    seen = []

    def resolve(name, root):
        assert root == own
        seen.append(name)
        if name == 'yt-dlp':
            return 'python', ['a path/python', '-I', '-m', 'yt_dlp']
        if name == 'ffprobe':
            return 'PATH', ['a path/ffprobe']
        return 'missing', []

    def probe(argv, **kwargs):
        if argv == ['a path/ffprobe', '-version']:
            raise PermissionError
        assert argv == ['a path/python', '-I', '-m', 'yt_dlp', '--version']
        assert kwargs['timeout'] == 15
        return SimpleNamespace(returncode=0, stdout='2026.10.26\n', stderr='')

    monkeypatch.setattr(rt, 'resolve', resolve)
    monkeypatch.setattr(rt, 'whisper_model', lambda *a: None)
    monkeypatch.setattr(doctor, '_python_package', lambda *a: {'ok': True, 'detail': 'fixture', 'source': 'fixture'})
    monkeypatch.setattr(doctor, '_runtime_health', lambda *a: {'ok': True, 'detail': 'fixture', 'source': 'fixture'})
    monkeypatch.setattr(doctor.subprocess, 'run', probe)
    rc, data = invoke('doctor')
    assert rc == cli.EXIT_OK and not data['host']['restricted']
    assert sorted(seen) == ['ffmpeg', 'ffprobe', 'node', 'tesseract', 'whisper-cli', 'yt-dlp']
    rows = {r['name']: r for r in data['checks']}
    assert rows['yt-dlp']['source'] == 'python' and rows['yt-dlp']['detail'] == '2026.10.26'
    assert not rows['ffprobe']['ok'] and rows['ffprobe']['source'] == 'PATH'
    assert rows['node']['source'] == 'missing' and 'node' in data['summary']
    assert not rows['whisper model']['ok'] and rows['whisper-cli']['source'] == 'missing'
