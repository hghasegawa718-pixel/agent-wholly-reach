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
BOUNDARY_FACTS = {'access-denied','login-required','captcha','rate-limited','paywall','http-401','http-403','http-429'}
FAILURE_KINDS = ('input', 'boundary', 'runtime', 'empty', 'partial')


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


def _contract_errors(card):
    path=card.get('path','<unknown>')
    errors=[]
    if card.get('role') not in ('candidate','support','diagnostic','review','internal','maintenance','manual'):
        errors.append('unknown-role:'+path);return errors
    for field in ('path','scope','purpose','trigger','verify','sha256','history'):
        if not isinstance(card.get(field),str) or not card[field].strip():errors.append('incomplete:'+path+':'+field)
    if not re.fullmatch(r'[0-9a-f]{64}',card.get('sha256','')):errors.append('invalid-sha256:'+path)
    role=card['role']
    for field in ('facets','target','requires','needs'):
        value=card.get(field)
        if (not isinstance(value,list) or (not value and field in ('facets','requires'))
                or not all(isinstance(x,str) and x.strip() for x in value)
                or len(set(value))!=len(value)):
            errors.append('missing-contract:'+path+':'+field)
    if bool(card.get('needs')) != (role=='candidate'):errors.append('role-conflict:'+path)
    if card.get('history') not in ('not_tested','historical_only','version_changed','conflict_help_only'):
        errors.append('unknown-history:'+path)
    required=('category','input_modes','outputs','dependencies','exclusive_group','exclude_facts','local_only','failure_branches')
    for field in required:
        if field not in card:errors.append('missing-contract:'+path+':'+field)
    category=card.get('category')
    if not isinstance(category,str) or not category.strip() or len(category)>64:errors.append('invalid-category:'+path)
    modes=card.get('input_modes')
    if not isinstance(modes,list) or not modes:errors.append('invalid-input-modes:'+path)
    else:
        names=[]
        for mode in modes:
            if (not isinstance(mode,dict) or not isinstance(mode.get('name'),str) or not mode['name'].strip()
                    or not isinstance(mode.get('requires'),list)
                    or not all(isinstance(x,str) and x.strip() for x in mode['requires'])
                    or len(set(mode['requires']))!=len(mode['requires'])):
                errors.append('invalid-input-mode:'+path);break
            names.append(mode['name'])
        if len(names)!=len(set(names)):errors.append('duplicate-input-mode:'+path)
    outputs=card.get('outputs')
    if (not isinstance(outputs,list) or not outputs or
            any(not isinstance(x,dict) or not all(isinstance(x.get(k),str) and x[k].strip() for k in ('kind','schema','locator')) for x in outputs)):
        errors.append('invalid-outputs:'+path)
    dependencies=card.get('dependencies')
    if (not isinstance(dependencies,dict) or set(dependencies)!={'local_scripts','optional'}
            or not isinstance(dependencies.get('local_scripts'),list)
            or not all(isinstance(x,str) and x.strip() for x in dependencies.get('local_scripts',[]))
            or not isinstance(dependencies.get('optional'),list)
            or not all(isinstance(x,str) and x.strip() for x in dependencies.get('optional',[]))):
        errors.append('invalid-dependencies:'+path)
    exclusive=card.get('exclusive_group')
    if exclusive is not None and (not isinstance(exclusive,str) or not exclusive.strip()):errors.append('invalid-exclusive-group:'+path)
    facts=card.get('exclude_facts')
    if not isinstance(facts,list) or not all(isinstance(x,str) and x.strip() for x in facts) or len(set(facts))!=len(facts):
        errors.append('invalid-exclude-facts:'+path)
    if type(card.get('local_only')) is not bool:errors.append('invalid-local-only:'+path)
    branches=card.get('failure_branches')
    if (not isinstance(branches,dict) or set(branches)!=set(FAILURE_KINDS)|{'not_applicable'}
            or not all(isinstance(v,str) and v.strip() for v in branches.values())):
        errors.append('invalid-failure-branches:'+path)
    if role=='candidate' and (type(card.get('priority')) is not int or card['priority']<1):errors.append('invalid-priority:'+path)
    if role=='candidate' and isinstance(modes,list) and modes:
        if not any(set(m.get('requires',[])) <= set(card.get('requires',[])) for m in modes if isinstance(m,dict)):
            errors.append('candidate-mode-not-backed-by-requires:'+path)
    if role!='candidate' and isinstance(modes,list) and modes:
        if len(modes)!=1 or set(modes[0].get('requires',[]))!=set(card.get('requires',[])):
            errors.append('noncandidate-mode-mismatch:'+path)
    if role=='candidate' and card.get('local_only') is True and not any(o.get('kind') in ('analysis','comparison','conversion','audit') for o in (outputs or []) if isinstance(o,dict)):
        errors.append('local-only-without-derived-output:'+path)
    if card.get('audit'):
        link=re.fullmatch(r'([A-Za-z0-9_]+):([1-9][0-9]{0,6})',card['audit'])
        if not link:errors.append('invalid-audit:'+path)
    return errors


