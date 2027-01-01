"""Offline routing contracts, not evidence that a remote service is available."""
from contextlib import redirect_stdout
from io import StringIO
import json
import socket
import subprocess
import sys

import pytest

from agent_wholly_reach import adapter_status as st, cli, doctor
from capabilities import plan as planner

_REAL_PREFLIGHT = doctor.preflight


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    for name in ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'DRL_STATE_HOME'):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setenv('AWR_SKILL_DIR', str(planner.ROOT))
    monkeypatch.delenv('DEEP_RESEARCH_LOOP_SKILL_DIR', raising=False)

    def forbidden(*a, **kw):
        pytest.fail('routing must not start processes or use the network')

    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(socket.socket, 'connect', forbidden)
    # Routing/unit tests are not the workflow entrypoint; an explicit passing
    # preflight is injected here. Real gate coverage is in the tests below.
    monkeypatch.setattr(doctor, 'preflight', lambda: {'ok': True, 'failed': [], 'required_count': 11})


def invoke(*args):
    out = StringIO()
    with redirect_stdout(out):
        code = cli.main(list(args))
    return code, json.loads(out.getvalue())


def status(value):
    return {'status': value, 'reason': 'test contract', 'missing': [], 'evidence': []}


def test_existing_unregistered_script_never_ready(tmp_path):
    path = tmp_path / 'scripts' / 'adapters' / 'local' / 'fixture.py'
    path.parent.mkdir(parents=True)
    path.write_text('raise AssertionError("not executable")', encoding='utf-8')
    assert doctor.assess_script(path, 'read')['status'] != 'READY'
    result = cli._run_script(str(path), ['--action', 'read'])
    assert not result['ok'] and result['readiness']['status'] != 'READY'


@pytest.mark.parametrize('value', ['MISSING_DEPENDENCY', 'INSTALLABLE', 'UNVERIFIED', 'UNSUPPORTED_PLATFORM'])
def test_plan_and_text_do_not_promote_have(monkeypatch, value):
    calls = []

    def assess(root, relative_path, action=None, *, probe=False, literal=False):
        assert root == planner.ROOT and not probe
        calls.append((relative_path, action))
        return status(value)

    monkeypatch.setattr(st, 'assess', assess)
    monkeypatch.setattr(planner, 'runtime_facts', lambda: set())
    data = planner.load()
    have = ['query', 'yt_dlp', 'trusted-host', 'browser_ready', 'crawlee-ready', 'scrapy-ready']
    route = planner.route_text(data, '在 YouTube 搜索「例子」视频', have)
    assert route['routes'][0]['have'] == ['query']
    planned = planner.plan(data, 'youtube', ['search'], have, 'video')
    for result in (route['routes'][0], planned):
        assert result['next_steps'] == []
        lane, = result['requirements']
        assert lane['first'] is None and not lane['choices']
        assert lane['unavailable'][0]['status'] == value
        assert lane['unavailable'][0]['reason'] == 'test contract'
        assert not planner.check(result, [])['next_steps']
    assert ('scripts/adapters/youtube/research_youtube_video.py', 'search') in calls


def test_plan_falls_back_only_to_ready_and_honours_stop(monkeypatch):
    monkeypatch.setattr(planner, 'runtime_facts', lambda: set())
    data = planner.load()
    first = next(c for c in data['cards'] if c['path'].endswith('/research_bilibili_comments.py'))
    second = dict(first, path='scripts/adapters/local/second.py', priority=first['priority'] + 1)
    data = dict(data, cards=[first, second])

    def assess(root, relative_path, action=None, *, probe=False, literal=False):
        assert action == 'roots' and not probe
        return status('READY' if relative_path == second['path'] else 'UNVERIFIED')

    monkeypatch.setattr(st, 'assess', assess)
    result = planner.plan(data, 'bilibili', ['roots'], ['url'], 'video')
    lane, = result['requirements']
    assert lane['first'] == second['path'] == result['next_steps'][0]['script']
    assert [c['path'] for c in lane['choices']] == [second['path']]
    assert lane['unavailable'][0]['path'] == first['path']
    assert not planner.plan(data, 'bilibili', ['roots'], ['url', 'captcha'], 'video')['next_steps']
    assert not planner.plan(data, 'bilibili', ['roots'], ['url'], 'video',
                            failed=['roots=' + second['path']])['next_steps']


def test_actions_split_and_doctor_probe_is_explicit(monkeypatch):
    calls = []
    route = cli.registry.by_name('youtube_video')
    monkeypatch.setattr(cli.registry, 'ROUTES', [route])
    monkeypatch.setattr(cli, 'CHANNELS', [cli.by_name('youtube_video')])

    def assess(root, relative_path, action=None, *, probe=False, literal=False):
        assert root == planner.ROOT
        assert relative_path == 'scripts/adapters/youtube/research_youtube_video.py'
        calls.append((action, probe))
        return status('READY' if action == 'read' else 'INSTALLABLE')

    monkeypatch.setattr(st, 'assess', assess)
    _, data = invoke('route', '--platform', 'youtube', '--need', 'search')
    assert not data['routes'] and not any(data['ladder'].values())
    assert data['unavailable'][0]['action'] == 'search'
    _, data = invoke('route', '--platform', 'youtube', '--need', 'read')
    assert data['ladder']['anonymous'] == ['youtube_video']
    assert data['routes'][0]['actions'] == ['read']
    for flags in ([], ['--check']):
        _, data = invoke('channels', '--platform', 'youtube', *flags)
        assert data['channels'][0]['actions'] == ['read']
        assert {r['action'] for r in data['unavailable']} == {'subtitle', 'search'}
        if flags:
            assert not data['ok'] and data['check_scope'] == 'adapter_actions'
    monkeypatch.setattr(cli, 'checks', lambda: [])
    monkeypatch.setattr(cli.proxy, 'system_proxy', lambda: None)
    monkeypatch.setattr(cli.bypass_kernel, 'matrix_summary', lambda: {})
    _, data = invoke('doctor')
    assert data['adapters'][0]['actions'] == ['read']
    assert all(not probe for _, probe in calls)
    calls.clear()
    _, data = invoke('doctor', '--probe')
    assert calls and all(probe for _, probe in calls)
    assert data['unavailable'][0]['status'] == 'INSTALLABLE'


