"""Shared script locator: resolves research_*.py under the scripts tree.

Scripts live in subdirectories (engine/access/runtime/tools/adapters/...). Callers that used
to say `X / "scripts" / "research_y.py"` should call find_script(X / "scripts",
"research_y.py"); the rglob fallback finds the file wherever it moved.
"""
from pathlib import Path
import os as _os
import sys as _sys


def _prefer_bundled_python():
    """Make adapters that import requests/Pillow use this skill's wheel payload.

    Runs before those optional imports in adapters.  Only matching x64 hosts
    get a binary wheel; other hosts keep their normal import path.
    """
    if _sys.platform == 'win32' and _sys.maxsize > 2**32:
        tag = 'win32-x64'
    elif _sys.platform.startswith('linux') and getattr(_os, 'uname', lambda: None)() and _os.uname().machine == 'x86_64':
        tag = 'linux-x64'
    else:
        return
    directory = Path(__file__).resolve().parents[1] / 'vendor' / 'python' / tag
    if directory.is_dir():
        entry = str(directory)
        if entry in _sys.path:
            _sys.path.remove(entry)
        _sys.path.insert(0, entry)


_prefer_bundled_python()


def find_script(base, name):
    """

Return the path of `name` under `base`; falls back to a recursive search.

    `name` may carry a relative subpath ("scripts/research_x.py") for the direct lookup;
    the recursive fallback searches by basename only.
    """
    base = Path(base)
    direct = base / name
    if direct.is_file():
        return direct
    hits = list(base.rglob(Path(name).name))
    return hits[0] if hits else direct