def audit(data, root=ROOT):
    actual=set(paths(root));seen=set();documents={};errors=[];local=[]
    if not isinstance(data.get('cards'),list):return {'ok':False,'skill':data.get('skill'),'current':len(actual),'registered':0,'adapters':sum(k.startswith('scripts/adapters/') for k in actual),'roles':{},'local_exceptions':[],'errors':['invalid-cards'],'live_verified':False}
    for card in data['cards']:
        k=card.get('path') if isinstance(card,dict) else None
        errors += _contract_errors(card) if isinstance(card,dict) else ['invalid-card']
        if not isinstance(k,str) or not k:continue
        if k in seen:errors.append('duplicate:'+k)
        seen.add(k)
        if k not in actual:continue
        path=root/k
        if path.is_symlink() or path.resolve()!=path:errors.append('redirected:'+k);continue
        h=fingerprint(path)
        if h!=card.get('sha256'):
            if card.get('role')!='candidate' and h==card.get('local_baseline'):local.append(k)
            else:errors.append('changed:'+k)
        if card.get('audit'):
            m=re.fullmatch(r'([A-Za-z0-9_]+):([1-9][0-9]{0,6})',card['audit'])
            if not m:continue
            name,line=m[1],int(m[2]);doc=root/'docs/adapter-audit/groups'/(name+'.md')
            if not doc.is_file() or doc.resolve()!=doc:errors.append('missing-audit:'+k);continue
            if name not in documents:documents[name]=doc.read_text(encoding='utf-8-sig').splitlines()
            lines=documents[name]
            if line>len(lines) or lines[line-1].strip()!='## '+k:errors.append('stale-audit:'+k)
    errors += ['unregistered:'+k for k in sorted(actual-seen)]
    errors += ['missing:'+k for k in sorted(seen-actual)]
    for c in data['cards']:
        if not isinstance(c,dict) or not isinstance(c.get('path'),str):continue
        for dep in c.get('dependencies',{}).get('local_scripts',[]) if isinstance(c.get('dependencies'),dict) else []:
            if dep not in seen:errors.append('missing-dependency:'+c['path']+':'+dep)
        group=c.get('exclusive_group')
        if group:
            members=[x for x in data['cards'] if isinstance(x,dict) and x.get('exclusive_group')==group]
            if len(members)<2:errors.append('orphan-exclusive-group:'+c['path'])
    return {'ok':not errors,'skill':data['skill'],'current':len(actual),'registered':len(seen),'adapters':sum(k.startswith('scripts/adapters/') for k in actual),'roles':dict(Counter(c['role'] for c in data['cards'] if isinstance(c,dict) and c.get('role'))),'local_exceptions':local,'errors':errors,'live_verified':False}


def expand(keys,multiple=False):
    result=[]
    for key in keys:
        for need in RECIPES.get(key,[key]):
            if need not in result:result.append(need)
    if multiple and ('roots' in result or 'sample' in result) and 'merge' not in result:
        result.insert(result.index('sample') if 'sample' in result else len(result),'merge')
    if not result:raise ValueError('empty needs')
    return result


