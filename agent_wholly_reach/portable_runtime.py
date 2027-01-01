"""Read-only host and command discovery. Never spawn a process or install during planning."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import os
from pathlib import Path
import platform
import shutil
import sys
import sysconfig

YTDLP_VERSION = '2026.10.26'
WINDOWS_BINARIES = {'x64': 'yt-dlp.exe', 'arm64': 'yt-dlp_arm64.exe', 'x86': 'yt-dlp_x86.exe'}
TOOLS = ('yt-dlp', 'ffmpeg', 'ffprobe', 'node')


def host(platform_id=None, machine=None, env=None):
    env = os.environ if env is None else env
    pid = (platform_id or sys.platform).lower()
    cpu = (machine or platform.machine() or 'unknown').lower()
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


def _usable(path, windows):
    return (path.is_file() and (path.suffix.lower() == '.exe' if windows else
            path.suffix.lower() not in {'.exe', '.bat', '.cmd'} and os.access(path, os.X_OK)))


def resolve(name, root, system=None):
    """Return (source, argv prefix); discovery is not a successful version probe."""
    if name not in TOOLS:
        raise ValueError('Unknown runtime tool')
    system = system or host()
    if restricted(system):
        return 'restricted', []
    os_id, arch = system
    windows = os_id == 'windows'
    exe = name + ('.exe' if windows else '')
    root = Path(root)
    if name == 'yt-dlp' and (asset := asset_name(system)):
        local = root / 'assets/runtime-tools' / asset
        if verified(root, local):
            if windows:
                return ('bundled' if arch == 'x64' else 'managed'), [str(local)]
            if sys.executable:
                return 'managed', [sys.executable, '-I', str(local)]
    home = runtime_home()
    candidates = []
    if name == 'yt-dlp':
        bindir = 'Scripts' if windows else 'bin'
        candidates += [('venv', folder / bindir / exe) for folder in (root / '.venv', home / 'venv')]
    elif system == ('windows', 'x64'):
        folder = 'node' if name == 'node' else 'ffmpeg/bin'
        candidates.append(('managed', home / 'tools' / folder / exe))
    if os_id == 'termux' and os.environ.get('PREFIX'):
        candidates.append(('PATH', Path(os.environ['PREFIX']) / 'bin' / exe))
    for source, path in candidates:
        if path.is_absolute() and _usable(path, windows):
            return source, [str(path)]
    found = shutil.which(exe)
    if found and Path(found).is_absolute() and _usable(Path(found), windows):
        # A corrupt managed file must not become trusted just because it is also on PATH.
        if Path(found).resolve().parent != (root / 'assets/runtime-tools').resolve():
            return 'PATH', [found]
    if name == 'yt-dlp' and module_available():
        return 'python', [sys.executable, '-I', '-m', 'yt_dlp']
    return 'missing', []
