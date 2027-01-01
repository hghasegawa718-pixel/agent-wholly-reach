"""Local dependency selection for browser adapters. No browser or subprocess on import."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from agent_wholly_reach import portable_runtime as rt

# Only this JS-only archive is portable. Never extract a Windows browser or Node.
_PLAYWRIGHT_SHA256 = 'ddf487f8a49fe18f01f11126302cb2a87def4c00233ebf86a8cb3892b59a0dca'


class MissingRuntime(RuntimeError):
    """A short, non-sensitive reason suitable for adapter receipts."""


def executable(name: str) -> str:
    source, argv = rt.resolve(name, ROOT)
    if len(argv) != 1:
        suffix = 'unsupported_platform' if source == 'restricted' else 'not_found'
        raise MissingRuntime(f'{name}_{suffix}')
    return argv[0]


def native_path(value: str) -> str:
    path = Path(value).expanduser()
    return str(path) if rt.usable_executable(path) else ''


def node_exe() -> str:
    return executable('node')


def node_executable() -> str:
    return node_exe()


def browser_exe() -> Path:
    return Path(executable('browser'))


def venv_interpreter(variable: str, *directories: Path) -> str:
    """Validate an explicit override or select a host-matching venv, not its base Python."""
    explicit = os.environ.get(variable, '').strip()
    if explicit:
        return native_path(explicit)
    for folder in directories:
        path = rt.venv_python(folder)
        if path:
            return str(path)
    return ''


def _has_playwright(directory: Path) -> bool:
    return (directory.is_absolute() and (directory / 'playwright/package.json').is_file()
            and (directory / 'playwright/index.js').is_file())


def playwright_modules() -> Path:
    return node_modules()


def node_modules() -> Path:
    """Use configured modules first. Unpack verified JS only when actually requested."""
    explicit = os.getenv('PLAYWRIGHT_NODE_MODULES')
    candidates = [Path(explicit).expanduser()] if explicit else []
    candidates.extend(Path(d).expanduser() for d in os.getenv('NODE_PATH', '').split(os.pathsep) if d)
    candidates.extend([ROOT / 'assets/browser-bridge/node_modules', ROOT / 'node_modules',
                       rt.runtime_home() / 'tools/browser-bridge/node_modules'])
    for directory in candidates:
        if _has_playwright(directory):
            return directory
    from _safe_extract import safe_extract_zip, user_cache_dir
    archive = ROOT / 'assets/agent-reach/runtime-tools/playwright-node-modules.zip'
    try:
        base = user_cache_dir('playwright-modules')
        modules = base / 'node_modules'
        if _has_playwright(modules):
            return modules
        if not archive.is_file():
            raise MissingRuntime('playwright_node_modules_unavailable')
        if hashlib.sha256(archive.read_bytes()).hexdigest() != _PLAYWRIGHT_SHA256:
            raise MissingRuntime('playwright_archive_invalid')
        safe_extract_zip(archive, base, ready_marker='node_modules/playwright/index.js')
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        raise MissingRuntime('playwright_extraction_failed') from exc
    if not _has_playwright(modules):
        raise MissingRuntime('playwright_node_modules_unavailable')
    return modules


def node_browser_env() -> tuple[str, dict[str, str]]:
    node = node_exe()
    browser = browser_exe()
    modules = node_modules()
    return node, dict(os.environ, RESEARCH_PUBLIC_BROWSER_EXE=str(browser),
                      PLAYWRIGHT_NODE_MODULES=str(modules))
