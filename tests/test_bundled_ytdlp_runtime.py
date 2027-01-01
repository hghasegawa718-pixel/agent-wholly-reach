"""Each skill resolves and schedules its own tracked yt-dlp runtime, offline."""
import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest
import research_youtube_video as yt

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / 'assets/runtime-tools' / ('yt-dlp.exe' if os.name == 'nt' else 'yt-dlp')
PLAN = ROOT / 'capabilities/plan.py'
spec = importlib.util.spec_from_file_location('bundled_runtime_plan', PLAN)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)


def test_bundle_provenance_and_execution():
    assert EXE.is_file()
    payload = EXE.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    assert digest == 'f5389d3698ecde4ef06f4e6b1ce0294fe9ac1396228c8990b8d3416d6d177a7d'
    manifest = (EXE.parent / 'SHA2-256SUMS').read_text(encoding='utf-8')
    assert f'{digest}  yt-dlp.exe' in manifest.splitlines()
    license_text = (EXE.parent / 'yt-dlp-LICENSE.txt').read_text(encoding='utf-8')
    assert 'public domain' in license_text.lower()
    proc = subprocess.run([str(EXE), '--version'], capture_output=True, text=True,
                          timeout=20, env={**os.environ, 'PATH': str(Path(os.environ['SYSTEMROOT']) / 'System32') if os.name == 'nt' else ''})
    assert proc.returncode == 0 and proc.stdout.strip() == '2026.10.26'


def test_search_uses_own_binary_without_path(monkeypatch):
    info = dict(id='jNQXAC9IVRw', title='Me at the zoo', channel='jawed', description='')
    proc = Mock(return_value=subprocess.CompletedProcess([], 0, json.dumps(info), ''))
    monkeypatch.setattr(yt.shutil, 'which', lambda name: pytest.fail('search must not need PATH'))
    monkeypatch.setattr(yt.subprocess, 'run', proc)
    rows = yt.search('NASA', 1, 7)
    assert [row['id'] for row in rows] == ['jNQXAC9IVRw']
    args, = proc.call_args.args
    assert Path(args[0]).resolve() == EXE.resolve()
    assert args[-2:] == ['--', 'ytsearch1:NASA']


def test_registry_planner_schedules_bundled_search(monkeypatch, tmp_path):
    data = planner.load()
    assert 'yt-dlp' in planner.runtime_facts()
    route = planner.route_text(data, '在 YouTube 搜索 NASA 视频', ['query'])
    assert route['state'] == 'candidate'
    assert 'yt-dlp' in route['routes'][0]['have']
    step, = route['next_steps']
    assert Path(step['script']).name == 'research_youtube_video.py' and step['needs'] == ['search']
    planned = planner.plan(data, 'youtube', ['search'], ['query'], 'video')
    assert planned['runtime_facts'] == ['yt-dlp']
    assert planned['requirements'][0]['state'] == 'candidate'
    assert planner.runtime_facts(tmp_path) == set()
    monkeypatch.setattr(planner, 'ROOT', tmp_path)
    absent = planner.plan(data, 'youtube', ['search'], ['query'], 'video')
    assert absent['runtime_facts'] == [] and absent['requirements'][0]['state'] == 'waiting_input'


def test_doctor_reports_bundled_runtime(monkeypatch):
    from agent_wholly_reach import doctor
    monkeypatch.setattr(doctor, 'script_roots', lambda: [ROOT / 'scripts'])
    rows = doctor.checks()
    row = next(row for row in rows if row['name'] == 'yt-dlp')
    assert row['ok'] is True and row['source'] == 'bundled' and row['detail'] == '2026.10.26'
