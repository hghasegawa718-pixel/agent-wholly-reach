from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.239"


def test_bilibili_pn_tail_receipt_is_hash_bound():
    p = B / "bilibili-pn-tail-16238/summary.json"
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "bf617ae2b9e1deb211ea919b55d9c7b601268c991768bbc0641bb7cf74514572"
    d = json.loads(raw)
    assert d["oid"] == 411665573 and d["prior_roots"] == 1782
    assert d["new_unique_vs_prior"] == 0 and d["run_unique"] == 20
    assert [row["pn"] for row in d["rows"]] == list(range(85, 161, 5))
    assert all(row["status"] == 200 and row["code"] == 0 and row["returned"] == 20 and row["is_end"] is False for row in d["rows"])
    assert d["complete"] is False and d["no_login"] is True and d["identity_rotated"] is False


def test_instagram_child_rest_receipt_is_hash_bound():
    p = B / "instagram-child-anon-16239/summary.json"
    raw = p.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "0e56def8e9d5e45607b9c84012d2b4ab36ae9daacc792fac6437be8d8b1bb015"
    d = json.loads(raw)
    assert d["root_comments_seen"] == 3 and len(d["records"]) == 9
    assert all(row["status"] == 302 for row in d["records"])
    assert all(row["location_shape"] == "www.instagram.com/accounts/login/" for row in d["records"])
    assert all(row["body_sha256"] == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" for row in d["records"])
    assert d["complete"] is False and d["no_login"] is True and d["identity_rotated"] is False
