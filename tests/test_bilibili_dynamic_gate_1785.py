from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('bdgate1785',ROOT/'scripts/research_bilibili_dynamic_gate_1785.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_bilibili_dynamic_full_gate_and_route_probes_boundary():
    r=mod.load(); assert r['files']>50 and r['gate_passed'] and r['probe_count']==20 and r['boundary_confirmed'] and not r['complete']
