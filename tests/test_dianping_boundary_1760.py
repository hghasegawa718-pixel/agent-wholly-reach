"""Fresh anonymous boundary receipts for Dianping/Meituan reviews."""
from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.340" / "dianping-review-boundary-1760"


def test_manifest_and_boundary():
    raw = (B / "manifest.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "11c4de5829702726ea25f82d92e90da3a46ed58cea0a57af31c613edf26b3a96"
    m = json.loads(raw)
    assert m["complete"] is False and m["boundary_confirmed"] is True
    assert m["no_login_no_cookie"] is True and m["challenge_solved"] is False
    assert m["identity_rotated"] is False and m["paid_call_made"] is False
    for rel, meta in m["files"].items():
        p = B / rel
        assert p.is_file() and p.stat().st_size == meta["bytes"], rel
        assert hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"], rel


def test_boundary_status_and_body_code():
    d = json.loads((B / "recheck" / "boundary.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-dianping-review-boundary-v2"
    assert d["boundary_confirmed"] is True and d["complete"] is False
    rows = {r["name"]: r for r in d["rows"]}
    for name in ("ajax_search_page_review", "ajax_shop_dynamic_all_review", "ajax_bizrev_reviewlist"):
        assert rows[name]["status"] == 404
    assert rows["mapi_outside_shop_reviewlist"]["status"] == 403
    assert rows["mapi_shop_reviews"]["body_code"] == 50001
    assert rows["m_review_all"]["status"] == 200
    assert rows["m_review_all"]["body_code"] == 406
    assert rows["m_review_all"]["verify_marker"] is True
    assert rows["jina_m_review_all"]["verify_marker"] is True
    assert d["cookies_read"] is False and d["automatic_retries"] == 0


def test_survey_confirms_session_gate():
    skill = (B / "survey" / "skill.md").read_text(encoding="utf-8", errors="replace")
    endpoints = (B / "survey" / "dianping-endpoints.md").read_text(encoding="utf-8", errors="replace")
    harvest = (B / "survey" / "harvest.mjs").read_text(encoding="utf-8", errors="replace")
    assert "logged-in" in skill.lower()
    assert "shopuuidencrypt" in endpoints
    assert "login" in harvest.lower() and "review-list-scroll" in harvest


def test_recheck_script_guardrails():
    src = (ROOT / "scripts" / "research_dianping_boundary_recheck.py").read_text(encoding="utf-8")
    assert "trust_env = False" in src
    assert "cookies_read" in src and "challenge_solved" in src
    assert "body_code" in src and "verify_marker" in src
    assert "mapi/review/outsideshopreviewlist.bin" in src
    assert "automatic_retries" in src
