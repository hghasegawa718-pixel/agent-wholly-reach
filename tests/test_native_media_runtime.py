"""Static routing fixtures are not host probes. Native checks use only generated local inputs."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from agent_wholly_reach import portable_runtime as rt

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / 'scripts/runtime/research_media_full_read.py'


@pytest.fixture
def media(monkeypatch):
    monkeypatch.syspath_prepend(str(MEDIA.parent))
    import research_media_full_read as module
    return module


def _program(path, data=b'#!/bin/sh\nexit 1\n'):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(data)
    path.chmod(0o755)
    return path


def _elf(android=False):
    header = bytearray(256)
    header[:6] = b'\x7fELF\x02\x01'
    header[16:20] = b'\x03\x00\xb7\x00'
    return bytes(header) + (b'/system/bin/linker64\0' if android else b'/lib/ld-linux-aarch64.so.1\0')


def test_resolvers_never_spawn(monkeypatch):
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: pytest.fail('spawned'))
    for tool in rt.TOOLS:
        source, argv = rt.resolve(tool, ROOT)
        assert isinstance(argv, list) and (not argv or Path(argv[0]).is_absolute())
        assert source and all(isinstance(part, str) for part in argv)
        assert rt.resolve(tool, ROOT, ('ios', 'arm64')) == ('restricted', [])
        assert rt.resolve(tool, ROOT, ('android', 'arm64')) == ('restricted', [])
    for name in ('chrome', 'edge', 'browser'):
        assert rt.resolve(name, ROOT, ('termux', 'arm64')) == ('restricted', [])
    assert rt.venv_python(ROOT, ('ios', 'arm64')) is None
    assert rt.tessdata_dir(ROOT, system=('android', 'arm64')) is None
    assert rt.whisper_model(ROOT, ('android', 'arm64')) is None


def test_static_venv_architecture_and_launcher_selection(tmp_path, monkeypatch):
    linux = ('linux', 'arm64')
    interpreter = _program(tmp_path / '.venv/bin/python3', _elf())
    assert rt.venv_python(tmp_path / '.venv', linux) == interpreter
    assert rt.resolve('python', tmp_path, linux) == ('venv', [str(interpreter)])
    assert rt.venv_python(tmp_path / '.venv', ('linux', 'x64')) is None
    assert not rt.usable_executable(interpreter, ('macos', 'arm64'))
    assert not rt.usable_executable(interpreter, ('termux', 'arm64'))
    assert not rt.usable_executable(_program(tmp_path / 'renamed', b'MZ' + bytes(128)), linux)
    assert not rt.usable_executable(_program(tmp_path / 'fake.exe'), ('windows', 'x64'))
    android = _program(tmp_path / 'prefix/bin/node', _elf(android=True))
    monkeypatch.delenv('AWR_NODE', raising=False)
    monkeypatch.setenv('PREFIX', str(android.parent.parent))
    assert rt.resolve('node', tmp_path, ('termux', 'arm64')) == ('PATH', [str(android)])
    assert not rt.usable_executable(android, linux)
    chrome = _program(tmp_path / 'space here/chromium')
    monkeypatch.delenv('AWR_CHROME', raising=False)
    monkeypatch.delenv('AWR_EDGE', raising=False)
    monkeypatch.setattr(rt.shutil, 'which', lambda n: str(chrome) if n == 'chromium' else None)
    assert rt.resolve('browser', tmp_path, linux) == ('PATH', [str(chrome)])
    edge = _program(tmp_path / 'Edge', b'\xcf\xfa\xed\xfe\x0c\x00\x00\x01' + bytes(4) + b'\x02' + bytes(19))
    monkeypatch.setenv('AWR_EDGE', str(edge))
    assert rt.resolve('browser', tmp_path, linux) == ('missing', [])
    assert rt.resolve('browser', tmp_path, ('macos', 'arm64')) == ('configured', [str(edge)])
    assert not rt.usable_executable(edge, ('macos', 'x64'))


@pytest.mark.parametrize('name', ['x', 'fb', 'tt'])
def test_cli_needs_absolute_path_native_format_and_explicit_hash(name, tmp_path, monkeypatch):
    system = ('linux', 'arm64')
    key = 'AWR_' + name.upper() + '_CLI'
    path = _program(tmp_path / name, _elf())
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **k: pytest.fail('untrusted PATH lookup'))
    monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv(key + '_SHA256', raising=False)
    source, argv = rt.resolve(name, ROOT, system)
    assert source in ('bundled', 'missing')
    assert (argv == []) if source == 'missing' else len(argv) == 1
    monkeypatch.setenv(key, str(path))
    assert not rt.resolve(name, ROOT, system)[1]
    monkeypatch.setenv(key + '_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
    assert rt.resolve(name, ROOT, system) == ('configured', [str(path)])
    assert not rt.resolve(name, ROOT, ('linux', 'x64'))[1]
    monkeypatch.setenv(key, name)
    assert not rt.resolve(name, ROOT, system)[1]
    monkeypatch.setenv(key, str(path))
    path.write_bytes(_elf() + b'tampered')
    assert not rt.resolve(name, ROOT, system)[1]
    _program(path)
    monkeypatch.setenv(key + '_SHA256', hashlib.sha256(path.read_bytes()).hexdigest())
    assert not rt.resolve(name, ROOT, system)[1]


def test_non_native_data_and_failed_model_integrity(tmp_path, monkeypatch):
    system = ('linux', 'arm64')
    monkeypatch.delenv('TESSDATA_PREFIX', raising=False)
    monkeypatch.delenv('AWR_WHISPER_MODEL', raising=False)
    tess = rt.tessdata_dir(ROOT, system=system)
    assert tess is None or tess.is_dir()  # system OCR packs are used when no bundled pack ships
    assert rt.whisper_model(ROOT, system) == ROOT / 'assets/runtime-tools/asr/ggml-base.bin'
    for lang in ('', 'eng+', '../eng', 'eng+chi/sim', '--help', 'eng+..'):
        assert rt.tessdata_dir(ROOT, lang, system) is None
    monkeypatch.setenv('TESSDATA_PREFIX', str(tmp_path))
    (tmp_path / 'eng.traineddata').write_bytes(b'\x18' + bytes(2048))
    assert rt.tessdata_dir(ROOT, 'eng', system) == tmp_path
    assert rt.tessdata_dir(ROOT, 'eng+chi_sim', system) is None
    model = tmp_path / 'assets/runtime-tools/asr/ggml-base.bin'
    model.parent.mkdir(parents=True)
    model.write_bytes(b'lmgg' + bytes(1 << 20))
    monkeypatch.setenv('AWR_WHISPER_MODEL', str(model))
    monkeypatch.setenv('AWR_WHISPER_MODEL_SHA256', hashlib.sha256(model.read_bytes()).hexdigest())
    assert rt.whisper_model(tmp_path, system) is None  # managed hash cannot be replaced by env
    assert rt.whisper_model(ROOT, system) == model
    model.write_bytes(b'wrong format')
    assert rt.whisper_model(ROOT, system) is None


def test_missing_data_does_not_start_media_process(media, tmp_path, monkeypatch):
    monkeypatch.setattr(rt, 'resolve', lambda *a: ('PATH', ['/fake']))
    monkeypatch.setattr(rt, 'tessdata_dir', lambda *a: None)
    monkeypatch.setattr(rt, 'whisper_model', lambda *a: None)
    monkeypatch.setattr(subprocess, 'Popen', lambda *a, **kw: pytest.fail('spawned'))
    ocr = media.run_ocr(tmp_path / 'image.png', 'eng+chi_sim', 6, 10)
    assert ocr['status'] == 'runtime_unavailable' and ocr['reason'] == 'tessdata'
    row = media.run_asr(tmp_path / 'audio.m4a', ['ffmpeg'], 5, 10)
    assert row == {'asr_status': 'runtime_unavailable', 'asr_reason': 'whisper_model'}
    assert media.main(['--local-file', str(tmp_path / 'missing.wav'), '--url', 'https://example.invalid/media.wav',
                       '--output-dir', str(tmp_path / 'no-network')]) == 2


def test_native_python_and_node_local_execution():
    if rt.restricted():
        pytest.skip('No supported native subprocess environment')
    for name, args in [('python', ['-B', '-I', '-c', 'print(17 * 19)']), ('node', ['-p', '17 * 19'])]:
        _, cmd = rt.resolve(name, ROOT)
        if not cmd:
            pytest.skip('No local ' + name)
        result = subprocess.run([*cmd, *args], capture_output=True, check=True, timeout=20)
        assert result.stdout.strip() == b'323'


def test_native_offline_ocr_receipt(tmp_path):
    if not rt.resolve('tesseract', ROOT)[1] or not rt.tessdata_dir(ROOT, 'eng'):
        pytest.skip('Local OCR runtime or English traineddata missing')
    Image = pytest.importorskip('PIL.Image')
    ImageDraw = pytest.importorskip('PIL.ImageDraw')
    ImageFont = pytest.importorskip('PIL.ImageFont')
    try:
        font = ImageFont.load_default(size=64)
    except TypeError:
        pytest.skip('Pillow default font lacks size support')
    image = Image.new('RGB', (720, 150), 'white')
    ImageDraw.Draw(image).text((40, 35), 'LOCAL TEST 123', font=font, fill='black')
    path = tmp_path / 'sample image.png'
    image.save(path)
    out = tmp_path / 'ocr receipt'
    subprocess.run([sys.executable, '-B', '-I', str(MEDIA), '--local-file', str(path),
                    '--url', 'https://example.invalid/image.png', '--output-dir', str(out), '--ocr-languages', 'eng'],
                   check=True, capture_output=True, timeout=60)
    row = json.loads((out / 'media-full-read-result.json').read_text(encoding='utf-8'))
    assert row['acquisition'] == 'retained_local_bytes' and row['complete'] is False
    assert row['ocr']['status'] == 'ok' and 'LOCAL TEST 123' in row['ocr']['text']
    assert row['ocr']['text_sha256'] == hashlib.sha256(row['ocr']['text'].encode()).hexdigest()


def test_native_offline_asr_receipt(tmp_path):
    # Local synthetic speech fixture (committed): ffmpeg flite 16 kHz mono WAV.
    fixture = os.getenv('AWR_TEST_SYNTHETIC_WAV') or str(
        Path(__file__).resolve().parent / 'fixtures' / 'synthetic-speech.wav')
    if not Path(fixture).is_file():
        pytest.skip('No local synthetic speech fixture available')
    assert Path(fixture).is_file() and Path(fixture).suffix.lower() == '.wav'
    out = tmp_path / 'asr receipt'
    subprocess.run([sys.executable, '-B', '-I', str(MEDIA), '--local-file', fixture,
                    '--url', 'https://example.invalid/synthetic.wav', '--output-dir', str(out), '--asr-seconds', '15'],
                   check=True, capture_output=True, timeout=180)
    row = json.loads((out / 'media-full-read-result.json').read_text(encoding='utf-8'))
    assert row['acquisition'] == 'retained_local_bytes' and row['complete'] is False
    audio = row['audio']
    assert audio['asr_status'] == 'ok' and audio['transcription'].strip()
    assert audio['transcript_sha256'] == hashlib.sha256((out / audio['transcript_file']).read_bytes()).hexdigest()


def test_native_venv_does_not_select_base_interpreter(tmp_path):
    if rt.restricted():
        pytest.skip('No supported native subprocess environment')
    venv = pytest.importorskip('venv')
    directory = tmp_path / 'test venv'
    venv.EnvBuilder(with_pip=False, symlinks=os.name != 'nt').create(directory)
    python = rt.venv_python(directory)
    assert python is not None
    result = subprocess.run([str(python), '-B', '-I', '-c', 'import sys; print(sys.prefix)'],
                            check=True, text=True, capture_output=True, timeout=15)
    assert Path(result.stdout.strip()).samefile(directory)