PARENTS={'replies':('roots',),'merge':('roots','replies'),'sample':('roots','replies','merge'),'dm-merge':('dm-meta','dm-segments'),'numeric':('filing','table'),'hypotheses':('independent',)}


def scopes(data):
    return {'generic'}|{c['scope'] for c in data['cards'] if c['scope']!='*' and (c['role'] in ('manual','candidate') or c['path'].startswith('scripts/adapters/'))}


def ordered(lanes):
    by_need={x['need']:x for x in lanes};done=set()
    while len(done)<len(lanes):
        batch=[k for k in by_need if k not in done and set(by_need[k]['depends_on'])<=done]
        if not batch:raise ValueError('unresolvable workflow dependency')
        yield batch;done.update(batch)


def next_steps(lanes,unresolved,withheld=()):
    tasks={}
    for lane in lanes:
        if lane['need'] not in unresolved or lane['need'] in withheld or not lane['first']:continue
        if set(lane['depends_on'])&unresolved:continue
        card=lane.get('_first_card') or next((x for x in lane.get('choices',[]) if x.get('path')==lane['first']),None)
        if card is None:continue
        key=(lane['first'],card.get('exclusive_group'))
        tasks.setdefault(key,[]).append(lane['need'])
    return [{'script':path,'needs':needs} for (path,_),needs in tasks.items()]


def discover(data,scope,need,target=''):
    return [{'path':c['path'],'reason':c['trigger'],'verify':c['verify'],'history':c['history']}
            for c in data['cards'] if c['role']=='manual' and c['scope'] in (scope,'*') and need in c['facets'] and (not target or not c['target'] or target in c['target'])]


def validate_policy(data):
    errors=[]
    for c in data['cards']:errors += _contract_errors(c)
    return errors


def eligible(card,scope,need,have,target):
    if card['role']!='candidate' or need not in card['needs']:return None
    if card['scope'] not in (scope,'*'):return None
    if card['target'] and target and target not in card['target']:return None
    modes=card['input_modes'];available=set(have);facts=set(card['exclude_facts']);blocked=sorted(facts&available)
    if not card['local_only']:blocked=sorted(set(blocked)|(BOUNDARY_FACTS&available))
    if card.get('local_only') is True and 'corpus' in available and need=='sample':blocked=[]
    ranked=sorted(enumerate(card['input_modes']),key=lambda item:(bool(set(item[1]['requires'])-available),len(set(item[1]['requires'])-available),item[0]))
    ranked=[mode for _,mode in ranked]
    mode=ranked[0];missing=sorted(set(mode['requires'])-available)
    if card['target'] and not target:missing.append('object_type')
    return {'path':card['path'],'purpose':card['purpose'],'scope':card['scope'],'missing':missing,'objects':card['target'],'verify':card['verify'],'history':card['history'],'audit':card.get('audit'),'priority':card['priority'],'mode':mode['name'],'input_modes':modes,'input_alternatives':[{**m,'missing':sorted(set(m['requires'])-available)} for m in ranked],'blocked_by_facts':blocked,'category':card['category'],'outputs':card['outputs'],'exclusive_group':card['exclusive_group'],'dependencies':card['dependencies'],'failure_branches':card['failure_branches']}


