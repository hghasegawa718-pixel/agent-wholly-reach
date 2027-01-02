"""Each skill resolves and schedules its own tracked yt-dlp runtime, offline."""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import research_youtube_video as yt
from agent_wholly_reach import portable_runtime as rt

ROOT = Path(__file__).resolve().parents[1]
IS_WINDOWS = rt.host()[0] == 'windows' and rt.host()[1] == 'x64'
EXE = ROOT / ('assets/runtime-tools/yt-dlp.exe' if IS_WINDOWS else 'assets/runtime-tools/yt-dlp')
PLAN = ROOT / 'capabilities/plan.py'
spec = importlib.util.spec_from_file_location('bundled_runtime_plan', PLAN)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)


@pytest.fixture
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(rt, 'runtime_home', lambda: tmp_path / 'managed')
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: None)
    monkeypatch.setattr(rt, 'module_available', lambda *a: False)
    monkeypatch.setenv('DRL_STATE_HOME', str(tmp_path / 'state'))
    monkeypatch.delenv('PREFIX', raising=False)


def test_bundle_provenance():
    assert EXE.is_file()
    payload = EXE.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    expected = ('f5389d3698ecde4ef06f4e6b1ce0294fe9ac1396228c8990b8d3416d6d177a7d'
                if EXE.name == 'yt-dlp.exe' else
                'e51e69e89489f199530f13d32a4342da3ddb2cf34842f364603a066db05afbf3')
    assert digest == expected
    manifest = (EXE.parent / 'SHA2-256SUMS').read_text(encoding='utf-8')
    assert f'{digest}  {EXE.name}' in manifest.splitlines()
    license_text = (EXE.parent / 'yt-dlp-LICENSE.txt').read_text(encoding='utf-8')
    assert 'public domain' in license_text.lower()


def test_native_bundle_execution():
    source, argv = rt.resolve('yt-dlp', ROOT)
    assert source in ('bundled', 'managed') and str(EXE) in argv
    env = dict(os.environ)
    if 'SYSTEMROOT' in env:
        env['PATH'] = str(Path(env['SYSTEMROOT']) / 'System32')
    proc = subprocess.run([*argv, '--version'], capture_output=True, text=True, timeout=30, env=env)
    assert proc.returncode == 0 and '2026.10.26' in proc.stdout


@pytest.mark.parametrize('system', [('windows', 'x64'), ('linux', 'arm64')])
def test_search_uses_resolved_command_without_path(offline, monkeypatch, system, tmp_path):
    monkeypatch.setattr(rt, 'host', lambda: system)
    expected = [str(ROOT / 'assets/runtime-tools/yt-dlp.exe')] if system[0] == 'windows' else [str(EXE)]
    if system[0] == 'linux':
        # Ignore any optional POSIX asset or .venv installed in this checkout.
        resolve = rt.resolve
        monkeypatch.setattr(rt, 'resolve', lambda name, root, system=None: resolve(name, tmp_path, system))
        monkeypatch.setattr(rt, 'module_available', lambda: True)
        expected = [sys.executable, '-I', '-m', 'yt_dlp']
    info = dict(id='jNQXAC9IVRw', title='Me at the zoo', channel='jawed', description='')
    proc = Mock(return_value=subprocess.CompletedProcess([], 0, json.dumps(info), ''))
    monkeypatch.setattr(yt.subprocess, 'run', proc)
    rows = yt.search('NASA', 1, 7)
    assert [row['id'] for row in rows] == ['jNQXAC9IVRw']
    args, = proc.call_args.args
    assert args[:len(expected)] == expected
    assert args[-2:] == ['--', 'ytsearch1:NASA']


def test_registry_planner_schedules_bundled_search(offline):
    from agent_wholly_reach import adapter_status as status
    data = planner.load()
    assert planner.runtime_facts() == set()  # discovery alone is not verified execution
    absent = planner.plan(data, 'youtube', ['search'], ['query'], 'video')
    assert absent['runtime_facts'] == [] and absent['next_steps'] == []
    probed = status.assess(ROOT, 'scripts/adapters/youtube/research_youtube_video.py', 'search', probe=True)
    assert probed['status'] == 'READY' and probed['remote_tested'] is False, probed
    assert planner.runtime_facts() == {'yt-dlp'}
    route = planner.route_text(data, '在 YouTube 搜索 NASA 视频', ['query'])
    assert route['state'] == 'candidate'
    assert 'yt-dlp' in route['routes'][0]['have']
    step, = route['next_steps']
    assert Path(step['script']).name == 'research_youtube_video.py' and step['needs'] == ['search']
    planned = planner.plan(data, 'youtube', ['search'], ['query'], 'video')
    assert planned['runtime_facts'] == ['yt-dlp']
    assert planned['requirements'][0]['state'] == 'candidate'


@pytest.mark.parametrize('have', [['query'], ['query', 'yt-dlp']])
def test_missing_runtime_cannot_be_supplied_by_have(offline, tmp_path, monkeypatch, have):
    data = planner.load()
    assert planner.runtime_facts(tmp_path) == set()
    monkeypatch.setattr(planner, 'ROOT', tmp_path)
    absent = planner.plan(data, 'youtube', ['search'], have, 'video')
    assert absent['runtime_facts'] == [] and absent['requirements'][0]['state'] == 'waiting_input'
    assert not absent['next_steps']
    route = planner.route_text(data, '在 YouTube 搜索 NASA 视频', have)
    assert 'yt-dlp' not in route['routes'][0]['have']
    assert not route['next_steps']


def test_doctor_reports_bundled_runtime(offline, monkeypatch):
    from agent_wholly_reach import doctor
    monkeypatch.setattr(doctor, 'script_roots', lambda: [ROOT / 'scripts'])
    probe = Mock(return_value=subprocess.CompletedProcess([], 0, '2026.10.26\n', ''))
    monkeypatch.setattr(doctor.subprocess, 'run', probe)
    rows = doctor.checks()
    row = next(row for row in rows if row['name'] == 'yt-dlp')
    expected_source = 'bundled' if IS_WINDOWS else 'managed'
    assert row['ok'] is True and row['source'] == expected_source and row['detail'] == '2026.10.26'
    assert any(str(EXE) in c.args[0] and c.args[0][-1] == '--version' for c in probe.call_args_list)
