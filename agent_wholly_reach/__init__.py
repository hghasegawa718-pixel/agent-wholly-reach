"""Agent Wholly Reach - unified read-only CLI over social, primary-source, and quantitative routes."""
__version__ = "3.3.0"

# Prefer the runtime packaged with this skill on supported x64 hosts.  Optional
# system packages remain a fallback only when no bundled directory is present.
import os as _os
import sys as _sys
from pathlib import Path as _Path


def _prefer_bundled_python():
    if _sys.platform == 'win32' and _sys.maxsize > 2**32:
        tag = 'win32-x64'
    elif _sys.platform.startswith('linux') and getattr(_os, 'uname', lambda: None)() and _os.uname().machine == 'x86_64':
        tag = 'linux-x64'
    else:
        return
    directory = _Path(__file__).resolve().parents[1] / 'vendor' / 'python' / tag
    if directory.is_dir():
        entry = str(directory)
        if entry in _sys.path:
            _sys.path.remove(entry)
        _sys.path.insert(0, entry)


_prefer_bundled_python()
