"""Offline adapter tests. A local DOM check is not evidence of access to a platform."""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import venv

import pytest

import _browser_runtime as br
import _safe_extract


def _local_browser_path():
    if os.environ.get('AWR_CHROME') or os.environ.get('AWR_EDGE'):
        return os.environ.get('AWR_CHROME') or os.environ.get('AWR_EDGE')
    for path in br.rt._playwright_cached_browsers():
        if br.rt.usable_executable(path):
            return str(path)
    return ''


_LOCAL_BROWSER = _local_browser_path()


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    for key in ('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'DRL_STATE_HOME',
                'XDG_CACHE_HOME', 'XDG_DATA_HOME'):
        monkeypatch.setenv(key, str(tmp_path))
    for key in ('NODE_PATH', 'PLAYWRIGHT_NODE_MODULES', 'CLOAKBROWSER_PYTHON',
                'XHS_PUBLIC_PYTHON', 'XIANYU_BROWSER_PATH', 'RESEARCH_PUBLIC_BROWSER_PROFILE',
                'DEEP_RESEARCH_AGENT_REACH_HOME', 'NODE_OPTIONS'):
        monkeypatch.delenv(key, raising=False)


def forbid(*args, **kwargs):
    pytest.fail('Unexpected child process or extraction')


@pytest.mark.parametrize('name, argv', [
    ('weibo_search', ['--query', 'fixture']),
    ('douyin_video', ['--url', 'about:blank']),
    ('douyin_comments', ['--url', '1234']),
    ('xianyu_recommend', ['--item-id', '1234']),
    ('zhihu_question_hot_comments', ['--url', 'about:blank']),
    ('xhs_notes', []),
])
def test_missing_node_is_explicit_and_stops_before_launch(name, argv, tmp_path, monkeypatch, capsys):
    adapter = importlib.import_module('research_' + name)
    monkeypatch.setenv('AWR_NODE', str(tmp_path / 'absent'))
    monkeypatch.setattr(subprocess, 'Popen', forbid)
    monkeypatch.setattr(_safe_extract, 'safe_extract_zip', forbid)
    assert adapter.main([*argv, '--output-dir', str(tmp_path / 'out')]) == 2
    assert json.loads(capsys.readouterr().out)['error'] in ('node_not_found', 'node_unsupported_platform')


@pytest.mark.parametrize('name, getter', [
    ('weibo_search', 'cloak_exe'), ('douyin_video', 'cloak_exe'),
    ('xhs_browser', '_cloak_exe'), ('xhs_dom_full', '_cloak_exe'),
])
def test_no_windows_browser_archive_fallback(name, getter, tmp_path, monkeypatch):
    adapter = importlib.import_module('research_' + name)
    for key in ('AWR_CHROME', 'AWR_EDGE'):
        monkeypatch.setenv(key, str(tmp_path / 'not-installed'))
    monkeypatch.setattr(_safe_extract, 'safe_extract_zip', forbid)
    monkeypatch.setattr(subprocess, 'Popen', forbid)
    with pytest.raises(br.MissingRuntime, match='browser_(not_found|unsupported_platform)'):
        getattr(adapter, getter)()


def test_module_search_uses_native_path_separator(tmp_path, monkeypatch):
    directory = tmp_path / 'module path'
    (directory / 'playwright').mkdir(parents=True)
    for filename in ('package.json', 'index.js'):
        (directory / 'playwright' / filename).touch()
    monkeypatch.setenv('NODE_PATH', os.pathsep.join([str(tmp_path / 'missing'), str(directory)]))
    monkeypatch.setattr(_safe_extract, 'safe_extract_zip', forbid)
    assert br.node_modules() == directory


def test_invalid_archive_never_extracted(tmp_path, monkeypatch):
    monkeypatch.setattr(br, 'ROOT', tmp_path)
    archive = tmp_path / 'assets/agent-reach/runtime-tools/playwright-node-modules.zip'
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b'not the pinned javascript bundle')
    monkeypatch.setattr(_safe_extract, 'safe_extract_zip', forbid)
    with pytest.raises(br.MissingRuntime, match='playwright_archive_invalid'):
        br.node_modules()


def test_real_local_venv_preserves_interpreter_path(tmp_path, monkeypatch):
    import research_sohu_author_feed as sohu
    import research_smzdm_search as smzdm
    import research_xhs_public as xhs
    import research_zhihu_question as zhihu
    monkeypatch.setattr(zhihu, 'VENDOR', tmp_path / 'empty')
    directory = tmp_path / '.agent-reach/tools/cloakbrowser/venv'
    venv.EnvBuilder(with_pip=False, symlinks=os.name != 'nt').create(directory)
    py = Path(sohu.find_python())
    assert py == directory / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    for getter in (smzdm.find_python, xhs.find_python, zhihu.find_cloak_python):
        assert getter() == str(py)
    run = subprocess.run([str(py), '-B', '-I', '-c', 'import sys; print(sys.prefix)'],
                         text=True, capture_output=True, timeout=20, check=True)
    assert Path(run.stdout.strip()).samefile(directory)


