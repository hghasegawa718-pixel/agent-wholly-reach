from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('audit1777',ROOT/'scripts/research_scrapling_doc_audit_1777.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def test_scrapling_doc_full_audit_receipt():
    r=mod.load()
    assert r['tool_count']==17
    assert r['complete'] is False
    assert r['boundary_confirmed'] is True
    assert r['files']>10
