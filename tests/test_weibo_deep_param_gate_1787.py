from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('wpar1787',ROOT/'scripts/research_weibo_deep_param_gate_1787.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_weibo_deep_param_full_gate_boundary():
    r=mod.load(); assert r['files']>45 and r['gate_passed'] and r['probe_count']==15 and r['boundary_confirmed'] and not r['complete']
