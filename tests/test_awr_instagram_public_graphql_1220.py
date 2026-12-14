from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_instagram_public_graphql as ig
SCRIPT = _paths.find_script(ROOT / "scripts", "research_instagram_public_graphql.py")
VENDOR = ROOT / "vendor" / "curl_cffi" / "__init__.py"
B = ROOT / "assets" / "live-receipts-1.6.220" / "instagram-public-graphql-1122"


def test_vendored_transport_and_script_hash():
    assert VENDOR.is_file()
    assert (ROOT / "vendor" / "curl_cffi.libs").is_dir()
    assert "vendor" in ig.cffi_requests.__file__.replace("\\", "/")
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "7686658756c28ea3986bb4034e6d6b4129f5d28a822b805fbf494eb962f7296b"


def test_sanitize_removes_signed_query_values():
    value = ig.sanitize({"video_url": "https://cdn.example.net/a.mp4?token=SECRET123&sig=ABC"})
    rendered = json.dumps(value, ensure_ascii=False)
    assert "SECRET123" not in rendered and "ABC" not in rendered
    assert value["video_url"]["host"] == "cdn.example.net"


def test_live_receipts_are_bounded_and_hash_bound():
    c = json.loads((B / "comments" / "instagram-public-graphql-result.json").read_text(encoding="utf-8"))
    p = json.loads((B / "post" / "instagram-public-graphql-result.json").read_text(encoding="utf-8"))
    assert c["item_count"] == 120 and len(c["raw_sha256"]) == 8
    assert p["item_count"] == 1 and len(p["raw_sha256"]) == 1
    assert c["complete"] is False and p["complete"] is False
    assert c["cookies_read"] is False and c["tokens_read"] is False
    assert all(hashlib.sha256((B / "comments" / f"raw-{i:02d}.json").read_bytes()).hexdigest() == h
               for i, h in enumerate(c["raw_sha256"]))
    assert hashlib.sha256((B / "comments" / "instagram-public-graphql-result.json").read_bytes()).hexdigest() == "48c3e3e66dcff9bdf80141612f40bb24be23cc27284e5ea461d4e14c4a8799aa"
    assert hashlib.sha256((B / "post" / "instagram-public-graphql-result.json").read_bytes()).hexdigest() == "6cea1e629f02964f457751c4f1c196e0526590bb4f9cec8b747ff931dcc61b61"


def test_exploratory_deep_sample_has_no_user_credentials():
    p = B / "exploratory-597-comments.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert len(d) == 597 and len({x["id"] for x in d}) == 597
    assert hashlib.sha256(p.read_bytes()).hexdigest() == "c2fed739d30a6b1af23a643f0edb1f5d499920749a529febc82b4c1f7d30a2a4"
