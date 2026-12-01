"""1.6.162 anonymous candidate boundary receipts."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'assets/live-receipts-1.6.162/anonymous-candidates-1172'
EXPECT={
 'kuaishou-amagi-result.json':'d4ab16a05aea83ae192a76bcffa9336e9e659147470fd9fa8e202044fdda034e',
 'kuaishou-tesla-tree-result.json':'bfea3cbc2ffd1c10a38113affd9ff9cbde6f2b17ae5d7b8bdc2f8043ccfa8681',
 'hf-pushshift-filter-1xtzyoo.json':'259410dc00f1ac8aaf1a893bfb1d55348bb1d7e3217b1d733b5c1c261d7325a9',
 'fetcher-sh-402-boundary.json':'5de643839e69c70bbd209753070b60a83c57261c297de1f1a6d4cf703c4a25ca',
}
def load(name):
    raw=(DIR/name).read_bytes(); assert hashlib.sha256(raw).hexdigest()==EXPECT[name]; return json.loads(raw)
def test_kuaishou_windows_are_bounded():
    a=load('kuaishou-amagi-result.json'); t=load('kuaishou-tesla-tree-result.json')
    assert (a['roots_returned'],a['children_returned'],a['nodes'],a['comment_count_hint'])==(32,17,49,51)
    assert a['next_pcursor']=='no_more' and a['complete'] is False and a['cookies_read'] is False
    assert (t['roots_returned'],t['children_returned'],t['nodes'],t['root_total_hint'])==(25,7,32,51)
    assert t['root_pagination_exhausted'] and t['child_pagination_exhausted']
def test_hf_archive_does_not_cover_recent_post():
    h=load('hf-pushshift-filter-1xtzyoo.json')
    assert h['filter']['status_code']==200 and h['filter']['num_rows_total']==0 and h['filter']['returned_rows']==0
    assert h['archive']['parquet_files']==50 and h['archive']['last'][-1].endswith('2016-02.parquet')
    assert h['constraints']['no_cookies_or_tokens'] is True
def test_fetcher_sh_is_paid_licensed_route():
    f=load('fetcher-sh-402-boundary.json')
    assert f['probe']['status_code']==402 and f['probe']['payment_challenge_header_present'] is True
    assert {'instagram','reddit','twitter','tiktok','youtube'} <= {h[1] for h in f['hosts']}
    assert 'No payment was attempted' in f['conclusion']
