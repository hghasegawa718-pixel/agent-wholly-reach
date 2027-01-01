"""Discover native Python package layouts without importing optional dependencies.

The runner uses the current interpreter. Only use matching Python minor-version
paths, never an arbitrary neighbouring skill or a Windows bundle on POSIX.
Discovery is not an import probe; callers verify their actual entry point.
"""
from __future__ import annotations

from pathlib import Path
import sys
import sysconfig

from . import portable_runtime as rt


def package_dir(root, name, *, system=None) -> Path | None:
    system = system or rt.host()
    if rt.restricted(system) or not name.isidentifier():
        return None
    base = Path(root) / 'vendor' / 'runtime' / name
    module = 'trafilatura' if name == 'extract' else name
    minor = f'python{sys.version_info.major}.{sys.version_info.minor}'
    candidates = []
    if system[0] == 'windows':
        candidates.append(base / 'Lib/site-packages')
    else:
        candidates.extend(base / lib / minor / 'site-packages' for lib in ('lib', 'lib64'))
    candidates.extend((base / 'site-packages', base))
    if system == rt.host():
        candidates.extend(Path(sysconfig.get_path(k)) for k in ('purelib', 'platlib'))
        # Distro Python can put pure Python packages in dist-packages.
        candidates.extend(p for item in sys.path if (p := Path(item)).is_absolute()
                          and p.name == 'dist-packages' and p.parts[:2] == ('/', 'usr'))
    for site in candidates:
        if (site / module / '__init__.py').is_file():
            return site
    return None
