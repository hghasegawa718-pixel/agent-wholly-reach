from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.261"

def sha(raw): return hashlib.sha256(raw).hexdigest()

def test_awr_wechat_index_body_1661_receipt():
    raw = (B / "wechat-index-body-1661" / "wechat-index-body-result.json").read_bytes()
    assert sha(raw) == "21205a55f347bdca4b864ba4b8a232874726ab2524887bd6babd60b240a9ce5f"
    d = json.loads(raw)
    assert d["status"] == "ok" and d["resolved_articles"] == 10
    assert d["articles_with_body"] == 8 and d["complete"] is False

def test_awr_wechat_comment_boundary_1661_receipt():
    raw = (B / "wechat-comment-boundary-1661" / "comment-variants-result.json").read_bytes()
    assert sha(raw) == "7a14a9929e921a36db48d2183bb0667999661d1cd4327c483448507587711995"
    d = json.loads(raw)
    assert d["all_no_session"] is True and d["all_same_digest"] is True
    assert d["paid_calls"] == 0 and d["complete"] is False