def test_invalid_python_override_is_not_a_site_block(tmp_path, monkeypatch, capsys):
    import research_sohu_author_feed as sohu
    invalid = tmp_path / 'python.exe'
    invalid.write_bytes(b'not an executable')
    monkeypatch.setenv('CLOAKBROWSER_PYTHON', str(invalid))
    monkeypatch.setattr(subprocess, 'Popen', forbid)
    assert sohu.main(['--output-dir', str(tmp_path / 'out')]) == 2
    assert json.loads(capsys.readouterr().out)['stop_reason'] == 'CLOAKBROWSER_UNAVAILABLE'


def test_real_node_reports_missing_browser_before_navigation(tmp_path):
    try:
        node = br.node_exe()
    except br.MissingRuntime as exc:
        pytest.skip(str(exc))
    cfg = tmp_path / 'config.json'
    cfg.write_text('{}', encoding='utf-8')
    for name, args in [('xianyu_recommend', [str(cfg)]),
                       ('zhihu_question_hot_comments', ['about:blank', str(tmp_path)])]:
        runner = br.ROOT / 'scripts/adapters' / name.split('_')[0] / f'research_{name}.mjs'
        proc = subprocess.run([node, str(runner), *args], timeout=20, text=True, capture_output=True,
                              env=dict(os.environ, RESEARCH_PUBLIC_BROWSER_EXE=str(tmp_path / 'absent')))
        assert proc.returncode == 2
        assert json.loads(proc.stdout)['error'] == 'browser_not_found'


def test_real_node_loads_playwright_in_isolated_home(tmp_path):
    try:
        node = br.node_exe()
    except br.MissingRuntime as exc:
        pytest.skip(str(exc))
    modules = br.node_modules()
    js = '''
const pw = require(require('node:path').join(process.argv[1], 'playwright'));
(async () => {
  const context = await pw.request.newContext();
  await context.dispose();
  console.log(JSON.stringify([process.version, pw.chromium.name()]));
})().catch(err => { console.error(err); process.exitCode=1; });
'''
    proc = subprocess.run([node, '-e', js, str(modules)], cwd=tmp_path, timeout=30,
                          text=True, encoding='utf-8', capture_output=True, check=True)
    version, engine = json.loads(proc.stdout)
    assert version.startswith('v') and engine == 'chromium'


def test_real_browser_on_in_memory_dom_only(monkeypatch):
    """Run the actual extraction expressions, not a mock driver or a --help call."""
    if _LOCAL_BROWSER:
        monkeypatch.setenv('AWR_CHROME', _LOCAL_BROWSER)
    import research_douyin_video as dy
    import research_instagram_ssr_comments as ig
    import research_weibo_search as weibo
    import research_xhs_browser as xhs
    try:
        node, env = br.node_browser_env()
    except br.MissingRuntime as exc:
        if str(exc).endswith(('_not_found', '_unsupported_platform', '_unavailable')):
            pytest.skip(str(exc))
        raise
    markup = ('<title>Offline DOM</title><div class="card-wrap"><h3>Fixture</h3>'
              '<article class="weibo-main">local card</article></div>'
              '<div class="comment-item"><span class="note-text">local note</span></div>'
              '<script type="application/json">{"comments_connection":{"edges":['
              '{"node":{"id":"1","text":"local comment"}}]}}</script>')
    js = '''
const {chromium} = require(require('node:path').join(process.env.PLAYWRIGHT_NODE_MODULES, 'playwright'));
const fixture = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.RESEARCH_PUBLIC_BROWSER_EXE,
    args:['--disable-background-networking', '--disable-component-update', '--disable-sync']});
  try {
    const ctx = await browser.newContext({offline:true, serviceWorkers:'block'});
    await ctx.route('**/*', route => route.abort());
    const page = await ctx.newPage();
    await page.setContent(fixture.markup);
    const results = [];
    for (const expression of fixture.expressions) results.push(JSON.parse(await page.evaluate(expression)));
    console.log(JSON.stringify(results));
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode=1; });
'''
    fixture = {'markup': markup, 'expressions': [weibo.EXTRACT_JS, dy.EXTRACT_JS, xhs.EXTRACT_JS, ig.EXTRACT_JS]}
    proc = subprocess.run([node, '-e', js], env=env, timeout=60, input=json.dumps(fixture),
                          text=True, encoding='utf-8', capture_output=True)
    assert proc.returncode == 0, proc.stderr[:3600]
    cards, media, notes, comments = json.loads(proc.stdout)
    assert cards['items'][0]['text'] == 'local card'
    assert media['title'] == 'Offline DOM' and media['sources'] == []
    assert notes['roots'][0]['text'] == 'local note'
    assert comments['comments'][0]['text'] == 'local comment'
