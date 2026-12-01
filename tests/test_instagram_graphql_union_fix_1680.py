from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (ROOT / "assets/live-receipts-1.6.280/ig-union-dfaj-1123"
           / "instagram-union-result.json")


def test_instagram_graphql_union_receipt():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-instagram-comment-union-v1"
    assert data["status"] == "ok"
    assert data["shortcode"] == "DfajF1zvsbl"
    assert data["anon_unique"] == 2475
    assert data["igwatcher_unique"] == 302
    assert data["jina_unique"] == 8
    assert data["overlap"] == 274
    assert data["unique_nodes"] == 2503
    assert data["jina_only"] == 0
    assert data["complete"] is False
    assert data["no_login"] is True
    assert data["credential_values_persisted"] is False
