from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets" / "live-receipts-1.6.204" / "piped-instance-probe-1204" / "piped-instance-probe-result.json"


def test_piped_instance_boundary_receipt():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert len(d["hosts"]) == 11
    assert d["usable_hosts"] == ["api.piped.private.coffee", "pipedapi.ducks.party"]
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["tokens_read"] is False
    assert all(row["raw_body_saved"] is False for row in d["hosts"])
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "34a8a0c955fca706211843ceb96c727b952f61066500a68619f7cf768e492616"
    text = (ROOT / "references" / "piped-instance-boundary-1.6.204.md").read_text(encoding="utf-8")
    assert "raw_body_saved=false" in text and "complete=false" in text
