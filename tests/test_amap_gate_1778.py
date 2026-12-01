from pathlib import Path
import importlib.util
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('amapgate1778', ROOT / 'scripts/research_amap_gate_1778.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_amap_full_gate_boundary_receipt():
    r = mod.load()
    assert r['files'] > 30 and r['gate_passed'] and r['boundary_confirmed'] and not r['complete']
