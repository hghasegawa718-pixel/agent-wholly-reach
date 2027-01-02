"""Offline host and yt-dlp resolution tests, independent of the developer's PATH."""
import hashlib
import sys
from pathlib import Path

import pytest
from agent_wholly_reach import portable_runtime as rt

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('platform_id,machine,env,expected', [
    ('win32', 'AMD64', {}, ('windows', 'x64')),
    ('darwin', 'arm64', {}, ('macos', 'arm64')),
    ('darwin', 'x86_64', {}, ('macos', 'x64')),
    ('linux', 'x86_64', {'ANDROID_HOME': '/opt/sdk'}, ('linux', 'x64')),
    ('linux', 'aarch64', {}, ('linux', 'arm64')),
    ('linux', 'aarch64', {'PREFIX': '/data/data/com.termux/files/usr'}, ('termux', 'arm64')),
    ('android', 'aarch64', {'TERMUX_VERSION': '0.118'}, ('termux', 'arm64')),
    ('android', 'aarch64', {}, ('android', 'arm64')),
    ('linux', 'aarch64', {'ANDROID_ROOT': '/system', 'ANDROID_DATA': '/data'}, ('android', 'arm64')),
    ('ios', 'arm64', {}, ('ios', 'arm64')),
    ('ipados', 'arm64', {}, ('ios', 'arm64')),
    ('darwin', 'arm64', {'IPHONEOS_DEPLOYMENT_TARGET': '18', 'SIMULATOR_DEVICE_NAME': 'iPad'}, ('ios', 'arm64')),
])
def test_host(platform_id, machine, env, expected):
    assert rt.host(platform_id, machine, env) == expected


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.delenv('PREFIX', raising=False)
    monkeypatch.delenv('TERMUX_VERSION', raising=False)
    monkeypatch.setenv('PATH', '')
    monkeypatch.setattr(rt, 'runtime_home', lambda: tmp_path / 'managed')
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: None)
    monkeypatch.setattr(rt, 'module_available', lambda *a: False)
    root = tmp_path / 'skill'
    root.mkdir()
    return root


def fake_program(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
    path.chmod(0o755)
    return str(path)


def test_windows_only_accepts_verified_bundle(isolated, monkeypatch):
    system = ('windows', 'x64')
    exe = ROOT / 'assets/runtime-tools/yt-dlp.exe'
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: pytest.fail('must prefer verified bundle'))
    assert rt.resolve('yt-dlp', ROOT, system=system) == ('bundled', [str(exe)])
    bad = fake_program(isolated / 'assets/runtime-tools/yt-dlp.exe')
    manifest = exe.with_name('SHA2-256SUMS')
    (isolated / 'assets/runtime-tools/SHA2-256SUMS').write_bytes(manifest.read_bytes())
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: bad)
    assert rt.resolve('yt-dlp', isolated, system=system) == ('missing', [])


def test_managed_posix_zipapp_uses_isolated_python(isolated):
    asset = isolated / 'assets/runtime-tools/yt-dlp'
    fake_program(asset)
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    asset.with_name('SHA2-256SUMS').write_text(f'{digest}  yt-dlp\n', encoding='ascii')
    system = ('macos', 'arm64')
    assert rt.resolve('yt-dlp', isolated, system=system) == ('managed', [sys.executable, '-I', str(asset)])
    asset.write_bytes(b'invalid')
    assert rt.resolve('yt-dlp', isolated, system=system) == ('missing', [])


def test_local_venv_before_path(isolated, monkeypatch):
    preferred = fake_program(isolated / '.venv/bin/yt-dlp')
    other = fake_program(isolated / 'other/yt-dlp')
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: other)
    assert rt.resolve('yt-dlp', isolated, system=('linux', 'x64')) == ('venv', [preferred])


@pytest.mark.parametrize('system', [('macos', 'arm64'), ('linux', 'x64'), ('termux', 'arm64')])
def test_posix_path_then_python_then_missing(isolated, monkeypatch, system):
    fake_program(isolated / 'assets/runtime-tools/yt-dlp.exe')
    program = fake_program(isolated / '带 空格' / 'yt-dlp')
    monkeypatch.setattr(rt.shutil, 'which', lambda name, **kw: program if name == 'yt-dlp' else None)
    monkeypatch.setattr(rt, 'module_available', lambda *a: True)
    assert rt.resolve('yt-dlp', isolated, system=system) == ('PATH', [program])
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: None)
    assert rt.resolve('yt-dlp', isolated, system=system) == ('python', [sys.executable, '-I', '-m', 'yt_dlp'])
    monkeypatch.setattr(rt, 'module_available', lambda *a: False)
    assert rt.resolve('yt-dlp', isolated, system=system) == ('missing', [])


