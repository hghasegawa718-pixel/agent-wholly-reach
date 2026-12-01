from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_instagram_proxy_recovery_receipt():
    mod=_load('ig1791','scripts/research_instagram_proxy_recovery_1791.py')
    r=mod.load(); assert r['files']>170 and r['unique_nodes']>=2516 and r['replies']>=5 and r['boundary_confirmed']
def test_instagram_receipt_has_no_proxy_endpoint():
    base=ROOT/'assets/live-receipts-1.6.359/instagram-proxy-recovery-1791'
    for p in base.rglob('*'):
        if not p.is_file(): continue
        text=p.read_text(encoding='utf-8',errors='ignore')
        assert 'http://127.0.0.1' not in text and 'https://localhost' not in text,p
