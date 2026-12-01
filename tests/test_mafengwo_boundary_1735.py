from pathlib import Path
import hashlib,json,importlib.util
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"assets/live-receipts-1.6.334/mafengwo-anonymous-boundary-1735"
A=ROOT/"scripts/research_mafengwo_anonymous_boundary.py"

def test_mafengwo_boundary_logic():
    spec=importlib.util.spec_from_file_location("mf_boundary",A)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    dual={"pages":[{"type":0,"page":1,"page_count_hint":5,"sha256":"a"},
                   {"type":0,"page":5,"sha256":"b"},{"type":0,"page":6,"sha256":"b"},
                   {"type":1,"page":1,"page_count_hint":5,"sha256":"c"},
                   {"type":1,"page":5,"sha256":"d"},{"type":1,"page":6,"sha256":"d"}],
          "hinted_total":100,"unique_reviews":10}
    probe={"summary":[{"new":0},{"new":0}],"new_ids":[]}
    media={"media_type":"image","image":{"bytes":10},"visual_review":{"images":[{"file":"x"}]}}
    ok=m.boundary_check(dual,probe,media)
    assert ok["boundary_confirmed"] is True and ok["complete"] is False
    dual["pages"][2]["sha256"]="x"
    assert m.boundary_check(dual,probe,media)["boundary_confirmed"] is False

def test_mafengwo_live_boundary_receipt():
    man=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert man["cookies_read"] is False
    for n,meta in man["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    b=json.loads((R/"boundary.json").read_text(encoding="utf-8"))
    assert b["poi_id"]=="3474" and b["hinted_total"]==11978
    assert b["unique_reviews"]==150 and b["probe_new_ids"]==0
    assert b["boundary_confirmed"] is True and b["complete"] is False
    media=json.loads((R/"media-result.json").read_text(encoding="utf-8"))
    assert media["media_type"]=="image" and media["image"]["bytes"]>0
