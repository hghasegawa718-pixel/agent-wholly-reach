"""Every inventory item is checked, including non-callable cards."""
import copy
import importlib.util
from pathlib import Path
import json
import subprocess
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT/'capabilities/plan.py'
spec = importlib.util.spec_from_file_location('offline_capability_plan', ENTRY)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
DATA = p.load()


@pytest.fixture(autouse=True)
def _assume_local_readiness(monkeypatch):
    """These tests cover routing semantics only; host readiness is covered by adapter_status tests."""
    monkeypatch.setattr(p.st, 'assess', lambda *a, **k: {
        'status': 'READY', 'reason': 'test fixture', 'missing': [], 'evidence': []})


def test_inventory_and_instructions():
    report = p.audit(DATA)
    assert report['ok'] and not report['live_verified'], report['errors']
    assert report['registered']==report['current']
    assert report['adapters']>0
    assert 'capabilities/plan.py' in (ROOT/'SKILL.md').read_text(encoding='utf-8')
    assert (ROOT/'capabilities/README.md').is_file()


@pytest.mark.parametrize('card', DATA['cards'], ids=lambda c:c['path'])
def test_every_card(card):
    assert card['trigger'] and card['verify'] and card['requires'] and card['purpose']
    scope='generic' if card['scope']=='*' else card['scope']
    target=next(iter(card['target']),'')
    have=set(card['requires'])
    assert p.eligible(card,scope,'unrelated',have,target) is None
    if card.get('audit'):
        stem,line=card['audit'].split(':')
        lines=(ROOT/'docs/adapter-audit/groups'/(stem+'.md')).read_text(encoding='utf-8-sig').splitlines()
        assert lines[int(line)-1].strip()=='## '+card['path']
    if card['role']!='candidate':
        assert not card['needs']
        for facet in card['facets']:
            assert p.eligible(card,scope,facet,have,target) is None
            if card['role']=='manual':
                route=p.plan(DATA,scope,[facet],target=target)
                assert any(x['path']==card['path'] for lane in route['requirements'] for x in lane['review_only'])
                assert not any(x['script']==card['path'] for x in route['next_steps'])
        return
    for n in card['needs']:
        item=p.eligible(card,scope,n,have,target)
        assert item and not item['missing']
        assert p.eligible(card,scope,n,set(),target)['missing']
        if card['scope']!='*':assert p.eligible(card,'other',n,have,target) is None
        if target:assert p.eligible(card,scope,n,have,'unrelated') is None
        lane=p.plan(DATA,scope,[n],have,target)['requirements'][0]
        assert card['path'] in [x['path'] for x in lane['choices']]
        if card['history'] in ('version_changed','conflict_help_only'):
            assert lane['first']!=card['path']


def test_registry_drift():
    damaged=copy.deepcopy(DATA);damaged['cards'][0]['sha256']='0'*64
    damaged['cards'].append(damaged['cards'][0]);damaged['cards'].pop(1)
    errors=p.audit(damaged)['errors']
    for error in ('duplicate:','changed:','unregistered:'):assert any(k.startswith(error) for k in errors)


def test_bilibili_parallel_and_conditional():
    result=p.plan(DATA,'B站',['roots','danmaku'],['url','cid'],'video')
    assert [Path(x['first']).stem for x in result['requirements']]==['research_bilibili_comments','research_bilibili_danmaku_xml']
    assert not result['accepted'] and not result['executed']
    result=p.plan(DATA,'bilibili',['segmented'],['cid'],'video')
    assert result['requirements'][-1]['state']=='waiting_input'
    assert result['requirements'][1]['state']=='recheck_required'
    assert p.plan(DATA,'bilibili',['roots'],['url'],'article')['requirements'][0]['first'] is None


def test_review_and_receipt_contract():
    route=p.plan(DATA,'youtube',['roots'],['url'],'video')
    row=dict(need='roots',kind='roots',state='observed',source='public record',scope='visible window',
             target_match=True,script=route['requirements'][0]['first'],method='public_read',receipt='r1',
             object_id='v1',locator='window 1',count=3,complete=False)
    result=p.check(route,[row]);assert result['format_complete'] and result['partial']==['roots'] and not result['accepted']
    for flaw in [dict(method='CLI_HELP'),dict(boundary='login'),dict(kind='article'),dict(count=0),
                 dict(target_match=False),dict(complete=True,has_more=True),dict(script='../other.py')]:
        assert not p.check(route,[{**row,**flaw}])['format_complete']
    with pytest.raises(ValueError):p.check(route,[row,row])
    with pytest.raises(ValueError):p.plan(DATA,'unknown-provider',['roots'])
    with pytest.raises(ValueError):p.plan(DATA,'generic',[],finding='number')
    review=p.plan(DATA,'generic',[],['pdf','line-layout','spec','inputs'],finding='number',gap='F2')
    assert [r['need'] for r in review['requirements']]==['table','numeric']
    assert not p.check(review,[])['format_complete']
    for lane in review['requirements']:
        base={**row,'need':lane['need'],'kind':lane['need'],'script':lane['first'],'method':'local_analysis'}
        assert p.check(review,[base])['gaps'][lane['need']]=='new_evidence_needed'


def test_cli_no_side_effects(tmp_path):
    proc=subprocess.run([sys.executable,'-B',str(ENTRY),'plan','--platform','youtube','--object','video',
                         '--need','thread','--have','url'],cwd=tmp_path,capture_output=True,timeout=30)
    assert proc.returncode==2 and not list(tmp_path.iterdir())
    assert json.loads(proc.stdout)['requirements'][1]['state']=='waiting_input'