@pytest.mark.parametrize('argv', [['--action', 'search'], ['--mode=search'], ['--action=read', '--action=search']])
def test_execution_refuses_before_help_or_environment(monkeypatch, argv):
    def assess(root, relative_path, action=None, *, probe=False, literal=False):
        assert action == 'search' and not probe
        return status('MISSING_DEPENDENCY')

    monkeypatch.setattr(st, 'assess', assess)
    target = cli.find_script('research_youtube_video.py')
    assert target and target.is_file()
    for verb in ('run', 'check'):
        rc, result = invoke(verb, 'youtube_video', '--', *argv)
        assert rc == cli.EXIT_ERROR
        assert result['error']['code'] == 'MISSING_DEPENDENCY'
    cmd = [sys.executable, '-X', 'utf8', str(target), *argv]
    code, _, error, _ = cli._spawn(cmd, {}, 1)
    assert code == cli.EXIT_ERROR and 'MISSING_DEPENDENCY' in error


def test_route_prose_cannot_execute_a_script_and_a_real_subcommand_can(monkeypatch):
    # These are catalog/route keywords for "analytics", not argparse commands.
    for prose in ('ach', 'hypothesis'):
        rc, result = invoke('run', 'ach_matrix', '--', '--action', prose)
        assert rc != 0 and result['ok'] is False
        assert result['readiness']['reason'] == 'unknown_cli_action'
        assert 'returncode' not in result
    code, _, error, _ = cli._spawn([sys.executable, '-X', 'utf8',
                                    str(cli.find_script('research_ach.py')), '--action', 'ach'], {}, 1)
    assert code == cli.EXIT_ERROR and 'unknown_cli_action' in error
    # A real declared subcommand is admitted by the gate; stop at the spawn
    # boundary so this remains a routing test rather than running an adapter.
    def stop_spawn(*args, **kwargs):
        raise RuntimeError('test stopped after readiness gate')
    monkeypatch.setattr(cli, '_spawn', stop_spawn)
    with pytest.raises(RuntimeError, match='after readiness gate'):
        invoke('run', 'ach_matrix', '--', 'score')


def test_discovery_is_not_exposed_as_verified_runtime_have(monkeypatch):
    # No probe receipt exists in the isolated state directory.  Finding a local
    # BUNDLED/PATH/module yt-dlp must not place it in raw 'have' or runtime facts.
    assert planner.runtime_facts() == set()
    route = planner.route_text(planner.load(), '在 YouTube 搜索「NASA」视频')
    planned, = route['routes']
    assert 'yt-dlp' not in planned['have']
    assert route['next_steps'] == [] and planned['requirements'][0]['state'] == 'waiting_input'
    assert 'yt-dlp' not in planned['runtime_facts']


@pytest.mark.parametrize('status_value,evidence,expected', [
    ('READY', ['static_only:not_live_tested'], set()),
    ('UNVERIFIED', ['yt-dlp:cached_local_json:forged-looking'], set()),
    ('READY', ['yt-dlp:cached_local_json:binding'], {'yt-dlp'}),
])
def test_runtime_facts_require_both_ready_status_and_probe_evidence(monkeypatch, status_value, evidence, expected):
    monkeypatch.setattr(st, 'assess', lambda *a, **kw: {'status': status_value, 'evidence': evidence})
    assert planner.runtime_facts() == expected


def test_mandatory_preflight_blocks_business_but_not_diagnostics(monkeypatch):
    monkeypatch.delenv('AWR_PREFLIGHT_SELFTEST', raising=False)
    report = {'schema': 'awr-preflight-v1', 'ok': False, 'required_count': 11,
              'failed': [{'name': 'node', 'ok': False, 'fetch_latest': 'https://example.invalid/node'}],
              'hint': 'Run python -B awr.py doctor'}
    monkeypatch.setattr(doctor, 'preflight', lambda: report)
    for args in (('route', '--platform', 'youtube'), ('run', 'youtube_video', '--', '--action', 'read')):
        rc, data = invoke(*args)
        assert rc != 0 and data['error']['code'] == 'PREFLIGHT_REQUIRED'
        assert data['preflight']['failed'][0]['name'] == 'node'
        assert data['executed'] is False and data['network_called'] is False
    # Pure diagnostics must remain reachable even when dependencies are missing.
    assert invoke('version')[0] == 0


def test_preflight_fails_closed_and_keeps_fetch_hint(monkeypatch):
    monkeypatch.setattr(doctor, 'preflight', _REAL_PREFLIGHT)
    monkeypatch.setattr(doctor, 'checks', lambda: [
        {'name': 'node', 'required_for': 'adapters', 'ok': False, 'source': 'missing',
         'fetch_latest': 'https://nodejs.org/dist/index.json'},
        {'name': 'optional thing', 'ok': False, 'optional': True},
        {'name': 'whisper-cli', 'required_for': 'ASR', 'ok': True, 'source': 'bundled'},
    ])
    report = doctor.preflight()
    assert report['ok'] is False and report['required_count'] == 2
    assert [x['name'] for x in report['failed']] == ['node']
    assert report['failed'][0]['fetch_latest'] == 'https://nodejs.org/dist/index.json'
    assert 'doctor' in report['hint']