def plan(data,scope,keys,have=(),target='',multiple=False,finding='',gap=''):
    scope=ALIASES.get(scope.lower(),scope.lower())
    if scope not in scopes(data):raise ValueError('unknown platform')
    if finding and (finding not in FINDINGS or not gap.strip()):raise ValueError('finding requires --gap')
    needs=expand([*keys,*FINDINGS.get(finding,[])],multiple);available=set(have);lanes=[]
    if any(not re.fullmatch('[a-z][a-z0-9-]{0,45}',n) for n in needs):raise ValueError('invalid need')
    if any(not re.fullmatch('[a-z][a-z0-9-]{0,63}',x) for x in available):raise ValueError('invalid have')
    for need in needs:
        options=[x for c in data['cards'] if (x:=eligible(c,scope,need,available,target)) is not None]
        options.sort(key=lambda x:(bool(x['blocked_by_facts']),bool(x['missing']),x['scope']=='*',x['priority'],x['path']))
        provided=[x for x in options if not x['missing'] and not x['blocked_by_facts']]
        ready=[x for x in provided if x['history'] not in ('conflict_help_only','version_changed')]
        state='candidate' if ready else ('blocked_by_facts' if options and all(x['blocked_by_facts'] for x in options) else ('waiting_input' if options else 'manual_gap'))
        if provided and not ready:state='recheck_required'
        parents=[k for k in PARENTS.get(need,()) if k in needs]
        lane={'need':need,'state':state,'depends_on':parents,'first':ready[0]['path'] if ready else None,'choices':options,'review_only':[] if BOUNDARY_FACTS&available else discover(data,scope,need,target),'rule':'同一互斥组单次只运行一个；互补输出合并到同一任务；停止条件逐项验收'}
        lanes.append(lane)
    steps=next_steps(lanes,set(needs));clean=[]
    for lane in lanes:
        lane.pop('_first_card',None);clean.append(lane)
    return {'skill':data['skill'],'platform':scope,'object':target,'gap_id':gap,'finding':finding,'order':list(ordered(clean)),'next_steps':steps,'requirements':clean,'executed':False,'accepted':False}


def check(route,records):
    needs={r['need'] for r in route['requirements']}
    if not isinstance(records,list):raise ValueError('array required')
    entries={}
    for row in records:
        if not isinstance(row,dict) or not isinstance(row.get('need'),str) or row['need'] not in needs or row['need'] in entries:raise ValueError('unknown or duplicate need')
        entries[row['need']]=row
    gaps={};partial=[];review_records=[];by_need={x['need']:x for x in route['requirements']}
    for lane in route['requirements']:
        n=lane['need'];row=entries.get(n,{})
        possible={x['path'] for x in lane['choices'] if not x['missing'] and not x['blocked_by_facts'] and x['history'] not in ('conflict_help_only','version_changed')}
        if lane['state']!='candidate' or not possible:gaps[n]=lane['state'];continue
        if not row:gaps[n]='not_observed';continue
        if row.get('state')!='observed' or row.get('boundary'):
            gaps[n]='absent_or_bounded';review_records.append(n);continue
        if row.get('method') not in ('public_read','local_analysis') or row.get('script') not in possible:gaps[n]='no_business_receipt';continue
        if row.get('target_match') is not True or row.get('kind')!=n or not all(isinstance(row.get(k),str) and row[k].strip() for k in ('locator','scope','receipt','source','object_id')):gaps[n]='target_or_locator';continue
        if route['gap_id'] and (row.get('gap_id')!=route['gap_id'] or row.get('new_evidence') is not True):gaps[n]='new_evidence_needed';continue
        if n in ('roots','replies','sample','danmaku','dm-segments'):
            if type(row.get('count')) is not int or row['count']<=0:gaps[n]='empty_sample';continue
            if type(row.get('complete')) is not bool:gaps[n]='coverage_unknown';continue
            if row['complete'] and (row.get('has_more') is not False or row.get('stop_reason') not in ('exhausted','end','no_more','last_page')):gaps[n]='pagination_unproven';continue
            if not row['complete']:partial.append(n)
        if n=='replies' and row.get('parent_linked') is not True:gaps[n]='parent_link_missing'
        if n in ('frames','audio','captions','danmaku') and not row.get('timecode'):gaps[n]='timecode_missing'
        if n in ('frames','audio') and {'frames','audio'}<=needs and row['object_id']!=entries.get('frames' if n=='audio' else 'audio',{}).get('object_id'):gaps[n]='media_mismatch'
        if n=='sample' and (type(row.get('denominator')) is not int or row['denominator']<row['count'] or not all(row.get(k) for k in ('dedup_key','limitations'))):gaps[n]='sample_scope_missing'
        if n=='merge':
            refs=row.get('input_receipts')
            if (type(row.get('inputs')) is not int or row['inputs']<2 or not row.get('dedup_key') or not isinstance(refs,list) or not all(isinstance(x,str) and x.strip() for x in refs) or len(set(refs))!=row['inputs'] or len(refs)!=row['inputs'] or row['receipt'] in refs):gaps[n]='insufficient_merge_inputs'
        if n=='numeric' and not all(row.get(k) for k in ('formula','input_locators','unit')):gaps[n]='missing_calculation_basis'
        if n=='table' and not all(row.get(k) for k in ('page','column','unit')):gaps[n]='missing_table_basis'
    blocked={}
    for batch in ordered(route['requirements']):
        for need in batch:
            parents=by_need[need]['depends_on'];failed=[x for x in parents if x in gaps]
            if failed:blocked[need]=failed;gaps.setdefault(need,'upstream_gap');continue
            if not parents or need in gaps:continue
            row=entries[need];refs=row.get('input_receipts')
            if not isinstance(refs,list) or not all(isinstance(x,str) and x.strip() for x in refs):gaps[need]='input_receipts_missing';continue
            if any(entries[x]['receipt'] not in refs for x in parents):gaps[need]='upstream_receipt_mismatch'
            elif row['receipt'] in refs:gaps[need]='self_reference'
            elif any(entries[x]['object_id']!=row['object_id'] for x in parents):gaps[need]='upstream_object_mismatch'
            elif need in ('merge','sample','dm-merge') and any(x in partial for x in parents):
                if row.get('complete') is True:gaps[need]='coverage_overclaim'
                else:partial.append(need)
    withheld=sorted(set(review_records)|{k for k in gaps if k in entries})
    return {'format_complete':not gaps,'partial':sorted(set(partial)-set(gaps)),'gaps':gaps,'blocked_by':blocked,'review_records':withheld,'next_steps':next_steps(route['requirements'],set(gaps),withheld),'fields_only':True,'accepted':False,'executed':False}


