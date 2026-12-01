from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "assets" / "live-receipts-1.6.202" / "nitter-expand-orgs2" / "nitter-search-rss-result.json"
B = ROOT / "assets" / "live-receipts-1.6.202" / "nitter-expand-brands" / "nitter-search-rss-result.json"
U = ROOT / "assets" / "live-receipts-1.6.202" / "union-1202-final" / "nitter-rss-union.json"


def test_mie_foundation_windows():
    a = json.loads(A.read_text(encoding="utf-8"))
    b = json.loads(B.read_text(encoding="utf-8"))
    assert a["instance"] == b["instance"] == "nitter.mie.foundation"
    assert a["unique_status_count"] == 106 and b["unique_status_count"] == 173
    assert a["complete"] is False and b["complete"] is False
    assert hashlib.sha256(A.read_bytes()).hexdigest() == "aa7d6590b229def2b2e3049f7d1e6dcafea50131c92e7f2ade8843158a98ed4c"
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "b8e154508142ccdc0dc4bef7692f0427f79e1ca6251ef55aaa4ecb551bc62e43"


def test_union_reaches_seven_fourteen():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["union_status_count"] == 714
    assert [row["new_status_count"] for row in u["receipts"]] == [58, 20, 20, 40, 58, 20, 170, 146, 27, 106, 49]
    assert u["complete"] is False and u["network_used"] is False
    assert len({row["id"] for row in u["statuses"]}) == 714
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "836b749c797429d857002197bb77b249579ae9f93c773b28f8378c81aa5ab8da"
    text = (ROOT / "references" / "x-search-rss-714-1.6.202.md").read_text(encoding="utf-8")
    assert "714" in text and "complete=false" in text
