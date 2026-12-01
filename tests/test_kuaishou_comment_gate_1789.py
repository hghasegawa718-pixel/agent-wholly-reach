from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('ksgate1789',ROOT/'scripts/research_kuaishou_comment_gate_1789.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_kuaishou_comment_full_gate_closure():
    r=mod.load(); assert r['files']>45 and r['gate_passed'] and r['hint']==52 and r['complete']
