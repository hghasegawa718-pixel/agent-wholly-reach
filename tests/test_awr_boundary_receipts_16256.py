from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.256"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_second_status_batch_union_is_hash_bound():
    u = load("nitter-thread-union-1656/nitter-timeline-union.json", "bb527ebba675cab66749f9eaec22689bcab64340a2613be749bfa3dcb1d9f5cd")
    assert u["base_status_count"] == 8943
    assert u["new_status_count"] == 3047
    assert u["union_status_count"] == 11990
    assert len(u["timeline_receipts"]) == 8
    assert all(row["mode"] == "status" and row["post_id"] for row in u["timeline_receipts"])
    assert u["network_used"] is False and u["complete"] is False


def test_status_receipts_are_hash_bound():
    specs = [
        ("2110788059008819215", "d15e07abb37f00f3cfd8f21a590c80f2ecd6e630e59dfc50929d2a0af4a06a74", 357, 10),
        ("2044785261393977612", "e47ef7df292676925658a203e41b852622bb5454a26b73f78e79563d09a2ced6", 394, 11),
        ("2052060691893227611", "19d6ee542094016afabf1a6454ad6ad090f2c20471d22f86e389b77197f159ac", 395, 11),
        ("2110222071229989249", "e37c19c16d0cc705038baa76e949bba725c7f68143e3a522e75ee274e06bd5a4", 370, 11),
        ("2110926164306931860", "2a32b617b44550c2b345cce8c0bee4e35e666535b3022e91569e4340cf7baac3", 375, 11),
        ("2072402636813607381", "8a5f8018750bfcd102a67c1458433af3b2484a3cfca2516159e34f546b3e70a8", 388, 11),
        ("2072106151890809341", "4eab8cfc7bfcab3efe6b5ac006ff21ef5e80dd216c4e61d26d4430ec3eccd520", 388, 11),
        ("2094818411066904731", "731d60760fb00d1cd2dd8d34bcfa3a08623f24b2c49949f4145a3e0cd94ce84c", 388, 11),
    ]
    for post_id, digest, count, pages in specs:
        d = load(f"nitter-status-{post_id}/result.json", digest)
        assert d["unique_status_ids"] == count and d["pages_read"] == pages
        assert d["mode"] == "status" and d["selector"].get("post_id") == post_id
        assert d["stop_reason"] == "END_OF_PUBLIC_WINDOW" and d["complete"] is False
    raw = (ROOT / "scripts/research_nitter_thread_union_1646.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "8f5fece612ed5a26b537142dd37b6151f7dd7ea2674c8afd13047272227517a5"
