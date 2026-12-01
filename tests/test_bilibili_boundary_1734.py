from pathlib import Path
import hashlib,json,importlib.util
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"assets/live-receipts-1.6.333/bilibili-anonymous-comment-boundary-1734"
A=ROOT/"scripts/research_bilibili_anonymous_comment_boundary.py"

def test_bilibili_boundary_logic():
    spec=importlib.util.spec_from_file_location("bili_boundary",A)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    modes={0:{"a"},1:{"a"},2:{"a"},3:{"a"}}
    flags={"folder_true":0,"invisible":0,"folded":0,"nonzero_state":0}
    ok=m.boundary_check(3,{"a":1},{"b"},modes,{"b"},set(),flags)
    assert ok["boundary_confirmed"] is True and ok["complete"] is False
    assert ok["enumerable_nodes"]==2 and ok["missing_vs_hint"]==1
    modes[1]={"c"}
    assert m.boundary_check(3,{"a":1},{"b"},modes,{"b"},set(),flags)["boundary_confirmed"] is False

def test_bilibili_live_boundary_receipt():
    man=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert man["cookies_read"] is False and man["captcha_solved"] is False
    for n,meta in man["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    b=json.loads((R/"boundary.json").read_text(encoding="utf-8"))
    assert b["aid"]=="117629809328977" and b["public_hint"]==434
    assert b["enumerable_nodes"]==426 and b["missing_vs_hint"]==8
    assert b["all_root_sorts_identical"] is True and b["legacy_only_ids"]==[]
    assert b["boundary_confirmed"] is True and b["complete"] is False
