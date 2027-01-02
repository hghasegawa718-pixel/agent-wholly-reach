"""Offline test isolation + scripts-tree path bootstrap (builtins _paths)."""
import builtins
import importlib.util
import os
import sys
from pathlib import Path

os.environ.setdefault("DRL_BYPASS", "0")
os.environ.setdefault("AWR_BYPASS", "0")
os.environ.setdefault("DRL_NO_EGRESS_RETRY", "1")
os.environ.setdefault("AWR_NO_ESCALATE", "1")
# Legacy unit tests call business internals with synthetic/sandboxed runtimes.
# Dedicated preflight tests unset this and exercise the real gate.
os.environ.setdefault("AWR_PREFLIGHT_SELFTEST", "1")

_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(_SCRIPTS))
for _d in _SCRIPTS.rglob("*"):
    if _d.is_dir():
        _s = str(_d)
        if _s not in sys.path:
            sys.path.insert(0, _s)

_spec = importlib.util.spec_from_file_location("_paths", _SCRIPTS / "_paths.py")
_paths_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_paths_mod)
sys.modules["_paths"] = _paths_mod
builtins._paths = _paths_mod

def pytest_configure(config):
    config.addinivalue_line("markers", "external_integration(env): opt-in live network or native tool test")
    config.addinivalue_line("markers", "external_live: real public-network integration test")


def pytest_collection_modifyitems(config, items):
    """Keep external live/native probes out of the default offline suite."""
    selected, deselected = [], []
    for item in items:
        skip = False
        for mark in item.iter_markers(name="external_integration"):
            env = mark.args[0] if mark.args else ""
            if not env or not os.environ.get(env):
                skip = True
        if item.get_closest_marker("external_live") and not os.environ.get("AWR_TEST_LIVE_NETWORK"):
            skip = True
        (deselected if skip else selected).append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected
