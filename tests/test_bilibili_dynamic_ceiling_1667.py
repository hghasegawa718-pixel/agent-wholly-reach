"""Checks for the reproducible B站 dynamic anonymous-ceiling probe."""
from pathlib import Path
import base64, hashlib, importlib.util, json
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts'/'research_bilibili_dynamic_ceiling.py'
spec=importlib.util.spec_from_file_location('bili_ceiling',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_varint_and_proto_roundtrip():
    for value in (0,1,127,128,107,2043,100000):
        assert mod.read_varint(mod.varint(value)+b'x',0)==(value,len(mod.varint(value)))
    fields=[(1,1),(3,b'abc'),(4,mod.varint(108))]
    assert mod.parse_fields(mod.encode_fields(fields))==fields

def test_mutated_cursor_changes_only_page_field():
    original=mod.encode_fields([(1,1),(3,b'known-ids'),(4,mod.varint(107))])
    encoded=mod.mutated_cursor(base64.b64encode(original).decode('ascii'),108)
    parsed=mod.parse_fields(base64.b64decode(encoded))
    assert parsed[:2]==[(1,1),(3,b'known-ids')]
    assert parsed[-1]==(4,mod.varint(108))

def test_ids_of_includes_pinned_and_hot_rows():
    data={'replies':[{'rpid':1}],'top':[{'rpid':2}],'top_replies':[{'rpid':3}],
          'hots':[{'rpid':4},{'rpid':1}]}
    assert mod.ids_of(data)=={'1','2','3','4'}

def test_bundled_ceiling_receipt():
    raw=(ROOT/'assets'/'live-receipts-1.6.267'/'bilibili-dynamic-ceiling'
         /'dynamic-ceiling-result.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='c2ceb8e409706bdd191602e1ec5f75c1cf2973626ea25cbed648aa526f5a7b3b'
    result=json.loads(raw)
    assert result['schema']=='research-bilibili-dynamic-ceiling-v1'
    assert result['walk']['unique_id_count']==1783
    assert result['walk']['pages_read']==107
    assert result['walk']['stop_reason']=='no_next_offset'
    assert len(result['first_page_probes'])==12
    assert result['mutated_cursor']['server_next']==2
    assert result['complete'] is False
    assert result['cookies_read'] is False and result['tokens_read'] is False
    assert result['browser_profile_read'] is False and result['automatic_retries']==0
