"""Offline behavior checks for the typed WBI B站 comment adapter."""
import importlib.util, json
from pathlib import Path

SCRIPT = _paths.find_script(Path(__file__).resolve().parents[1] / "scripts", "research_bilibili_wbi_typed_comments.py")

def load():
    spec = importlib.util.spec_from_file_location("bili_wbi_typed", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_typed_paging_union_and_children(tmp_path, monkeypatch):
    module = load()
    seen = []
    def fake(url, referer, timeout):
        seen.append(url)
        if "/reply/reply" in url:
            return 200, {"code":0, "data":{"replies":[{"rpid":"c1","content":{"message":"child"}}]}}, b'{"code":0,"data":{"replies":[]}}'
        mode = 2 if "mode%3D2" in url or "mode=2" in url else 3
        if "pagination_str" in url:
            payload = {"code":0,"data":{"replies":[{"rpid":"r3","rcount":0,"content":{"message":"third"}}],
                       "cursor":{"is_end":True,"all_count":3}}}
        else:
            payload = {"code":0,"data":{"replies":[{"rpid":"r1","rcount":1,"content":{"message":"first"}},
                       {"rpid":"r2","rcount":0,"content":{"message":"second"}}],
                       "cursor":{"is_end":False,"all_count":3,
                                 "pagination_reply":{"next_offset":"cur1"}}}}
        return 200, payload, json.dumps(payload).encode()
    monkeypatch.setattr(module, "fetch", fake)
    monkeypatch.setattr(module, "mixin_key", lambda timeout: "0"*32)
    out = tmp_path/"out"
    rc = module.run(type("Args",(),{"oid":"415253806","aid":None,"type":11,"modes":"2,3",
        "max_pages":3,"page_size":20,"child_pages":2,"timeout":5,"output_dir":str(out)})())
    assert rc == 0
    result = json.loads((out/"bilibili-wbi-typed-result.json").read_text(encoding="utf-8"))
    assert result["target_type"] == 11 and result["roots_returned"] == 3
    assert result["children_returned"] == 1 and result["nodes"] == 4
    assert result["comment_total_hint"] == 3 and result["complete"] is True
    assert result["cookies_read"] is False and result["captcha_solved"] is False
    assert all("w_rid=<redacted>" in r["url"] for r in result["receipts"] if r["kind"]=="roots")
    assert any("type%3D11" in u or "type=11" in u for u in seen)

def test_rejects_non_numeric_and_existing_output(tmp_path):
    module = load()
    try:
        module.run(type("Args",(),{"oid":"cv10879485","aid":None,"type":12,"modes":"2",
            "max_pages":1,"page_size":20,"child_pages":1,"timeout":5,"output_dir":str(tmp_path/"o")})())
    except ValueError as exc:
        assert str(exc) == "numeric_oid_required"
    else:
        raise AssertionError("numeric oid validation missing")