def explain(data,path,route):
    card=next((c for c in data['cards'] if c['path']==path),None)
    if card is None:raise ValueError('unknown registered path')
    reasons={}
    for lane in route['requirements']:
        choice=next((x for x in lane['choices'] if x['path']==path),None)
        if card['role']!='candidate':reason='role:'+card['role']
        elif lane['need'] not in card['needs']:reason='different_need'
        elif card['scope'] not in (route['platform'],'*'):reason='different_platform'
        elif choice is None:reason='different_object'
        elif choice['blocked_by_facts']:reason='blocked:'+','.join(choice['blocked_by_facts'])
        elif choice['missing']:reason='missing:'+','.join(choice['missing'])
        elif choice['history'] in ('version_changed','conflict_help_only'):reason='recheck_required'
        elif lane['first']==path:reason='first_candidate'
        else:reason='compatible_alternative'
        reasons[lane['need']]=reason
    return {'path':path,'role':card['role'],'category':card['category'],'trigger':card['trigger'],'verify':card['verify'],'failure_branches':card['failure_branches'],'reasons':reasons,'executed':False}


def render_catalog(data):
    lines=['# 全量脚本分类与工作合同','',f"登记版本：{data['skill']}；共 {len(data['cards'])} 个逐路径合同。由 `capabilities/registry.json` 确定性生成。",'',
           '## 选型规则','',
           '- `candidate` 可规划；其他角色是审卡、诊断、父模块支持、控制器阶段或维护步骤，不是独立业务候选。',
           '- 每条记录显示输入模式、需要、输出、脚本依赖、排除事实、互斥组和失败处理；边界不能升级为“空”。',
           '- 每个 SHA-256 绑定仓内脚本字节；变更须先审代码/合同，再由 audit 报漂移并显式更新。',
           '- 计划不执行网络或脚本，执行证据须读取实际回执。','']
    grouped={}
    for c in sorted(data['cards'],key=lambda x:(x['role'],x['category'],x['path'])):grouped.setdefault(c['role'],[]).append(c)
    for role in ('candidate','manual','review','diagnostic','support','internal','maintenance'):
        lines += [f"## {role}（{len(grouped.get(role,[]))}）",'']
        for c in grouped.get(role,[]):
            target=','.join(c['target']) or '通用/未限定'
            needs=','.join(c['needs']) or '无独立业务 need'
            modes='；'.join(m['name']+'['+','.join(m['requires'])+']' for m in c['input_modes'])
            outs='；'.join(o['kind']+' '+o['schema']+' @ '+o['locator'] for o in c['outputs'])
            deps='；'.join(c['dependencies']['local_scripts']+['输入:'+x.removeprefix('input:') for x in c['dependencies']['optional']]) or '无本地脚本依赖'
            excludes=','.join(c['exclude_facts']) or '无专属排除；通用边界仍作用于联网卡'
            group=c['exclusive_group'] or '无'
            fails='；'.join(k+': '+v for k,v in c['failure_branches'].items())
            lines += [f"### `{c['path']}`",'',f"- **Category / scope / role**：`{c['category']}` / `{c['scope']}` / `{role}`；target：`{target}`。",
                      f"- **职责与触发**：{c['purpose']}；{c['trigger']}",
                      f"- **Needs / input modes**：`{needs}`；{modes}",
                      f"- **Outputs**：{outs}",f"- **Dependencies**：`{deps}`；exclusive group：`{group}`",
                      f"- **Exclude facts**：`{excludes}`；local_only：`{str(c['local_only']).lower()}",
                      f"- **Failure branches**：{fails}",f"- **验收 / history**：{c['verify']}；`{c['history']}`；SHA-256 `{c['sha256']}`。",'']
    return ('\n'.join(lines)).encode('utf-8')


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('command',choices=['audit','list','show','plan','check','explain','catalog']);ap.add_argument('--platform',default='generic');ap.add_argument('--object',default='');ap.add_argument('--need',nargs='+',default=[]);ap.add_argument('--have',nargs='+',default=[]);ap.add_argument('--multiple',action='store_true');ap.add_argument('--path');ap.add_argument('--gap',default='');ap.add_argument('--finding',choices=sorted(FINDINGS),default='');ap.add_argument('--out',default='capabilities/SCRIPT_CATALOG.md');ap.add_argument('--catalog-check',action='store_true');a=ap.parse_args(argv)
    try:
        data=load();report=audit(data);out=report;code=0 if report['ok'] else 2
        if report['ok'] and a.command=='list':out={'scopes':sorted(scopes(data)),'needs':sorted({n for c in data['cards'] for n in c['needs']}),'categories':sorted({c['category'] for c in data['cards']}),'review_facets':sorted({n for c in data['cards'] if c['role']=='manual' for n in c['facets']}),'recipes':RECIPES,'findings':FINDINGS}
        elif report['ok'] and a.command=='show':
            matches=[c for c in data['cards'] if c['path']==a.path]
            if len(matches)!=1:raise ValueError('use exact registered relative path')
            out=matches[0]
        elif report['ok'] and a.command=='catalog':
            generated=render_catalog(data)
            destination=Path(a.out)
            if not destination.is_absolute():destination=ROOT/destination
            if a.catalog_check:
                same=destination.is_file() and destination.read_bytes()==generated
                out={'ok':same,'path':str(destination),'cards':len(data['cards']),'sha256':hashlib.sha256(generated).hexdigest()}
                code=0 if same else 2
            else:
                destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(generated)
                out={'ok':True,'path':str(destination),'cards':len(data['cards']),'sha256':hashlib.sha256(generated).hexdigest()}
        elif report['ok'] and a.command in ('plan','check','explain'):
            out=plan(data,a.platform,a.need,a.have,a.object,a.multiple,a.finding,a.gap)
            if a.command=='explain':out=explain(data,a.path,out)
            elif a.command=='check':out=check(out,json.load(sys.stdin));code=0 if out['format_complete'] else 2
            elif any(x['state']!='candidate' for x in out['requirements']):code=2
    except (ValueError,KeyError,TypeError,OSError,AttributeError) as exc:out={'ok':False,'error':str(exc),'accepted':False};code=2
    print(json.dumps(out,ensure_ascii=False,indent=2));return code


if __name__=='__main__':sys.exit(main())
