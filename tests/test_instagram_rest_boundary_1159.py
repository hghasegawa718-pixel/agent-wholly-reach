"""Check the 1.6.159 Instagram anonymous REST boundary receipt."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "assets/anonymous-boundaries-1.6.159"
INDEX = DIR / "boundary-index.json"
RECEIPT = DIR / "instagram-rest-comment-boundary.json"


def test_index_contract():
    raw = INDEX.read_bytes()
    index = json.loads(raw)
    assert index["schema"] == "anonymous-boundary-index-v1"
    assert index["version"] == "1.6.159"
    assert index["complete"] is False
    row = index["files"][0]
    assert row["name"] == "instagram-rest-comment-boundary.json"
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == row["sha256"]
    assert RECEIPT.stat().st_size == row["bytes"]


def test_receipt_records_statuses_without_raw_body():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "instagram-rest-comment-boundary-v1"
    assert len(data["probes"]) == 5
    assert data["raw_response_packaged"] is False
    assert data["complete"] is False
    assert data["conditions"]["no_login"] is True
    assert data["conditions"]["no_user_cookie_import"] is True
    assert data["conditions"]["no_captcha_bypass"] is True
