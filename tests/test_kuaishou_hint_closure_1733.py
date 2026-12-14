from pathlib import Path
import hashlib,json,importlib.util
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"assets/live-receipts-1.6.332/kuaishou-comment-closure-1733"
ADAPTER=_paths.find_script(ROOT, "scripts/research_kuaishou_comment_closure.py")

def test_kuaishou_hint_closure_logic():
    spec=importlib.util.spec_from_file_location("ks_closure",ADAPTER)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    feed={"photoId":"p","commentCount":3,"pcursor":"no_more","rootComments":[{"comment_id":"a"},{"comment_id":"a"}],
          "subCommentsMap":{"a":{"subComments":[{"comment_id":"b"}]}}}
    tesla={"status":"ok","root_pagination_exhausted":True,"child_pagination_exhausted":True,
           "roots":[{"commentId":"a"}],"children":[{"commentId":"b"}]}
    media={"photo_id":"p","selected_media":{"bytes":10},"frames":1}
    c=mod.closure_check(feed,tesla,media)
    assert c["complete"] is True and c["hint_equals_rows"] is True
    assert c["duplicate_root_ids"]==["a"] and c["unique_total"]==2
    assert c["duplicate_accounting"] is True
    assert c["tesla_only_ids"]==[] and c["media_downloaded_and_read"] is True
    feed["commentCount"]=4
    assert mod.closure_check(feed,tesla,media)["complete"] is False

def test_kuaishou_live_closure_receipt():
    m=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert m["cookies_read"] is False and m["captcha_solved"] is False
    for n,meta in m["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    c=json.loads((R/"closure.json").read_text(encoding="utf-8"))
    assert c["photo_id"]=="3x939pzdn2kawvw"
    assert c["service_hint"]==51==c["root_rows"]+c["child_rows"]
    assert c["unique_total"]==49 and len(c["duplicate_root_ids"])==2
    assert c["complete"] is True
    d=json.loads((R/"kuaishou-comment-closure-result.json").read_text(encoding="utf-8"))
    assert d["checks"]["tesla_exhausted"] is True and d["checks"]["tesla_only_ids"]==[]
    assert d["checks"]["media_downloaded_and_read"] is True
    media=json.loads((ROOT/d["receipts"][0]["file"]).read_text(encoding="utf-8")) if False else None
