from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.246"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_status_page_union_is_hash_bound():
    u = load("nitter-thread-union-1646/nitter-timeline-union.json", "cf831ae680c0e35bc92c4978f1c485add2f2b0d853d68f13a16d5dc994fc39d7")
    assert u["base_status_count"] == 5028
    assert u["new_status_count"] == 925
    assert u["union_status_count"] == 5953
    assert len(u["timeline_receipts"]) == 6
    assert all(row["mode"] == "status" and row["post_id"] for row in u["timeline_receipts"])
    assert u["network_used"] is False and u["complete"] is False


def test_status_page_receipts_are_hash_bound():
    specs = [
        ("spacex", "674cc9441c171a4b6c90fbf28e0f945dd1d7d5cd95f7c219604f15dc35cc5abb", 124, 4),
        ("Tesla", "766e978c9486cf8fcad0f95f8835158460c298f31dcc0d526f026c02ba93ebdc", 405, 12),
        ("huggingface", "19b67bad31a3d34323f120413f5d33df09db026c9ad8f1b0c6e782327420c557", 46, 2),
        ("NATO", "abf7e830addd66f50e35ee37394c74f23026da737e2a5e64de29bbb80f4f8491", 24, 1),
        ("CERN", "1378e968d6013eb913f7b2018bf92cabc9da0b41b9cf52a4ace09856d9b95f7e", 2, 1),
        ("AnthropicAI", "ceefa4a66819222f297c6c6b936316be595f6cd9de7430000b29c284a4563a83", 330, 12),
    ]
    for name, digest, count, pages in specs:
        d = load(f"nitter-status-{name}/result.json", digest)
        assert d["unique_status_ids"] == count and d["pages_read"] == pages
        assert d["mode"] == "status" and d["selector"].get("post_id")
        assert d["stop_reason"] == "END_OF_PUBLIC_WINDOW" and d["complete"] is False


def test_status_union_adapter_is_hash_bound():
    raw = (ROOT / "scripts/research_nitter_thread_union_1646.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "8f5fece612ed5a26b537142dd37b6151f7dd7ea2674c8afd13047272227517a5"
    prior = (ROOT / "scripts/research_nitter_timeline_union_1644.py").read_bytes()
    assert hashlib.sha256(prior).hexdigest() == "e0dce7ec44f7340cd0dc8193f7fa55156ebe0801be760c504b74891ce4678a63"
