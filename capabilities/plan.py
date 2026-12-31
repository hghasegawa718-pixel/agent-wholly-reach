"""Offline capability routing. Never imports or starts the scripts being inspected."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {'.py', '.mjs', '.cjs', '.js', '.ps1', '.sh'}
EXCLUDE = {'__pycache__', 'node_modules', 'vendor', 'assets', '.venv', '.git'}
ALIASES = {'b站':'bilibili','微博':'weibo','公众号':'wechat','知乎':'zhihu','豆瓣':'douban',
           '小红书':'xhs','抖音':'douyin','微信':'wechat','雪球':'xueqiu','大众点评':'dianping'}
RECIPES = {'thread':['roots','replies'], 'sentiment':['roots','sample'],
           'video':['frames','audio'], 'finance':['filing','independent','numeric'],
           'paper':['bibliography','fulltext','corrections'], 'history':['archive','body'],
           'segmented':['dm-meta','dm-segments','dm-merge']}
FINDINGS = {'number':['table','numeric'], 'time':['archive','body'],
            'source':['body','independent'], 'sampling':['roots','sample'],
            'media':['frames','audio'], 'alternative':['independent','hypotheses']}


def fingerprint(p):
    return hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def paths(root):
    for directory in (root,root/'scripts',root/'agent_wholly_reach',root/'capabilities'):
        it = directory.iterdir() if directory == root else directory.rglob('*')
        for p in it:
            rel = p.relative_to(root)
            if p.suffix.lower() in SUFFIXES and not set(rel.parts)&EXCLUDE and p.is_file():
                yield rel.as_posix()


def load(root=ROOT):
    data = json.loads((root/'capabilities/registry.json').read_bytes())
    if data.get('schema') != 1 or data['skill'] not in ('DRL','AWR'):
        raise ValueError('invalid registry')
    return data


def audit(data, root=ROOT):
    actual = set(paths(root))
    seen = set()
    documents = {}
    errors, local = validate_policy(data), []
    for c in data['cards']:
        k = c['path']
        if k in seen: errors.append('duplicate:'+k)
        seen.add(k)
        if not all(c.get(f) for f in ('path','role','scope','purpose','trigger','verify','sha256','history')):
            errors.append('incomplete:'+k)
        if c['role'] not in ('candidate','support','diagnostic','review','internal','maintenance','manual'):
            errors.append('unknown-role:'+k)
        if bool(c['needs']) != (c['role']=='candidate'):
            errors.append('role-conflict:'+k)
        if k not in actual: continue
        path = root/k
        if path.is_symlink() or path.resolve()!=path:
            errors.append('redirected:'+k);continue
        h = fingerprint(path)
        if h != c['sha256']:
            if c['role']!='candidate' and h==c.get('local_baseline'):
                local.append(k)
            else: errors.append('changed:'+k)
        if c.get('audit'):
            link = re.fullmatch(r'([A-Za-z0-9_]+):([1-9][0-9]{0,6})', c['audit'])
            if not link:
                errors.append('invalid-audit:'+k)
                continue
            name, number = link[1], int(link[2])
            doc = root/'docs/adapter-audit/groups'/(name+'.md')
            if not doc.is_file() or doc.resolve()!=doc:
                errors.append('missing-audit:'+k)
                continue
            if name not in documents:
                documents[name] = doc.read_text(encoding='utf-8-sig').splitlines()
            lines = documents[name]
            if number > len(lines) or lines[number-1].strip() != '## '+k:
                errors.append('stale-audit:'+k)
    errors += ['unregistered:'+k for k in sorted(actual-seen)]
    errors += ['missing:'+k for k in sorted(seen-actual)]
    return {'ok':not errors,'skill':data['skill'],'current':len(actual),'registered':len(seen),
            'adapters':sum(k.startswith('scripts/adapters/') for k in actual),
            'roles':dict(Counter(c['role'] for c in data['cards'])),
            'local_exceptions':local,'errors':errors,'live_verified':False}


def expand(keys, multiple=False):
    result = []
    for key in keys:
        for n in RECIPES.get(key,[key]):
            if n not in result: result.append(n)
    if multiple and ('roots' in result or 'sample' in result) and 'merge' not in result:
        result.insert(result.index('sample') if 'sample' in result else len(result),'merge')
    if not result: raise ValueError('empty needs')
    return result


# Only edges between requested lanes apply: a separate local corpus can be analysed alone.
PARENTS = {
    'replies': ('roots',), 'merge': ('roots','replies'),
    'sample': ('roots','replies','merge'), 'dm-merge': ('dm-meta','dm-segments'),
    'numeric': ('filing','table'), 'hypotheses': ('independent',),
}


def scopes(data):
    return {'generic'} | {c['scope'] for c in data['cards']
                         if c['scope'] != '*' and (c['role'] in ('manual','candidate')
                         or c['path'].startswith('scripts/adapters/'))}


def ordered(lanes):
    by_need = {lane['need']:lane for lane in lanes}
    done = set()
    while len(done)<len(lanes):
        batch = [key for key in by_need if key not in done and set(by_need[key]['depends_on'])<=done]
        if not batch:
            raise ValueError('unresolvable workflow dependency')
        yield batch
        done.update(batch)


def next_steps(lanes, unresolved, withheld=()):
    # One review of the same input can produce several distinct outputs (e.g. audio and frames).
    tasks = {}
    for lane in lanes:
        if lane['need'] not in unresolved or lane['need'] in withheld or not lane['first']:
            continue
        if set(lane['depends_on']).intersection(unresolved):
            continue
        tasks.setdefault(lane['first'], []).append(lane['need'])
    return [{'script':path,'needs':needs} for path,needs in tasks.items()]


def discover(data, scope, need, target=''):
    """Return documentation leads, not callable tools or verified observations."""
    return [{'path':c['path'],'reason':c['trigger'],'verify':c['verify'],'history':c['history']}
            for c in data['cards'] if c['role']=='manual' and c['scope'] in (scope,'*')
            and need in c['facets'] and (not target or not c['target'] or target in c['target'])]


def validate_policy(data):
    errors=[]
    for c in data['cards']:
        path=c['path']
        for field in ('facets','target','requires','needs'):
            values=c.get(field)
            if (not isinstance(values,list) or (not values and field in ('facets','requires'))
                    or not all(isinstance(x,str) and x.strip() for x in values) or len(set(values))!=len(values)):
                errors.append('missing-contract:'+path+':'+field)
        if c['history'] not in ('not_tested','historical_only','version_changed','conflict_help_only'):
            errors.append('unknown-history:'+path)
        if c['role']=='candidate' and (type(c['priority']) is not int or c['priority']<1):
            errors.append('invalid-priority:'+path)
        if c['role']=='candidate':
            if not c['requires'] or not c['needs'] or not path.startswith('scripts/') or not path.endswith('.py'):
                errors.append('invalid-candidate:'+path)
            if c['scope'] in ('package','root','access','hosts','tools','engine','runtime','misc'):
                errors.append('invalid-scope:'+path)
        if c['history']=='conflict_help_only' and c['role']=='candidate' and c['priority']<5:
            errors.append('unverified-priority:'+path)
    return errors


def eligible(card, scope, need, have, target):
    if card['role']!='candidate' or need not in card['needs']:return None
    if card['scope'] not in (scope,'*'):return None
    if card['target'] and target and target not in card['target']:return None
    missing = sorted(set(card['requires'])-have)
    if card['target'] and not target:missing.append('object_type')
    return {'path':card['path'],'purpose':card['purpose'],'scope':card['scope'],
            'missing':missing,'objects':card['target'],'verify':card['verify'],
            'history':card['history'],'audit':card.get('audit'),'priority':card['priority']}


def plan(data, scope, keys, have=(), target='', multiple=False, finding='', gap=''):
    scope = ALIASES.get(scope.lower(),scope.lower())
    if scope not in scopes(data):
        raise ValueError('unknown platform')
    if finding and (finding not in FINDINGS or not gap.strip()):raise ValueError('finding requires --gap')
    needs=expand([*keys,*FINDINGS.get(finding,[])],multiple)
    available=set(have)
    lanes=[]
    if any(not re.fullmatch('[a-z][a-z0-9-]{0,45}',n) for n in needs):raise ValueError('invalid need')
    for need in needs:
        options=[v for c in data['cards'] if (v:=eligible(c,scope,need,available,target)) is not None]
        options.sort(key=lambda r:(bool(r['missing']),r['scope']=='*',r['priority'],r['path']))
        provided=[o for o in options if not o['missing']]
        ready=[o for o in provided if o['history'] not in ('conflict_help_only','version_changed')]
        state='candidate' if ready else ('waiting_input' if options else 'manual_gap')
        if provided and not ready:state='recheck_required'
        parents = [key for key in PARENTS.get(need,()) if key in needs]
        lanes.append({'need':need,'state':state,'depends_on':parents,'first':ready[0]['path'] if ready else None,
                      'choices':options,'review_only':discover(data,scope,need,target),'rule':'同类满足即停，剩余各项分别验收'})
    return {'skill':data['skill'],'platform':scope,'object':target,'gap_id':gap,'finding':finding,
            'order':list(ordered(lanes)),'next_steps':next_steps(lanes,set(needs)),
            'requirements':lanes,'executed':False,'accepted':False}


def check(plan, records):
    """Validate normalized observation fields, never grant workbench admission."""
    needs={r['need'] for r in plan['requirements']}
    if not isinstance(records,list):raise ValueError('array required')
    entries={}
    for r in records:
        if not isinstance(r,dict) or not isinstance(r.get('need'),str) or r['need'] not in needs or r['need'] in entries:
            raise ValueError('unknown or duplicate need')
        entries[r['need']]=r
    gaps={};partial=[]
    for lane in plan['requirements']:
        n=lane['need'];r=entries.get(n,{})
        possible={x['path'] for x in lane['choices'] if not x['missing'] and x['history'] not in ('conflict_help_only','version_changed')}
        if lane['state']!='candidate' or not possible:gaps[n]=lane['state'];continue
        if not r:gaps[n]='not_observed';continue
        if r.get('state')!='observed' or r.get('boundary'):gaps[n]='absent_or_bounded';continue
        if r.get('method') not in ('public_read','local_analysis') or r.get('script') not in possible:
            gaps[n]='no_business_receipt';continue
        if r.get('target_match') is not True or r.get('kind')!=n or not all(isinstance(r.get(k),str) and r[k].strip() for k in ('locator','scope','receipt','source','object_id')):
            gaps[n]='target_or_locator';continue
        if plan['gap_id'] and (r.get('gap_id')!=plan['gap_id'] or r.get('new_evidence') is not True):
            gaps[n]='new_evidence_needed';continue
        if n in ('roots','replies','sample','danmaku','dm-segments'):
            if type(r.get('count')) is not int or r['count']<=0:gaps[n]='empty_sample';continue
            if type(r.get('complete')) is not bool:gaps[n]='coverage_unknown';continue
            if r['complete'] and (r.get('has_more') is not False or r.get('stop_reason') not in ('exhausted','end','no_more','last_page')):
                gaps[n]='pagination_unproven';continue
            if not r['complete']:partial.append(n)
        if n=='replies' and r.get('parent_linked') is not True:gaps[n]='parent_link_missing'
        if n in ('frames','audio','captions','danmaku') and not r.get('timecode'):gaps[n]='timecode_missing'
        if n in ('frames','audio') and {'frames','audio'}<=needs and r['object_id']!=entries.get('frames' if n=='audio' else 'audio',{}).get('object_id'):gaps[n]='media_mismatch'
        if n=='sample' and (type(r.get('denominator')) is not int or r['denominator']<r['count']
                            or not all(r.get(k) for k in ('dedup_key','limitations'))):gaps[n]='sample_scope_missing'
        if n=='merge':
            refs = r.get('input_receipts')
            if (type(r.get('inputs')) is not int or r['inputs']<2 or not r.get('dedup_key')
                    or not isinstance(refs,list) or not all(isinstance(x,str) and x.strip() for x in refs)
                    or len(set(refs))!=r['inputs'] or len(refs)!=r['inputs'] or r['receipt'] in refs):
                gaps[n]='insufficient_merge_inputs'
        if n=='numeric' and not all(r.get(k) for k in ('formula','input_locators','unit')):gaps[n]='missing_calculation_basis'
        if n=='table' and not all(r.get(k) for k in ('page','column','unit')):gaps[n]='missing_table_basis'
    by_need = {lane['need']:lane for lane in plan['requirements']}
    blocked = {}
    for batch in ordered(plan['requirements']):
        for n in batch:
            parents = by_need[n]['depends_on']
            failed = [parent for parent in parents if parent in gaps]
            if failed:
                blocked[n] = failed
                gaps.setdefault(n,'upstream_gap')
                continue
            if not parents or n in gaps:
                continue
            # Link to actual input receipts; matching a filename alone does not establish lineage.
            row = entries[n]
            refs = row.get('input_receipts')
            if not isinstance(refs,list) or not all(isinstance(k,str) and k.strip() for k in refs):
                gaps[n]='input_receipts_missing'
                continue
            if any(entries[k]['receipt'] not in refs for k in parents):
                gaps[n]='upstream_receipt_mismatch'
            elif row['receipt'] in refs:
                gaps[n]='self_reference'
            elif any(entries[k]['object_id'] != row['object_id'] for k in parents):
                gaps[n]='upstream_object_mismatch'
            elif n in ('merge','sample','dm-merge') and any(k in partial for k in parents):
                if row.get('complete') is True:
                    gaps[n]='coverage_overclaim'
                else:
                    partial.append(n)
    withheld = sorted(set(gaps).intersection(entries))
    return {'format_complete':not gaps,'partial':sorted(set(partial)-gaps.keys()),'gaps':gaps,
            'blocked_by':blocked, 'review_records':withheld,
            'next_steps':next_steps(plan['requirements'],set(gaps),withheld),
            'fields_only':True,'accepted':False,'executed':False}


def explain(data, path, route):
    card=next((c for c in data['cards'] if c['path']==path),None)
    if card is None:raise ValueError('unknown registered path')
    reasons={}
    for lane in route['requirements']:
        choice=next((x for x in lane['choices'] if x['path']==path),None)
        if card['role']!='candidate':reason='role:'+card['role']
        elif lane['need'] not in card['needs']:reason='different_need'
        elif card['scope'] not in (route['platform'],'*'):reason='different_platform'
        elif choice is None:reason='different_object'
        elif choice['missing']:reason='missing:'+','.join(choice['missing'])
        elif choice['history'] in ('version_changed','conflict_help_only'):reason='recheck_required'
        elif lane['first']==path and lane['depends_on']:reason='after:'+','.join(lane['depends_on'])
        elif lane['first']==path:reason='first_candidate'
        else:reason='compatible_alternative'
        reasons[lane['need']]=reason
    return {'path':path,'role':card['role'],'trigger':card['trigger'],'verify':card['verify'],'reasons':reasons,'executed':False}


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['audit','list','show','plan','check','explain'])
    ap.add_argument('--platform',default='generic');ap.add_argument('--object',default='')
    ap.add_argument('--need',nargs='+',default=[]);ap.add_argument('--have',nargs='+',default=[])
    ap.add_argument('--multiple',action='store_true');ap.add_argument('--path');ap.add_argument('--gap',default='')
    ap.add_argument('--finding',choices=sorted(FINDINGS),default='')
    a=ap.parse_args(argv)
    try:
        data=load();report=audit(data);out=report;code=0 if report['ok'] else 2
        if report['ok'] and a.command=='list':
            out={'scopes':sorted(scopes(data)),
                 'needs':sorted({n for c in data['cards'] for n in c['needs']}),'review_facets':sorted({n for c in data['cards'] if c['role']=='manual' for n in c['facets']}),'recipes':RECIPES,'findings':FINDINGS}
        elif report['ok'] and a.command=='show':
            matches=[c for c in data['cards'] if c['path']==a.path]
            if len(matches)!=1:raise ValueError('use exact registered relative path')
            out=matches[0]
        elif report['ok'] and a.command in ('plan','check','explain'):
            out=plan(data,a.platform,a.need,a.have,a.object,a.multiple,a.finding,a.gap)
            if a.command=='explain':out=explain(data,a.path,out)
            elif a.command=='check':
                out=check(out,json.load(sys.stdin));code=0 if out['format_complete'] else 2
            elif any(x['state']!='candidate' for x in out['requirements']):code=2
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:
        out={'ok':False,'error':str(exc),'accepted':False};code=2
    print(json.dumps(out,ensure_ascii=False,indent=2));return code


if __name__=='__main__':
    for stream in (sys.stdin,sys.stdout):
        if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')
    raise SystemExit(main())
