"""1.6.316 Reddit Arctic Shift window closes the prior 39/42 gap."""
from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.316/reddit-arctic-union/reddit-arctic-window-result.json"
PRIOR = ROOT / "assets/live-receipts-1.6.313/reddit-redlib-proxy/redlib-result.json"


def test_arctic_window_unions_to_full_observed_hint():
    raw = RECEIPT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "63a6c9e8375099a0c28e6380883c1c3d2234f64c505db09d836aca09a9a93d44"
    d = json.loads(raw)
    assert d["schema"] == "research-reddit-arctic-window-v1"
    assert d["post_id"] == "1khbx7l"
    assert d["window_rows"] == 170
    assert d["unique_window_comments"] == 42
    assert d["prior_comments"] == 39
    assert d["union_unique"] == 42
    assert d["new_ids_over_prior"] == 3
    assert d["stop_reasons"] == {"asc": "stagnant", "desc": "stagnant"}
    assert d["complete"] is False and d["cookies_read"] is False


def test_prior_redlib_rows_are_a_subset_of_union():
    prior = json.loads(PRIOR.read_text(encoding="utf-8"))
    d = json.loads(RECEIPT.read_text(encoding="utf-8"))
    prior_ids = {row["id"] for row in prior["comments"]}
    union_ids = {row["id"] for row in d["comments"]}
    assert len(prior_ids) == 39 and len(union_ids) == 42
    assert prior_ids <= union_ids
    assert len(union_ids - prior_ids) == 3


def test_stop_reason_assignment_reaches_outer_scope():
    source = (_paths.find_script(ROOT, "scripts/research_reddit_arctic_window.py")).read_text(encoding="utf-8")
    assert "nonlocal last_page_error" in source
    assert "last_page_error = error" in source
