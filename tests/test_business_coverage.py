import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]


def call(run,*args):
    env={k:v for k,v in os.environ.items() if k.upper() in ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP','COMSPEC','SYSTEMDRIVE','PROCESSOR_ARCHITECTURE','PROCESSOR_ARCHITEW6432')}
    env.update(HOME=str(run),USERPROFILE=str(run),APPDATA=str(run),LOCALAPPDATA=str(run),PYTHONUTF8='1',AWR_BYPASS='0',AWR_NO_ESCALATE='1',AWR_NO_SIGN_REPLAY='1')
    env['AWR_PREFLIGHT_SELFTEST']='1'
    result=subprocess.run([sys.executable,'-B',str(ROOT/'awr.py'),'analyze',*map(str,args)],cwd=run,capture_output=True,env=env,timeout=40)
    doc=json.loads(result.stdout)
    assert result.returncode==(0 if doc['ok'] else 2),result.stderr
    assert doc['accepted'] is False
    return doc


def test_run_and_recheck(tmp_path):
    path=tmp_path/'sample.jsonl'
    path.write_bytes(''.join(json.dumps({'text':'sample '+str(i),'id':i})+'\n' for i in [1,2,2,3]).encode())
    job=call(tmp_path,path,'--out',tmp_path,'--require-evidence','sample')
    assert job['ok'] and job['result_count']==3 and job['complete'] is False
    assert job['execution']['exit_code']==0 and job['coverage']['partial']==['sample']
    rp=Path(job['receipt']);stored=json.loads(rp.read_bytes());fingerprint=job['receipt_sha256']
    assert stored['raw_rows']==4 and stored['unique_comments']==3
    assert stored['input_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
    args=[rp,'--verify-receipt-sha256',fingerprint]
    assert call(tmp_path,*args)['ok']
    for name in ('comments.jsonl','analytics.json','stratified-sample.jsonl','receipt.json'):
        item=rp.parent/name;old=item.read_bytes();item.write_bytes(old+b' ')
        assert call(tmp_path,*args)['error']['code']==('RECEIPT_CHANGED' if item==rp else 'ARTIFACT_CHANGED')
        item.write_bytes(old)
    gap=call(tmp_path,path,'--out',tmp_path,'--require-evidence','sample','captions')
    assert gap['receipt']!=str(rp) and gap['gaps']=={'captions':'manual_gap'} and not gap['ok']
    assert call(tmp_path,*args)['ok']


@pytest.mark.parametrize('line,code',[('', 'EMPTY_CORPUS'),('{"num":1}','NON_COMMENT_ROW'),('not-json','LOCAL_EVIDENCE_INVALID'),('{"kind":"article","id":1,"text":"news"}','NON_COMMENT_ROW'),('{"text":"sample"}','COMMENT_ID_REQUIRED'),('{"id":1,"text":"a"}\n{"id":1,"text":"b"}','CONFLICTING_COMMENT_ID')])
def test_invalid_input(tmp_path,line,code):
    path=tmp_path/'bad.jsonl';path.write_bytes(line.encode())
    result=call(tmp_path,path,'--out',tmp_path,'--require-evidence','sample')
    assert not result['ok'] and result['error']['code']==code
    assert 'receipt' not in result
