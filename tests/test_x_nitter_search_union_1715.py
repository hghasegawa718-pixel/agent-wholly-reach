"""1.6.315 multi-mirror X search union receipts and dedupe rules."""
from pathlib import Path
import hashlib, json
import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.315"


def load(rel: str, digest: str) -> dict:
    path = BASE / rel
    if not path.is_file():
        pytest.skip(f"live receipt excluded in slim package: {rel}")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, rel
    return json.loads(path.read_text(encoding="utf-8"))


def _a() -> dict:
    return load("x-nitter-search-union-a/x-nitter-search-union-result.json",
                "09fdf3cbf3523bebd4edf21d2ffc1b26bfaf9ecb2e79b8a3fd0d0ee89a1bf219")


def _b() -> dict:
    return load("x-nitter-search-union-b/x-nitter-search-union-result.json",
                "3cd3393060587df3de9b6329d536515c0f514f502623f799f0484f844f35a64c")


def test_first_query_set_shows_mirror_duplication():
    A = _a()
    assert A["schema"] == "research-x-nitter-search-union-v1"
    assert len(A["selected_instances"]) == 4
    assert all(row["unique_status_count"] == 52 for row in A["per_instance"])
    assert A["per_instance"][0]["new_to_union"] == 52
    assert all(row["new_to_union"] == 0 for row in A["per_instance"][1:])
    assert A["unique_status_count"] == 52


def test_second_query_set_shows_small_real_increment():
    B = _b()
    assert B["unique_status_count"] == 77
    assert all(row["unique_status_count"] == 74 for row in B["per_instance"])
    assert B["per_instance"][2]["new_to_union"] == 3
    seen_counts = [len(row.get("seen_in") or []) for row in B["statuses"]]
    assert seen_counts.count(1) == 3 and seen_counts.count(3) == 3


def test_union_never_fabricates_coverage():
    for doc in (_a(), _b()):
        assert doc["complete"] is False
        assert doc["authentication"] == "none"
        assert doc["cookies_read"] is False
        assert doc["browser_profile_read"] is False
        assert doc["automatic_retries"] == 0
        assert len(doc["unique_status_ids"]) == doc["unique_status_count"]
        assert len({row["id"] for row in doc["statuses"]}) == doc["unique_status_count"]
        assert doc["receipts"]["readiness"]["sha256"]


def test_adapter_source_contains_no_credential_reading():
    source = (ROOT / "scripts/research_x_nitter_search_union.py").read_text(encoding="utf-8")
    assert "research_nitter_readiness" in source and "research_nitter_search_rss_1180" in source
    for forbidden in ("cookie_jar", "storage_state", "--user-data-dir", '"browser_profile_read": True', '"cookies_read": True'):
        assert forbidden not in source

