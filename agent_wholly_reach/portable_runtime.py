"""Read-only host and command discovery. Never spawn a process or install during planning."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import sysconfig

YTDLP_VERSION = '2026.10.26'
WINDOWS_BINARIES = {'x64': 'yt-dlp.exe', 'arm64': 'yt-dlp_arm64.exe', 'x86': 'yt-dlp_x86.exe'}
TOOLS = ('yt-dlp', 'ffmpeg', 'ffprobe', 'node')


def host(platform_id=None, machine=None, env=None):
    env = os.environ if env is None else env
    pid = (platform_id or sys.platform).lower()
    # platform.machine() may fall back to launching external tools on some hosts.
    if machine is None:
        machine = (os.uname().machine if hasattr(os, 'uname') else
                   env.get('PROCESSOR_ARCHITEW6432') or env.get('PROCESSOR_ARCHITECTURE'))
    cpu = (machine or 'unknown').lower()
    arch = {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64', 'i686': 'x86', 'i386': 'x86'}.get(cpu, cpu)
    if pid in ('ios', 'ipados', 'tvos', 'watchos') or (pid == 'darwin' and (
            cpu.startswith(('iphone', 'ipad', 'ipod')) or hasattr(sys, 'getiosversion') or env.get('IPHONEOS_DEPLOYMENT_TARGET') and env.get('SIMULATOR_DEVICE_NAME'))):
        return 'ios', arch
    if pid.startswith(('linux', 'android')):
        if env.get('TERMUX_VERSION') or '/com.termux/files/usr' in env.get('PREFIX', ''):
            return 'termux', arch
        if pid.startswith('android') or (platform_id is None and hasattr(sys, 'getandroidapilevel')) or (
                env.get('ANDROID_ROOT') and env.get('ANDROID_DATA')):
            return 'android', arch
        return 'linux', arch
    return {'darwin': 'macos', 'win32': 'windows', 'windows': 'windows'}.get(pid, 'unknown'), arch


def restricted(system=None):
    return (system or host())[0] not in ('windows', 'macos', 'linux', 'termux')


def runtime_profile(system=None, env=None, dsh_go_dir=None):
    """Describe the observed execution backend without changing host/state policy."""
    system = system or host()
    env = os.environ if env is None else env
    evidence = []
    for key in ('DSH_HOME', 'DSH_INSTALL_DIR', 'DSH_PROFILE', 'DSH_SHELL', 'DSH_WEB_URL'):
        if env.get(key):
            evidence.append('env:' + key)
    root = Path(dsh_go_dir) if dsh_go_dir is not None else Path('/opt/dsh-go')
    if root.is_dir():
        evidence.append('path:' + str(root))
    for rel in ('direct/preload.mjs', 'direct/proot-dns.mjs'):
        if (root / rel).is_file():
            evidence.append('path:' + str(root / rel))
    node_options = str(env.get('NODE_OPTIONS', ''))
    if '/opt/dsh-go/direct' in node_options or 'proot-dns.mjs' in node_options:
        evidence.append('node_options:/opt/dsh-go/direct')
    rootfs = ''
    try:
        for line in Path('/etc/os-release').read_text(encoding='utf8', errors='replace').splitlines():
            if line.startswith('PRETTY_NAME='):
                rootfs = line.split('=', 1)[1].strip().strip('"')
                if rootfs:
                    evidence.append('os-release:' + rootfs)
                break
    except OSError:
        pass
    libc = ''
    try:
        import platform as _platform
        name, version = _platform.libc_ver()
        if name:
            libc = f'{name} {version}'.strip()
            evidence.append('libc:' + libc)
    except (OSError, ValueError):
        pass
    launcher = ''
    if env.get('DSH_HOME'):
        diag = Path(env['DSH_HOME']) / 'dsh-app/diagnostics.md'
        try:
            text = diag.read_text(encoding='utf8', errors='replace')
            for line in text.splitlines():
                if '启动方式' in line:
                    launcher = line.rsplit('：', 1)[-1].rsplit(':', 1)[-1].strip()
                    if launcher:
                        evidence.append('app-diagnostics:launcher=' + launcher)
                    break
        except OSError:
            pass
    if launcher == 'tawcroot' or (root.is_dir() and (root / 'direct/preload.mjs').is_file() and any(e.startswith('env:DSH_') for e in evidence)):
        kind = 'dsh-go-local-rootfs'
    else:
        kind = 'linux' if system[0] in ('linux','termux') else system[0]
    return {'kind': kind, 'os': system[0], 'arch': system[1], 'rootfs': rootfs or None,
            'libc': libc or None, 'launcher': launcher or None, 'evidence': evidence}


def runtime_home():
    """Match the optional Agent Reach tools location without importing its installer."""
    override = os.environ.get('DEEP_RESEARCH_AGENT_REACH_HOME')
    if override:
        return Path(override).expanduser()
    if os.name == 'nt':
        base = os.environ.get('LOCALAPPDATA') or os.environ.get('USERPROFILE') or Path.home()
    else:
        base = os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share'
    return Path(base) / 'deep-research-loop/agent-reach'


def module_available():
    # -I excludes user site, the working directory and PYTHONPATH. Do not import yt_dlp.
    return bool(sys.executable) and any((Path(sysconfig.get_path(key)) / 'yt_dlp/__main__.py').is_file()
                                        for key in ('purelib', 'platlib'))


def asset_name(system):
    if restricted(system):
        return None
    return WINDOWS_BINARIES.get(system[1]) if system[0] == 'windows' else 'yt-dlp'


def expected_hash(root, name):
    lines = (Path(root) / 'assets/runtime-tools/SHA2-256SUMS').read_text(encoding='ascii').splitlines()
    values = [fields[0] for line in lines if len(fields := line.split()) == 2 and fields[1] == name]
    if len(values) != 1 or len(values[0]) != 64 or not all(c in '0123456789abcdef' for c in values[0]):
        raise ValueError('Missing or ambiguous yt-dlp digest')
    return values[0]


@lru_cache(maxsize=8)
def _digest(path, size, mtime_ns, ctime_ns, inode):
    # Cache within one planner invocation, invalidating on replacement or change.
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def verified(root, path):
    try:
        st = path.stat()
        return (path.is_file() and not path.is_symlink() and st.st_size <= 96 << 20 and
                _digest(path, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino) == expected_hash(root, path.name))
    except (OSError, ValueError):
        return False


# These pins are independent of the installation and the contents of PATH.
_CLI = {
    'x': (('x-cli',), 'd2de422a7d7efd169d07fcdc59e2060392190874b81bb55db5d5881a2c61bb92'),
    'fb': (('facebook-cli',), 'ce5fb5ab0538fcf206c48645d56863133fd1e105e5a82b6b98d4acaecc6909ce'),
    'tt': (('tiktok-cli', 'tiktok-cli-0.2.1'), 'c135de98863278018f5bb2c8c8307c9a4402b2c2c75d8932014ecb3e388ed424'),
}
_CLI_LINUX_ARM64 = {
    'x': (('x-cli',), '6f61d34d09672a3c8d612c491ec8393e6fd52f77d993dafc08accaf2cd99dfcd'),
    'fb': (('facebook-cli',), 'e0b8fff6c64c034568d7d1f61f9116194024a0d1abfefe669c752cc5d555d890'),
    'tt': (('tiktok-cli',), 'ee1551b740b2b1939bfdc8b710cf0f46ded7977b89b1ac37924b3d59f60a8d77'),
}
_MEDIA = {
    'tesseract': ('ocr/tesseract/tesseract.exe', 'c66f0f12ed76f6aa455dac97684bbc86756d6a732380bee09122454cfda3f420'),
    'whisper-cli': ('asr/whisper/Release/whisper-cli.exe', '5d6dfed3346283b7deda6059540903c9fcffb438bdb9691dbbef8703215e74ab'),
}
# Official whisper.cpp b5907 Ubuntu x64 CPU release. Keep the shared libraries
# beside the CLI ($ORIGIN rpath); the executable digest is the trust anchor,
# mirroring the pinned Windows whisper-cli.exe rather than trusting PATH.
_MEDIA_LINUX = {
    'whisper-cli': ('asr/whisper-linux-x64/whisper-cli',
                    '83dc7b79be42a240583f83ee7f8ebfe7b5e06b527a8f217c18a1d4101d215dff'),
}
_MEDIA_LINUX_ARM64 = {
    'whisper-cli': ('asr/whisper-linux-arm64/whisper-cli',
                    '33f12cea6be50d77133f34c065c5cbf8bd85af585c037d8f03011b9f365a532c'),
}
_LANG = {
    'eng': '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2',
    'chi_sim': 'a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730',
}
_BASE_MODEL = '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'
_BROWSERS = ('browser', 'chrome', 'edge')
TOOLS += (*_BROWSERS, 'python', *_MEDIA, *_CLI)


def _pinned(path, digest):
    try:
        if not path.is_absolute() or path.is_symlink() or not path.is_file() or len(digest) != 64:
            return False
        st = path.stat()
        return _digest(path, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino) == digest.lower()
    except (OSError, ValueError):
        return False


def _usable(path, system, *, native=False):
    """Reject known foreign formats/architectures. Not a version or functionality probe."""
    os_id, arch = system
    try:
        if not path.is_absolute() or not path.is_file():
            return False
        if os_id == 'windows':
            if path.suffix.lower() != '.exe':
                return False
        elif path.suffix.lower() in {'.exe', '.bat', '.cmd', '.ps1'} or not os.access(path, os.X_OK):
            return False
        with path.open('rb') as stream:
            head = stream.read(4096)
            if os_id == 'windows':
                if len(head) < 64 or not head.startswith(b'MZ'):
                    return False
                stream.seek(int.from_bytes(head[60:64], 'little'))
                pe = stream.read(24)
                return (len(pe) == 24 and pe.startswith(b'PE\0\0') and
                        int.from_bytes(pe[4:6], 'little') == {'x64': 0x8664, 'x86': 332, 'arm64': 0xaa64}.get(arch)
                        and not pe[23] & 0x20)  # IMAGE_FILE_DLL
        if head.startswith(b'#!'):
            # Linux browser packages and Python entry points often use launchers.
            return not native and head[2:].lstrip().startswith(b'/') and b'\0' not in head.split(b'\n', 1)[0]
        if os_id == 'macos':
            cpu = {'x64': 0x1000007, 'arm64': 0x100000c}.get(arch)
            if head[:4] in (b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf'):
                count = int.from_bytes(head[4:8], 'big')
                stride = 20 if head[3] == 190 else 32
                return 0 < count <= 32 and len(head) >= 8 + count * stride and any(
                    int.from_bytes(head[i:i+4], 'big') == cpu for i in range(8, 8 + count * stride, stride))
            return (len(head) >= 32 and head.startswith(b'\xcf\xfa\xed\xfe') and
                    int.from_bytes(head[4:8], 'little') == cpu and int.from_bytes(head[12:16], 'little') == 2)
        if len(head) < 52 or not head.startswith(b'\x7fELF') or head[5] != 1:
            return False
        machine = {'x64': (2, 62), 'arm64': (2, 183), 'x86': (1, 3), 'armv7l': (1, 40), 'riscv64': (2, 243)}
        android = b'/system/bin/linker' in head or b'/apex/com.android.runtime/bin/linker' in head
        return ((head[4], int.from_bytes(head[18:20], 'little')) == machine.get(arch) and
                int.from_bytes(head[16:18], 'little') in (2, 3) and android == (os_id == 'termux'))
    except (OSError, ValueError, OverflowError):
        return False


def usable_executable(path, system=None):
    """Check an absolute launcher path statically; does not attest trust or capability."""
    system = system or host()
    return bool(path) and not restricted(system) and _usable(Path(path), system)


def venv_python(directory, system=None):
    """Keep the venv symlink itself: resolving it can select the base interpreter."""
    system = system or host()
    if restricted(system):
        return None
    paths = ('Scripts/python.exe',) if system[0] == 'windows' else ('bin/python', 'bin/python3')
    for relative in paths:
        path = Path(directory).absolute() / relative
        if _usable(path, system):
            return path
    return None


def _cli(name, root, system):
    # Never invoke an arbitrary X server or another program to discover what it is.
    dirs, pin = _CLI[name]
    key = 'AWR_' + name.upper() + '_CLI'
    if key in os.environ:
        path = Path(os.environ[key])
        if (_usable(path, system, native=True) and _pinned(path, os.getenv(key + '_SHA256', ''))
                and not path.resolve().is_relative_to((root / 'assets').resolve())):
            return 'configured', [str(path)]
        return 'missing', []
    if system == ('windows', 'x64'):
        for directory in dirs:
            path = root / 'assets' / directory / (name + '.exe')
            if not _pinned(path, pin) or not _usable(path, system, native=True):
                continue
            if not path.resolve().is_relative_to(root.resolve()):
                continue
            if name in ('x', 'tt'):
                try:
                    manifest = json.loads(path.with_name('manifest.json').read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if not isinstance(manifest, dict) or manifest.get('binary_sha256') != pin:
                    continue
            return 'bundled', [str(path)]
    if system == ('linux', 'arm64') and name in _CLI_LINUX_ARM64:
        dirs, pin = _CLI_LINUX_ARM64[name]
        for directory in dirs:
            path = root / 'assets' / directory / name
            if not _pinned(path, pin) or not _usable(path, system, native=True):
                continue
            if not path.resolve().is_relative_to(root.resolve()):
                continue
            if name in ('x', 'tt'):
                try:
                    manifest = json.loads(path.with_name('manifest-linux-arm64.json').read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if not isinstance(manifest, dict) or manifest.get('binary_sha256') != pin:
                    continue
            return 'bundled', [str(path)]
    return 'missing', []


def _playwright_cached_browsers(system=None, root=None):
    """Yield stock Playwright Chromium executables for the target OS.

    DSH Go's rootfs and desktop installations keep Playwright Chromium in a
    per-user cache instead of PATH. Discovery only: never launches, installs or
    downloads. Bases and patterns follow the target system, never the host, so
    cross-target planning (``resolve(..., system=(...))``) stays deterministic.
    ``PLAYWRIGHT_BROWSERS_PATH`` wins over defaults; ``0`` means the package-local
    ``.local-browsers`` beside an installed playwright/playwright-core module.
    Layouts follow Playwright's registry (including arm64 headless_shell and
    Google Chrome for Testing on macOS). Revisions are numeric, newest first.
    """
    os_id = (system or host())[0]
    root = Path(root).resolve() if root is not None else Path(__file__).resolve().parents[1]
    bases: list[Path] = []
    if os_id == 'windows':
        patterns = ('chromium-*/chrome-win*/chrome.exe',
                    'chromium_headless_shell-*/chrome-headless-shell-win*/chrome-headless-shell.exe')
    elif os_id == 'macos':
        patterns = ('chromium-*/chrome-mac-*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
                    'chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium',
                    'chromium_headless_shell-*/chrome-headless-shell-mac*/chrome-headless-shell')
    else:
        patterns = ('chromium-*/chrome-linux*/chrome',
                    'chromium_headless_shell-*/chrome-headless-shell-linux*/chrome-headless-shell',
                    'chromium_headless_shell-*/chrome-linux/headless_shell')
    override = str(os.environ.get('PLAYWRIGHT_BROWSERS_PATH') or '').strip()
    if override == '0':
        module_dirs = []
        if os.environ.get('PLAYWRIGHT_NODE_MODULES'):
            module_dirs.append(Path(os.environ['PLAYWRIGHT_NODE_MODULES']))
        for entry in os.environ.get('NODE_PATH', '').split(os.pathsep):
            if entry.strip():
                module_dirs.append(Path(entry))
        module_dirs += [root / 'assets/browser-bridge/node_modules', root / 'node_modules',
                        root / 'vendor/node/node_modules']
        for module_dir in module_dirs:
            for package in ('playwright-core', 'playwright'):
                local = module_dir / package / '.local-browsers'
                if local.is_dir() and local not in bases:
                    bases.append(local)
    elif override:
        bases.append(Path(override).expanduser())
    elif os_id == 'windows':
        if local := os.environ.get('LOCALAPPDATA'):
            bases.append(Path(local) / 'ms-playwright')
        bases.append(Path.home() / 'AppData' / 'Local' / 'ms-playwright')
    elif os_id == 'macos':
        # Official Playwright on macOS uses ~/Library/Caches only, not XDG.
        bases.append(Path.home() / 'Library' / 'Caches' / 'ms-playwright')
    else:
        if xdg := os.environ.get('XDG_CACHE_HOME'):
            bases.append(Path(xdg) / 'ms-playwright')
        bases.append(Path.home() / '.cache' / 'ms-playwright')
    seen = set()
    for base in bases:
        if not base.is_dir():
            continue
        for pattern in patterns:
            hits = [path for path in base.glob(pattern) if path not in seen]
            for path in sorted(hits, key=lambda item: _cache_revision(item, base), reverse=True):
                if path not in seen:
                    seen.add(path)
                    yield path


def _cache_revision(path, base):
    """Numeric revision from ``<family>-<revision>/...`` for newest-first order."""
    try:
        token = path.relative_to(base).parts[0]
        tail = token.rsplit('-', 1)[-1]
        return int(tail) if tail.isdigit() else -1
    except (ValueError, IndexError):
        return -1


def _candidates(name, root, system):
    os_id, arch = system
    windows = os_id == 'windows'
    exe = name + ('.exe' if windows else '')
    home = runtime_home()
    if name == 'python':
        for folder in (root / '.venv', home / 'venv'):
            if path := venv_python(folder, system):
                yield 'venv', path
        if sys.executable:
            yield 'python', Path(sys.executable)
    if name == 'yt-dlp':
        for folder in (root / '.venv', home / 'venv'):
            yield 'venv', folder / ('Scripts' if windows else 'bin') / exe
    elif name in ('node', 'ffmpeg', 'ffprobe') and system == ('windows', 'x64'):
        yield 'managed', home / 'tools' / ('node' if name == 'node' else 'ffmpeg/bin') / exe
    if os_id == 'termux' and os.getenv('PREFIX'):
        yield 'PATH', Path(os.environ['PREFIX']) / 'bin' / exe
    aliases = {'edge': ('msedge.exe',), 'chrome': ('chrome.exe',)} if windows else {
        'edge': ('microsoft-edge', 'microsoft-edge-stable', 'msedge'),
        'chrome': ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome'),
        'node': ('node', 'nodejs'), 'python': ('python3', 'python'),
    }
    for program in aliases.get(name, (exe,)):
        if found := shutil.which(program):
            yield 'PATH', Path(found)
        if os_id == 'macos':
            for base in ('/opt/homebrew/bin', '/usr/local/bin'):
                yield 'system', Path(base) / program
    if os_id in ('windows', 'macos', 'linux') and name == 'chrome':
        for path in _playwright_cached_browsers(system, root):
            yield 'playwright-cache', path
    if windows:
        relative = {'chrome': 'Google/Chrome/Application/chrome.exe', 'edge': 'Microsoft/Edge/Application/msedge.exe',
                    'node': 'nodejs/node.exe', 'tesseract': 'Tesseract-OCR/tesseract.exe'}
        if name in relative:
            for key in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
                if base := os.getenv(key):
                    yield 'system', Path(base) / relative[name]
    elif os_id == 'macos' and name in _BROWSERS:
        apps = ('Google Chrome', 'Chromium') if name == 'chrome' else ('Microsoft Edge',)
        for base in (Path('/Applications'), Path.home() / 'Applications'):
            for app in apps:
                yield 'system', base / (app + '.app') / 'Contents/MacOS' / app


def resolve(name, root, system=None):
    """Return (source, argv prefix); discovery is not a successful version probe."""
    if name not in TOOLS:
        raise ValueError('Unknown runtime tool')
    system = system or host()
    if restricted(system) or (system[0] == 'termux' and name in _BROWSERS):
        return 'restricted', []
    root = Path(root).absolute()
    if name in _CLI:
        return _cli(name, root, system)
    if name == 'browser':
        configured = [item for item in ('chrome', 'edge') if 'AWR_' + item.upper() in os.environ]
        for item in configured or ('chrome', 'edge'):
            source, argv = resolve(item, root, system)
            if argv:
                return source, argv
        return 'missing', []
    os_id, arch = system
    assets = root / 'assets/runtime-tools'
    if name == 'yt-dlp' and (asset := asset_name(system)):
        local = assets / asset
        if verified(root, local):
            if os_id == 'windows' and _usable(local, system):
                return ('bundled' if arch == 'x64' else 'managed'), [str(local)]
            if os_id != 'windows' and sys.executable:
                return 'managed', [sys.executable, '-I', str(local)]
    key = 'AWR_' + name.upper().replace('-', '_')
    if name in (*_MEDIA, 'node', 'chrome', 'edge') and key in os.environ:
        candidates = [('configured', Path(os.environ[key]))]
    else:
        if name in _MEDIA and system == ('windows', 'x64'):
            relative, pin = _MEDIA[name]
            if _pinned(assets / relative, pin) and _usable(assets / relative, system):
                return 'bundled', [str(assets / relative)]
        linux_media = _MEDIA_LINUX if system == ('linux', 'x64') else (_MEDIA_LINUX_ARM64 if system == ('linux', 'arm64') else {})
        if name in linux_media:
            relative, pin = linux_media[name]
            if _pinned(assets / relative, pin) and _usable(assets / relative, system, native=True):
                return 'bundled', [str(assets / relative)]
        candidates = _candidates(name, root, system)
    for source, path in candidates:
        # PATH and explicit configuration cannot promote a corrupt managed asset.
        if _usable(path, system) and not path.resolve().is_relative_to(assets.resolve()):
            return source, [str(path)]
    if name == 'yt-dlp' and module_available():
        return 'python', [sys.executable, '-I', '-m', 'yt_dlp']
    return 'missing', []


def tessdata_dir(root, languages='eng+chi_sim', system=None):
    """Find one directory containing ALL requested language packs, without running OCR."""
    system = system or host()
    parts = languages.split('+')
    if restricted(system) or not all(lang.isascii() and lang.replace('_', '').isalnum() for lang in parts):
        return None
    bundled = Path(root).absolute() / 'assets/runtime-tools/ocr/tesseract/tessdata'
    if 'TESSDATA_PREFIX' in os.environ:
        candidates = [Path(os.environ['TESSDATA_PREFIX'])]
    else:
        candidates = [bundled]
        _, cmd = resolve('tesseract', root, system)
        if cmd:
            folder = Path(cmd[0]).parent
            candidates.extend([folder / 'tessdata', folder.parent / 'share/tessdata'])
        if system[0] == 'linux':
            candidates.extend(Path('/usr/share') / rel for rel in
                              ('tesseract-ocr/5/tessdata', 'tesseract-ocr/4.00/tessdata', 'tessdata'))
    for folder in candidates:
        if not folder.is_absolute() or not folder.is_dir():
            continue
        try:
            managed = folder.resolve() == bundled.resolve()
            for lang in parts:
                file = folder / (lang + '.traineddata')
                if managed and not _pinned(file, _LANG.get(lang, '')):
                    break
                if not file.is_file() or file.stat().st_size < 1024:
                    break
                with file.open('rb') as stream:
                    if not 1 <= int.from_bytes(stream.read(4), 'little') <= 128:
                        break
            else:
                return folder
        except (OSError, ValueError):
            continue
    return None


def whisper_model(root, system=None):
    """Use verified platform-independent ggml weights. Never download a model."""
    if restricted(system):
        return None
    bundled = Path(root).absolute() / 'assets/runtime-tools/asr/ggml-base.bin'
    path = Path(os.getenv('AWR_WHISPER_MODEL', str(bundled)))
    try:
        pin = _BASE_MODEL if path.resolve() == bundled.resolve() else os.getenv('AWR_WHISPER_MODEL_SHA256', _BASE_MODEL)
        if _pinned(path, pin) and path.stat().st_size >= 1 << 20:
            with path.open('rb') as stream:
                if stream.read(4) == b'lmgg':
                    return path
    except (OSError, ValueError):
        pass
    return None
