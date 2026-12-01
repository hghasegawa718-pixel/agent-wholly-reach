from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('xtl1786',ROOT/'scripts/research_x_timeline_gate_1786.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_x_timeline_full_gate_boundary():
    r=mod.load(); assert r['files']>30 and r['gate_passed'] and r['boundary_confirmed'] and not r['complete']