def test_conflicted_candidate_with_valid_fallback():
    src=next(c for c in DATA['cards'] if c['path'].endswith('/research_bilibili_comments.py'))
    bad={**src,'history':'conflict_help_only','priority':0}
    good={**src,'scope':'*','path':'scripts/verified_alternative.py','priority':100}
    data={'skill':DATA['skill'],'cards':[bad,good]}
    route=p.plan(data,'bilibili',['roots'],['url'],'video')
    assert route['requirements'][0]['first']==good['path']
    assert p.explain(data,bad['path'],route)['reasons']['roots']=='recheck_required'
    assert p.explain(data,good['path'],route)['reasons']['roots']=='first_candidate'
    skipped=p.explain(data,good['path'],p.plan(data,'bilibili',['roots'],[],'video'))
    assert skipped['reasons']['roots']=='missing:url'
    assert p.check(route,[{'need':'roots','state':'observed','method':'public_read','script':bad['path']}])['gaps']['roots']=='no_business_receipt'


def row(route, need, **fields):
    script=next(x['first'] for x in route['requirements'] if x['need']==need)
    return dict({'kind':need,'need':need,'script':script,'state':'observed','target_match':True,
                 'scope':'first window','source':'public record','locator':'page 1','receipt':'id-'+need,
                 'object_id':'obj','count':3,'complete':False,'method':'local_analysis'},**fields)


def test_multistage_manifest():
    plan=p.plan(DATA,'weibo',['sample','roots'],['corpus','url','receipts-2'],'post',True)
    assert plan['order']==[['roots'],['merge'],['sample']]
    assert [x['needs'] for x in plan['next_steps']]==[['roots']]
    roots=row(plan,'roots',method='public_read')
    merged=row(plan,'merge',dedup_key='id',inputs=2,input_receipts=['id-roots','second'])
    sample=row(plan,'sample',denominator=3,dedup_key='id',limitations='bounded',input_receipts=['id-roots','id-merge'])
    assert [x['needs'] for x in p.check(plan,[roots])['next_steps']]==[['merge']]
    assert [x['needs'] for x in p.check(plan,[merged,roots])['next_steps']]==[['sample']]
    result=p.check(plan,[sample,merged,roots])
    assert result['format_complete'] and not result['next_steps'] and not result['accepted']
    assert result['partial']==['merge','roots','sample']
    for bad in ({'inputs':1},{'object_id':'elsewhere'},{'input_receipts':['id-roots','id-roots']},
                {'input_receipts':['else','second']},{'input_receipts':['id-merge','id-roots']}):
        failed=p.check(plan,[roots,{**merged,**bad},sample])
        assert 'merge' in failed['gaps'] and 'merge' in failed['blocked_by']['sample']
    for bad in ({'object_id':'other'},{'denominator':1},{'input_receipts':['id-roots']},
                {'complete':True,'has_more':False,'stop_reason':'exhausted'}):
        assert 'sample' in p.check(plan,[roots,merged,{**sample,**bad}])['gaps']
    assert p.plan(DATA,'generic',['sample'],['corpus'])['next_steps'][0]['needs']==['sample']


def test_parallel_media_and_boundary():
    plan=p.plan(DATA,'youtube',['thread','video'],['url','local-media','root-receipt'],'video')
    assert [x['needs'] for x in plan['next_steps']]==[['roots'],['frames','audio']]
    held=p.check(plan,[row(plan,'roots',boundary='login')])
    assert held['review_records']==['roots'] and held['blocked_by']=={'replies':['roots']}
    assert [x['needs'] for x in held['next_steps']]==[['frames','audio']]
    bad=row(plan,'roots',complete=True,has_more=False,stop_reason='timeout')
    assert p.check(plan,[bad])['gaps']['roots']=='pagination_unproven'
    a=row(plan,'audio',timecode='00:10');b=row(plan,'frames',timecode='00:10')
    assert 'audio' in p.check(plan,[a,{**b,'object_id':'wrong'}])['gaps']
    assert 'frames' not in p.check(plan,[b,a])['gaps']


def test_finding_dependency_and_receipts():
    plan=p.plan(DATA,'generic',[],['pdf','line-layout','spec','inputs'],finding='number',gap='F3')
    assert plan['order']==[['table'],['numeric']]
    evidence={'gap_id':'F3','new_evidence':True,'unit':'USD'}
    a=row(plan,'table',**evidence,page=2,column='price')
    b=row(plan,'numeric',**evidence,formula='n/2',input_locators=['p2'],input_receipts=['id-table'])
    assert p.check(plan,[a,b])['format_complete']
    assert p.check(plan,[a,{**b,'gap_id':'F1'}])['gaps']['numeric']=='new_evidence_needed'
    assert p.check(plan,[b])['blocked_by']['numeric']==['table']
    assert p.check(plan,[a,{**b,'input_receipts':['id-table','id-numeric']}])['gaps']['numeric']=='self_reference'


def test_audit_link_must_match_path():
    data=copy.deepcopy(DATA)
    card=next(c for c in data['cards'] if c.get('audit'))
    card['audit']=card['audit'].split(':')[0]+':999999'
    assert 'stale-audit:'+card['path'] in p.audit(data)['errors']
