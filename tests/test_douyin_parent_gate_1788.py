from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('dpar1788',ROOT/'scripts/research_douyin_parent_gate_1788.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_douyin_parent_full_gate_closure():
    r=mod.load(); assert r['files']>45 and r['gate_passed'] and r['tree_nodes']==3 and r['complete']
