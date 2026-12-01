from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/research_bilibili_anonymous_route_boundary_1683.py"
RECEIPT = ROOT / "assets/live-receipts-1.6.283/bilibili-anonymous-route-boundary/bilibili-anonymous-route-boundary-result.json"


def test_adapter_and_receipt_exist():
    assert SCRIPT.is_file() and RECEIPT.is_file()


def test_live_receipt_records_anonymous_route_boundary():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert data["schema"] == "research-bilibili-anonymous-route-boundary-v1"
    assert data["oid"] == 411665573
    assert data["hint"] == 2125
    assert data["max_anonymous_roots"] == 1782
    assert data["hint_minus_roots"] == 343
    assert data["complete"] is False
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["challenge_solved"] is False
    assert data["identity_rotated"] is False
    assert data["automatic_retries"] == 0
    assert len(data["walks"]) == 2
    mode0, mode3 = data["walks"]
    assert mode0["unique_roots"] == mode3["unique_roots"] == 1782
    assert mode0["sum_rcount"] == mode3["sum_rcount"] == 1
    assert mode0["root_plus_child_hint"] == 1783
    assert mode3["all_count"] == mode0["all_count"] == 2125
    assert mode0["receipt"]["sha256"]
    assert mode3["receipt"]["sha256"]
    variants = data["variants"]
    assert set(variants) >= {
        "next0", "next2", "next71", "next72", "next100",
        "pagination_direction2", "pagination_seek",
        "wbi_child", "plain_child",
    }
    assert variants["next72"]["summary"]["replies"] == 0
    assert variants["next100"]["summary"]["replies"] == 0
    assert variants["wbi_child"]["summary"]["http_status"] == 404
    assert variants["plain_child"]["summary"]["api_code"] == 0
    assert variants["plain_child"]["summary"]["replies"] == 1


def test_receipt_sha256_matches_bytes():
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == (
        "531e0bf64ceb88e966e05720b85b65b2f113ff6a17632ffe6be549195b6de19e"
    )