from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def _load(name, rel):
    spec=importlib.util.spec_from_file_location(name,ROOT/rel)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def test_wechat_token_boundary_receipt():
    mod=_load('wx1795','scripts/research_wechat_token_boundary_1795.py')
    r=mod.load(); assert r['files']>=4 and r['variants']==2 and r['boundary_confirmed']
def test_wechat_token_adapter_has_no_proxy_persistence():
    t=(ROOT/'scripts/research_wechat_comment_token_variants.py').read_text(encoding='utf-8')
    assert 'proxy_endpoint_sha256' in t and '\"proxy\": proxy' not in t
