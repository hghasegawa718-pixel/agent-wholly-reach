"""Check the 1.6.160 Reddit six-sort GQL and union receipts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "assets/live-receipts-1.6.160/reddit-six-sort-deep2"
GQL = DIR / "reddit-gql-result.json"
UNION = DIR / "reddit-union-result.json"


def test_gql_receipt_contract():
    raw = GQL.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "e65508af460bfa18a370090ceb631be8bad0ef50182cba4cc16f53c9971e0c83"
    data = json.loads(raw)
    assert data["status"] == "ok"
    assert data["sorts"] == ["CONFIDENCE", "NEW", "TOP", "QA", "CONTROVERSIAL", "OLD"]
    assert data["pages"] == 458
    assert data["unique_comments"] == 8136
    assert data["comment_count_hint"] == 9164
    assert data["cursors_pending"] == 2511
    assert data["cookies_read"] is False
    assert data["credentials_persisted"] is False
    assert data["complete"] is False
    errors = [row for row in data["page_rows"] if row.get("error")]
    assert len(errors) == 2
    for row in errors:
        assert row.get("cursor_kind") in {"initial", "sentinel", "branch"}
        assert row.get("raw_sha256") is None


def test_union_receipt_contract():
    raw = UNION.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "e42e08628b7371ab4cad2f421a8bd1bbd2d3555dd4efc6d5c1c39a63055feb00"
    data = json.loads(raw)
    assert data["status"] == "ok"
    assert data["unique_comments"] == 9064
    assert data["comment_count_hint"] == 9165
    assert data["roots"] + data["replies"] == 9064
    assert data["complete"] is False
    assert data["credential_values_persisted"] is False
    assert len(data["sources"]) == 6
