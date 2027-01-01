"""No network or legacy archive is needed for portable setup."""
import hashlib
import json
import sys

import pytest
import setup_runtime as setup


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, 'HERE', tmp_path)
    monkeypatch.setattr(setup, 'load_manifest', lambda: pytest.fail('unexpected pack access'))
    monkeypatch.setattr(setup, 'download_with_retry', lambda *a, **kw: pytest.fail('unexpected network'))
    monkeypatch.setattr(setup.rt, 'runtime_home', lambda: tmp_path / 'home')
    monkeypatch.setattr(setup.rt, 'module_available', lambda: False)
    monkeypatch.setattr(setup.rt.shutil, 'which', lambda *a, **kw: None)
    directory = tmp_path / 'assets/runtime-tools'
    directory.mkdir(parents=True)
    digest = hashlib.sha256(b'good').hexdigest()
    (directory / 'SHA2-256SUMS').write_text(f'{digest}  yt-dlp\n', encoding='ascii')
    return directory / 'yt-dlp'


@pytest.mark.parametrize('args', [[], ['--check']])
def test_default_offline_no_pack(isolated, args, monkeypatch, capsys):
    monkeypatch.setattr(setup.rt, 'host', lambda: ('linux', 'x64'))
    assert setup.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert not report['windows_pack_required']
    assert report['tools']['yt-dlp']['source'] == 'missing'
    assert not isolated.exists()


@pytest.mark.parametrize('os_id', ['ios', 'android', 'unknown'])
def test_external_only(isolated, monkeypatch, os_id, capsys):
    monkeypatch.setattr(setup.rt, 'host', lambda: (os_id, 'arm64'))
    assert setup.main([]) != 0
    assert json.loads(capsys.readouterr().out)['mode'] == 'external_host_required'
    assert setup.main(['--install-yt-dlp']) != 0
    assert not isolated.exists()


@pytest.mark.parametrize('system', [('windows', 'arm64'), ('linux', 'x64'), ('macos', 'x64'), ('termux', 'arm64')])
def test_windows_pack_refused_before_manifest(isolated, system, monkeypatch):
    monkeypatch.setattr(setup.rt, 'host', lambda: system)
    with pytest.raises(SystemExit) as exc:
        setup.main(['--windows-pack'])
    assert exc.value.code == 2


@pytest.mark.parametrize('os_id', ['linux', 'termux', 'macos'])
def test_atomic_file_and_reuse(isolated, monkeypatch, os_id):
    system = (os_id, 'arm64')
    supplied = isolated.parent / 'offline.bin'
    supplied.write_bytes(b'bad')
    isolated.write_bytes(b'original')
    with pytest.raises(ValueError, match='mismatch'):
        setup.install_ytdlp(system, supplied)
    assert isolated.read_bytes() == b'original'
    assert not list(isolated.parent.glob('.yt-*'))
    supplied.write_bytes(b'good')
    assert setup.install_ytdlp(system, supplied) == 'installed'
    assert setup.install_ytdlp(system) == 'already_installed'
    assert setup.rt.resolve('yt-dlp', setup.HERE, system) == ('managed', [sys.executable, '-I', str(isolated)])


def test_wrong_download_never_published(isolated, monkeypatch):
    def wrong(url, dest, **kwargs):
        assert url.endswith('/' + setup.rt.YTDLP_VERSION + '/yt-dlp')
        assert kwargs['expected_sha'] == hashlib.sha256(b'good').hexdigest()
        dest.write_bytes(b'bad')
    monkeypatch.setattr(setup, 'download_with_retry', wrong)
    with pytest.raises(ValueError, match='mismatch'):
        setup.install_ytdlp(('macos', 'arm64'))
    assert not isolated.exists()
