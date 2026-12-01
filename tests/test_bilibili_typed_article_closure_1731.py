from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parents[1]/"assets/live-receipts-1.6.330/bilibili-typed-article-closure"

def test_typed_article_closure():
    m=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    for n,meta in m["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    c=json.loads((R/"closure.json").read_text(encoding="utf-8"))
    assert c["oid"]=="10879485" and c["target_type"]==12
    assert c["public_hint"]==4==c["nodes"]
    assert c["clean_receipts"]==2 and c["complete"] is True
