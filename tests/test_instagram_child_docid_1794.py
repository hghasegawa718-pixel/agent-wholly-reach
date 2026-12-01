from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_instagram_child_docid_receipt():
    mod=_load('ig1794','scripts/research_instagram_child_docid_1794.py')
    r=mod.load(); assert r['files']>=5 and r['boundary_confirmed']
