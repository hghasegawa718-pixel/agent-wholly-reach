from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_public_egress_recovery_receipt():
    mod=_load('egress1790','scripts/research_public_egress_recovery_1790.py')
    r=mod.load(); assert r['files']>130 and r['gates']==4 and r['routes']==5 and r['complete']
def test_public_egress_route_choice_is_evidence_only():
    mod=_load('egressroute','scripts/research_public_egress_route.py')
    assert mod.choose_route({'status':200},{'status':200})=='direct'
    assert mod.choose_route({'status':None},{'status':200})=='proxy'
    assert mod.choose_route({'status':None},{'status':403})=='none'
