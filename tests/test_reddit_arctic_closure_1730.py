from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=_paths.find_script(ROOT, "scripts/research_reddit_arctic_window.py")
R=ROOT/"assets/live-receipts-1.6.329/reddit-arctic-closure"

def test_arctic_closure_contract():
    text=SCRIPT.read_text(encoding="utf-8")
    assert "anonymous Arctic Shift time-window union reaches or exceeds the public num_comments hint" in text
    assert "stops.values()" in text

def test_arctic_closure_receipt():
    man=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert man["cookies_read"] is False and man["challenge_solved"] is False
    for name,meta in man["files"].items():
        assert hashlib.sha256((R/name).read_bytes()).hexdigest()==meta["sha256"]
    c=json.loads((R/"closure.json").read_text(encoding="utf-8"))
    assert c["post_id"]=="1khbx7l"
    assert c["public_hint"]==40 and c["union_unique"]==42
    assert c["stop_reasons"]=={"asc":"stagnant","desc":"stagnant"}
    assert c["clean_pages"]==c["page_count"]==6
    assert c["complete"] is True
