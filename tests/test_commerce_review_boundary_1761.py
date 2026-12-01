from pathlib import Path
import hashlib, json, subprocess, sys
ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.341" / "jd-taobao-review-boundary-1761"

def test_manifest_hashes_and_boundary():
    m = json.loads((B / "manifest.json").read_text(encoding="utf-8"))
    assert m["complete"] is False and m["boundary_confirmed"] is True
    for row in m["files"]:
        assert hashlib.sha256((B / row["path"]).read_bytes()).hexdigest() == row["sha256"]
    states = {(r["site"], r["route"]): r["classification"] for r in m["key_findings"]}
    assert states[("JD", "https://api.m.jd.com/getRateList")] == "boundary"
    assert states[("Taobao", "https://rate.tmall.com/list_detail_rate.htm")] == "boundary"

def test_adapter_prints_manifest():
    script = ROOT / "scripts" / "research_commerce_review_boundary_1761.py"
    out = subprocess.run([sys.executable, str(script), "--receipts", str(B)], check=True, capture_output=True, text=True)
    data = json.loads(out.stdout)
    assert data["complete"] is False and data["boundary_confirmed"] is True