def test_termux_prefix_precedes_path(isolated, monkeypatch):
    prefix = isolated / 'termux'
    preferred = fake_program(prefix / 'bin/yt-dlp')
    other = fake_program(isolated / 'other/yt-dlp')
    monkeypatch.setenv('PREFIX', str(prefix))
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: other)
    assert rt.resolve('yt-dlp', isolated, system=('termux', 'arm64')) == ('PATH', [preferred])


@pytest.mark.parametrize('os_id', ['android', 'ios'])
def test_restricted_host_cannot_use_local_tools(isolated, monkeypatch, os_id):
    program = fake_program(isolated / 'bin/yt-dlp')
    monkeypatch.setattr(rt.shutil, 'which', lambda *a, **kw: program)
    monkeypatch.setattr(rt, 'module_available', lambda *a: True)
    assert rt.resolve('yt-dlp', isolated, system=(os_id, 'arm64')) == ('restricted', [])


@pytest.mark.parametrize('os_id,source', [('linux', 'missing'), ('android', 'restricted'), ('ios', 'restricted')])
def test_doctor_does_not_spawn_for_unavailable_tools(isolated, monkeypatch, os_id, source):
    from agent_wholly_reach import doctor

    monkeypatch.setattr(rt, 'host', lambda: (os_id, 'arm64'))
    monkeypatch.setattr(doctor, '__file__', str(isolated / 'agent_wholly_reach/doctor.py'))
    monkeypatch.setattr(doctor, 'script_roots', lambda: [isolated / 'scripts'])
    monkeypatch.setattr(doctor.subprocess, 'run', lambda *a, **kw: pytest.fail('unexpected process'))
    rows = {r['name']: r for r in doctor.checks()}
    for tool in ('yt-dlp', 'ffmpeg', 'ffprobe', 'node'):
        assert rows[tool]['ok'] is False
        assert rows[tool]['source'] == source


def test_bundled_linux_whisper_is_preferred_over_path(isolated, monkeypatch):
    monkeypatch.delenv("AWR_WHISPER_CLI", raising=False)
    monkeypatch.setattr(rt.shutil, "which", lambda *a, **kw: "/usr/bin/foreign-whisper-cli")
    source, argv = rt.resolve("whisper-cli", ROOT, system=("linux", "x64"))
    expected = ROOT / "assets/runtime-tools/asr/whisper-linux-x64/whisper-cli"
    if not expected.is_file():
        pytest.skip("linux x64 whisper asset is not shipped in this checkout")
    assert source == "bundled" and argv == [str(expected)]
    assert expected.is_file() and rt.usable_executable(expected, ("linux", "x64"))


def test_bundled_linux_arm64_whisper_is_pinned(isolated, monkeypatch):
    monkeypatch.delenv("AWR_WHISPER_CLI", raising=False)
    source, argv = rt.resolve("whisper-cli", ROOT, system=("linux", "arm64"))
    expected = ROOT / "assets/runtime-tools/asr/whisper-linux-arm64/whisper-cli"
    assert source == "bundled" and argv == [str(expected)]
    assert expected.is_file() and rt.usable_executable(expected, ("linux", "arm64"))


def test_playwright_cache_browser_is_discovered(tmp_path, monkeypatch):
    exe = tmp_path / "ms-playwright/chromium-9999/chrome-linux-arm64/chrome"
    exe.parent.mkdir(parents=True)
    header = bytearray(256)
    header[:6] = b"\x7fELF\x02\x01"
    header[16:20] = b"\x03\x00\xb7\x00"
    exe.write_bytes(bytes(header) + b"/lib/ld-linux-aarch64.so.1\0")
    exe.chmod(0o755)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    monkeypatch.setattr(rt.shutil, "which", lambda *a, **k: None)
    assert rt.resolve("chrome", tmp_path / "skill", ("linux", "arm64")) == (
        "playwright-cache", [str(exe)])


def _fake_pe_x64(path):
    data = bytearray(256)
    data[0:2] = b"MZ"
    data[60:64] = (128).to_bytes(4, "little")
    data[128:132] = b"PE\0\0"
    data[132:134] = (0x8664).to_bytes(2, "little")  # IMAGE_FILE_MACHINE_AMD64
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(data))


def _fake_macho_arm64(path):
    data = bytearray(64)
    data[0:4] = b"\xcf\xfa\xed\xfe"  # MH_MAGIC_64
    data[4:8] = (0x100000c).to_bytes(4, "little")  # CPU_TYPE_ARM64
    data[12:16] = (2).to_bytes(4, "little")  # MH_EXECUTE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(data))
    path.chmod(0o755)


