from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_gate_runtime_receipt():
    mod=_load('gate1792r','scripts/research_gate_runtime_1792.py')
    r=mod.load(); assert r['files']>=4 and r['gate_passed'] and r['boundary_confirmed']
