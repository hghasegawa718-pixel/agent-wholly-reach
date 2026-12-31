"""Evidence-bound local JSONL analysis. No retrieval, credentials or provider fallback."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from capabilities import plan as planner

SCRIPT = 'scripts/engine/research_comment_analytics.py'
LIMIT = 16 * 1024 * 1024

def digest(b):
    return hashlib.sha256(b).hexdigest()

def bounded(p):
    with p.open('rb') as stream:
        data = stream.read(LIMIT+1)
    if len(data)>LIMIT: raise ValueError('FILE_LIMIT')
    return data

def require(ok, message):
    if not ok: raise ValueError(message)

def analyze(target, out, needs, timeout):
    result = {'schema':'awr-analyze-coverage-v1','ok':False,'accepted':False,'scope':'local-corpus-only','complete':False}
    try:
        root = Path(__file__).resolve().parents[1]
        data = planner.load(root)
        require(planner.audit(data,root)['ok'],'REGISTRY_DRIFT')
        route = planner.plan(data,'generic',needs,['corpus'])
        result['requested'] = [x['need'] for x in route['requirements']]
        result['gaps'] = {n:'not_observed' for n in result['requested']}
        step = next((x for x in route['next_steps'] if x['script']==SCRIPT and 'sample' in x['needs']),None)
        require(step is not None,'NO_LOCAL_SAMPLE_STEP')
        require('://' not in target and Path(target).suffix.lower()=='.jsonl','LOCAL_JSONL_REQUIRED')
        raw = bounded(Path(target)); rows=[]; unique=set(); texts={}
        for line in raw.decode('utf-8-sig').splitlines():
            if not line.strip(): continue
            row=json.loads(line)
            require(isinstance(row,dict),'NON_COMMENT_ROW')
            txt=row.get('text',row.get('content'))
            require(isinstance(txt,str) and txt.strip() and row.get('kind') in (None,'comment','root_comment','reply'),'NON_COMMENT_ROW')
            rid=row.get('id'); require(type(rid) in (str,int) and str(rid).strip(),'COMMENT_ID_REQUIRED')
            platform=row.get('platform') or 'unknown';require(isinstance(platform,str),'INVALID_PLATFORM')
            key=(platform.strip().lower(),str(rid).strip())
            require(key not in texts or texts[key]==txt.strip(),'CONFLICTING_COMMENT_ID')
            texts[key]=txt.strip();unique.add(key); rows.append(row)
        require(rows,'EMPTY_CORPUS')
        base=Path(out).expanduser().resolve() if out else Path(tempfile.gettempdir());base.mkdir(parents=True,exist_ok=True)
        run=Path(tempfile.mkdtemp(prefix='awr-evidence-',dir=base));inp=run/'comments.jsonl';inp.write_bytes(raw)
        # The registered engine gets only a local copy. Never dispatch a script path from input.
        engine=root/SCRIPT;card=next(c for c in data['cards'] if c['path']==SCRIPT)
        require(planner.fingerprint(engine)==card['sha256'],'ENGINE_CHANGED')
        env={k:v for k,v in os.environ.items() if k.upper() in ('PATH','SYSTEMROOT','WINDIR','TMP','TEMP','SYSTEMDRIVE')}
        env.update(HOME=str(run),USERPROFILE=str(run),PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
        proc=subprocess.run([sys.executable,'-I','-B',str(engine),'--input',str(inp),'--output-dir',str(run)],env=env,cwd=run,capture_output=True,timeout=min(120,max(1,timeout)))
        result['execution']={'script':SCRIPT,'exit_code':proc.returncode,'input_sha256':digest(raw),'engine_sha256_lf':card['sha256']}
        require(proc.returncode==0,'ENGINE_FAILED'); require(inp.read_bytes()==raw and planner.fingerprint(engine)==card['sha256'],'INPUT_OR_ENGINE_CHANGED')
        files={k:bounded(run/k) for k in ('analytics.json','stratified-sample.jsonl')};analysis=json.loads(files['analytics.json']);m=analysis['corpus_metrics']
        require(analysis['schema']=='drl-comment-analytics-v1' and analysis['input_hashes']=={str(inp):digest(raw)},'INPUT_BINDING_MISMATCH')
        require((m['total_raw_records'],m['total_unique_comments'],m['malformed_lines'],m['duplicate_records_removed'])==(len(rows),len(unique),0,len(rows)-len(unique)),'COUNT_MISMATCH')
        sampled=[json.loads(line) for line in files['stratified-sample.jsonl'].splitlines() if line.strip()];keys={(r['platform'],str(r['id'])) for r in sampled}
        require(0<len(sampled)==len(keys)==analysis['stratified_sample']['exported_count'] and keys<=unique,'SAMPLE_MISMATCH')
        require(all(texts[(r['platform'],str(r['id']))]==r['text'] for r in sampled),'SAMPLE_CONTENT_MISMATCH')
        receipt={'schema':'awr-local-analysis-receipt-v1','script':SCRIPT,'engine_sha256_lf':card['sha256'],'input_sha256':digest(raw),'raw_rows':len(rows),'unique_comments':len(unique),'exported_sample':len(sampled),'artifacts':{k:digest(v) for k,v in files.items()},'complete':False}
        rp=run/'receipt.json';rp.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8'); observation={'need':'sample','kind':'sample','state':'observed','scope':'local file only','method':'local_analysis','script':SCRIPT,'object_id':digest(raw),'target_match':True,'source':'comments.jsonl','locator':'analytics.json#/corpus_metrics','receipt':digest(rp.read_bytes()),'count':len(unique),'denominator':len(rows),'dedup_key':'platform + comment id','limitations':'local corpus only; no platform coverage or completeness claim','complete':False}
        coverage=planner.check(route,[observation]);result.update(ok=coverage['format_complete'],result_count=len(unique),gaps=coverage['gaps'],coverage=coverage,receipt=str(rp),receipt_sha256=observation['receipt'],output_dir=str(run))
        if not result['ok']:result['error']={'code':'UNCOVERED_REQUIREMENTS'}
    except (OSError,ValueError,TypeError,KeyError,StopIteration,AttributeError,subprocess.TimeoutExpired) as exc:
        result['error']={'code':str(exc) if type(exc) is ValueError and str(exc).isupper() else 'LOCAL_EVIDENCE_INVALID'}
    return result


def verify(target, expected):
    """Compare against a separately retained receipt digest, never against a self-asserted flag."""
    result={'schema':'awr-recheck-v1','ok':False,'accepted':False,'scope':'local-integrity-only'}
    try:
        rp=Path(target)
        require(rp.name=='receipt.json' and not rp.is_symlink() and rp.is_file(),'LOCAL_RECEIPT_REQUIRED')
        raw=bounded(rp);require(digest(raw)==expected,'RECEIPT_CHANGED')
        row=json.loads(raw);root=Path(__file__).resolve().parents[1]
        require(row['schema']=='awr-local-analysis-receipt-v1' and row['script']==SCRIPT,'INVALID_RECEIPT')
        require(planner.fingerprint(root/SCRIPT)==row['engine_sha256_lf'],'ENGINE_CHANGED')
        require(set(row['artifacts'])=={'analytics.json','stratified-sample.jsonl'},'ARTIFACT_SET_INVALID')
        for name,sha in {'comments.jsonl':row['input_sha256'],**row['artifacts']}.items():
            f=rp.parent/name
            require(f.is_file() and not f.is_symlink() and digest(bounded(f))==sha,'ARTIFACT_CHANGED')
        result.update(ok=True,receipt_sha256=expected,checked_files=3)
    except (OSError,TypeError,ValueError,KeyError,AttributeError) as exc:
        result['error']={'code':str(exc) if type(exc) is ValueError and str(exc).isupper() else 'LOCAL_EVIDENCE_INVALID'}
    return result
