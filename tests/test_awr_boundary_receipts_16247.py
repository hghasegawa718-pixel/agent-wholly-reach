from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.247"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_high_reply_status_union_is_hash_bound():
    u = load("nitter-thread-union-1647/nitter-timeline-union.json", "ba21d3b14f7d9f231f122857614a119516efe3176156caa5516fc19c4b1f7960")
    assert u["base_status_count"] == 5953
    assert u["new_status_count"] == 2990
    assert u["union_status_count"] == 8943
    assert len(u["timeline_receipts"]) == 8
    assert all(row["mode"] == "status" and row["post_id"] for row in u["timeline_receipts"])
    assert u["network_used"] is False and u["complete"] is False


def test_high_reply_status_receipts_are_hash_bound():
    specs = [
        ("2110913107094606330", "4abae52f1765db42377689c2e5a58966d95b2a7ba117548040f4809d77fd029d", 379, 11),
        ("2110913438293647789", "13eaebd2dbf7b113133d96735f997439fbd910dc76c0acc987a07d0c6c38ca3b", 361, 11),
        ("2065597531644743999", "55bf520a5073941dcb0d8645a41d2ec0b9d44cd050b5fe9ebc9d574ac76d393c", 384, 11),
        ("2098773920774074715", "c891a3ff7bc9dd1dd9f03529ebac24290514ae6908adc11e7bd8060b82c491a9", 381, 11),
        ("2110711574121857208", "43b63d00e38417839540b124a3fce810e277ba788dafc3e219fd0ddba3ead75c", 377, 11),
        ("2121715216597827756", "aca2870874bb32603a64cca912c2059223b5436fb2891a47383950682a8d267f", 392, 11),
        ("2114773600574279837", "0b3eba63db05eefd26e0f6dc1cb254c8baea2fa34a4fcfbb06e23274d7002c20", 336, 10),
        ("2064394146916229443", "3107e3f543dc053c46ff8d3124568a8e69432286fa9c0ab9a59835a2e3f0f13f", 388, 11),
    ]
    for post_id, digest, count, pages in specs:
        d = load(f"nitter-status-{post_id}/result.json", digest)
        assert d["unique_status_ids"] == count and d["pages_read"] == pages
        assert d["mode"] == "status" and d["selector"].get("post_id") == post_id
        assert d["stop_reason"] == "END_OF_PUBLIC_WINDOW" and d["complete"] is False
    raw = (ROOT / "scripts/research_nitter_thread_union_1646.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "8f5fece612ed5a26b537142dd37b6151f7dd7ea2674c8afd13047272227517a5"
