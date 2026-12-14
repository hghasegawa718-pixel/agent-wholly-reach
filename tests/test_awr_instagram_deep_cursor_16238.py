from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_instagram_public_graphql as ig  # noqa: E402
B = ROOT / "assets" / "live-receipts-1.6.238" / "instagram-deep-comments-16238-v3"
RESULT = B / "instagram-public-graphql-result.json"


def test_deep_cursor_receipt_is_hash_bound():
    raw = RESULT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "58e39410cacf5a21d6513be17d7f6e794ae17666a293cd8a4d7e0024c2d8e037"
    result = json.loads(raw)
    assert result["schema"] == "research-instagram-public-graphql-v1"
    assert result["item_count"] == 2474
    assert result["paging"] == {"pages": 146, "cursor_exhausted": True,
                                "stop_reason": "empty_page"}
    assert len(result["items"]) == len({x["id"] for x in result["items"]}) == 2474
    assert len(result["raw_sha256"]) == 146
    assert all(hashlib.sha256((B / f"raw-{i:02d}.json").read_bytes()).hexdigest() == h
               for i, h in enumerate(result["raw_sha256"]))
    assert result["complete"] is False
    assert result["cookies_read"] is False and result["tokens_read"] is False
    assert result["identity_rotated"] is False and result["automatic_retries"] == 0


def test_page_budget_is_explicit():
    assert ig.comments.__code__.co_varnames[3] == "pages_budget"
    assert "--pages" in (_paths.find_script(ROOT / "scripts", "research_instagram_public_graphql.py")).read_text(encoding="utf-8")
