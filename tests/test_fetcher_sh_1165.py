"""1.6.165 fetcher.sh plan-only licensed adapter."""
import hashlib, json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'assets/live-receipts-1.6.165/fetcher-sh-plan/fetcher-sh-plan.json'
def test_live_plan_receipt():
    assert hashlib.sha256(P.read_bytes()).hexdigest()=='837d3c066a75c9402c0ade35a5b1657f4b89f57a4ef54a30ab524ea5d0f8f1d8'
    d=json.loads(P.read_text('utf-8'))
    assert d['catalog']['status']==200 and d['prices']['status']==200
    assert d['probe']['status']==402 and d['probe']['payment_challenge'] is True
    assert d['probe']['payment_attempted'] is False
    assert d['key_value_persisted'] is False and d['complete'] is False
def test_offline_plan_contract(tmp_path, monkeypatch):
    sys.path.insert(0,str(ROOT/'scripts'))
    import research_fetcher_sh as m
    monkeypatch.delenv(m.KEY_ENV,raising=False)
    out=tmp_path/'plan'
    assert m.run(['--output-dir',str(out),'--endpoint','reddit_comment_replies'])==0
    d=json.loads((out/'fetcher-sh-plan.json').read_text('utf-8'))
    assert d['key_present'] is False and 'probe' not in d and 'send' not in d
    assert {'reddit','twitter','instagram','tiktok','youtube'}=={v['host'] for v in d['routes'].values()}
    assert m.build_url('reddit_post_comments',{'id':'abc'})=='https://reddit.fetcher.sh/api/post/abc/comments'
