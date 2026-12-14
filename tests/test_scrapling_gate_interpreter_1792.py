from pathlib import Path
import importlib.util, os, sys
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,_paths.find_script(ROOT,rel))
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_scrapling_mcp_interpreter_selection(monkeypatch):
    gate=_load('gate1792','scripts/research_scrapling_gate.py')
    monkeypatch.setattr(gate.os,'name','posix')
    assert gate._select_mcp_interpreter()==sys.executable
def test_windows_gate_interpreter_has_pywintypes():
    gate=_load('gate1792b','scripts/research_scrapling_gate.py')
    if os.name!='nt': return
    chosen=gate._select_mcp_interpreter()
    assert Path(chosen).exists() and gate._probe_interpreter(chosen)