def _isolate_browser_lookup(monkeypatch, tmp_path):
    for key in ("AWR_CHROME", "AWR_EDGE", "PLAYWRIGHT_BROWSERS_PATH", "PLAYWRIGHT_NODE_MODULES", "NODE_PATH"):
        monkeypatch.delenv(key, raising=False)
    empty = tmp_path / "no-system-browsers"
    for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA", "USERPROFILE", "HOME"):
        monkeypatch.setenv(key, str(empty))


def test_playwright_cache_windows_target_is_resolved(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    exe = tmp_path / "ms-playwright/chromium-9999/chrome-win64/chrome.exe"
    _fake_pe_x64(exe)
    assert rt.resolve("chrome", isolated, ("windows", "x64")) == (
        "playwright-cache", [str(exe)])


def test_playwright_cache_macos_target_is_resolved(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg-must-not-be-used"))
    exe = (tmp_path / "Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64"
           "/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing")
    _fake_macho_arm64(exe)
    assert rt.resolve("chrome", isolated, ("macos", "arm64")) == (
        "playwright-cache", [str(exe)])


def test_playwright_cache_linux_arm64_headless_shell_layout(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    exe = tmp_path / "ms-playwright/chromium_headless_shell-1255/chrome-linux/headless_shell"
    header = bytearray(256)
    header[:6] = b"\x7fELF\x02\x01"
    header[16:20] = b"\x03\x00\xb7\x00"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(bytes(header) + b"/lib/ld-linux-aarch64.so.1\0")
    exe.chmod(0o755)
    assert rt.resolve("chrome", isolated, ("linux", "arm64")) == (
        "playwright-cache", [str(exe)])


def test_playwright_cache_honors_browsers_path_override(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "default-cache"))
    default_exe = tmp_path / "default-cache/ms-playwright/chromium-9999/chrome-linux-arm64/chrome"
    custom_exe = tmp_path / "custom-browsers/chromium-1255/chrome-linux-arm64/chrome"
    for exe in (default_exe, custom_exe):
        header = bytearray(256)
        header[:6] = b"\x7fELF\x02\x01"
        header[16:20] = b"\x03\x00\xb7\x00"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(bytes(header) + b"/lib/ld-linux-aarch64.so.1\0")
        exe.chmod(0o755)
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path / "custom-browsers"))
    assert rt.resolve("chrome", isolated, ("linux", "arm64")) == (
        "playwright-cache", [str(custom_exe)])


def test_playwright_browsers_path_zero_uses_package_local_browsers(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    modules = tmp_path / "node_modules"
    monkeypatch.setenv("PLAYWRIGHT_NODE_MODULES", str(modules))
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", "0")
    exe = modules / "playwright-core/.local-browsers/chromium-1255/chrome-linux-arm64/chrome"
    header = bytearray(256)
    header[:6] = b"\x7fELF\x02\x01"
    header[16:20] = b"\x03\x00\xb7\x00"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_bytes(bytes(header) + b"/lib/ld-linux-aarch64.so.1\0")
    exe.chmod(0o755)
    assert rt.resolve("chrome", isolated, ("linux", "arm64")) == (
        "playwright-cache", [str(exe)])


def test_playwright_cache_prefers_highest_revision_numerically(isolated, tmp_path, monkeypatch):
    _isolate_browser_lookup(monkeypatch, tmp_path)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    older = tmp_path / "ms-playwright/chromium-9999/chrome-linux-arm64/chrome"
    newer = tmp_path / "ms-playwright/chromium-10000/chrome-linux-arm64/chrome"
    for exe in (older, newer):
        header = bytearray(256)
        header[:6] = b"\x7fELF\x02\x01"
        header[16:20] = b"\x03\x00\xb7\x00"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(bytes(header) + b"/lib/ld-linux-aarch64.so.1\0")
        exe.chmod(0o755)
    assert rt.resolve("chrome", isolated, ("linux", "arm64")) == (
        "playwright-cache", [str(newer)])


def test_runtime_profile_parses_fullwidth_launcher(tmp_path):
    home = tmp_path / "dsh-home"
    (home / "dsh-app").mkdir(parents=True)
    (home / "dsh-app" / "diagnostics.md").write_text("- 启动方式：tawcroot\n", encoding="utf-8")
    go = tmp_path / "dsh-go"
    (go / "direct").mkdir(parents=True)
    (go / "direct" / "preload.mjs").write_text("", encoding="utf-8")
    profile = rt.runtime_profile(system=("linux", "arm64"), env={"DSH_HOME": str(home)},
                                 dsh_go_dir=go)
    assert profile["launcher"] == "tawcroot"
    assert profile["kind"] == "dsh-go-local-rootfs"
    assert "app-diagnostics:launcher=tawcroot" in profile["evidence"]
