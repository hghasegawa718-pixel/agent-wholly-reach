"""Check the 1.6.161 Reddit 150-page six-sort and union receipts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "assets/live-receipts-1.6.161/reddit-six-sort-150"
GQL = DIR / "reddit-gql-result.json"
UNION = DIR / "reddit-union-result.json"


def test_gql_receipt_contract():
    raw = GQL.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "3f3ffe925709d16df5a5577f668729c76d310c07114430e39b77c50d9be567f8"
    data = json.loads(raw)
    assert data["status"] == "ok"
    assert data["pages"] == 808
    assert data["unique_comments"] == 8650
    assert data["comment_count_hint"] == 9164
    assert data["cursors_pending"] == 2310
    assert data["complete"] is False
    assert data["cookies_read"] is False
    assert data["credentials_persisted"] is False
    errors = [row for row in data["page_rows"] if row.get("error")]
    assert len(errors) == 1
    assert errors[0].get("cursor_kind") in {"initial", "sentinel", "branch"}


def test_union_receipt_contract():
    raw = UNION.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "0159224014fb587cbf86561b971e3d489c7303aea7d64c3af1444b8a643e3d10"
    data = json.loads(raw)
    assert data["status"] == "ok"
    assert data["unique_comments"] == 9072
    assert data["comment_count_hint"] == 9165
    assert data["roots"] + data["replies"] == 9072
    assert len(data["sources"]) == 7
    assert data["complete"] is False
    assert data["credential_values_persisted"] is False
