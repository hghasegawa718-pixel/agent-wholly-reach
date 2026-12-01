from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/live-receipts-1.6.312/tumblr-reply-ceiling/tumblr-reply-ceiling-result.json"


def test_tumblr_reply_ceiling():
    d = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == "0ba3de5fc48f32f4e15a2f012b9892ce90289cb236aa9231facbb8c50abc2eda"
    assert d["reblog_expansion"]["verified"] is False
    assert d["reblog_expansion"]["unique_first_reply_texts"] == 1
    assert d["extra_params"]["offset_240"].startswith("ignored")
    assert d["ceiling"]["anonymously_readable_replies"] == 240
    assert d["ceiling"]["site_hint_replies"] == 281
    assert d["complete"] is False
