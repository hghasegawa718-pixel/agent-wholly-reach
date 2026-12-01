from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.245"


def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)


def test_html_timeline_batch_union_is_hash_bound():
    u = load("nitter-html-union-1645/nitter-timeline-union.json", "c9ed056d04b4d862f2e3c89fbfd8d03a7e8b1d1c000667a0ccb38e8afe0996d7")
    assert u["base_status_count"] == 3418
    assert u["new_status_count"] == 1610
    assert u["union_status_count"] == 5028
    assert len(u["timeline_receipts"]) == 8
    assert u["network_used"] is False and u["cookies_read"] is False
    assert u["complete"] is False


def test_html_timeline_success_receipts_are_hash_bound():
    specs = [
        ("SpaceX", "ae2af64b13e60dd399e02fd0be664fcd2493f3e02a342fcdb2fcb0eccde308f9", 296),
        ("Tesla", "64c928a71e03bfaef73663cf13057469fafb98946ffc563f9e08bfa564cb64d6", 297),
        ("AnthropicAI", "7f04dc94c532856c0bfa751a30103a937554ce825a03adb01cd1ecba74688008", 220),
        ("huggingface", "985e5d8ea5669cfb0f894755af83db8ff4b902a8d7d06bdc94b879a99a893af3", 300),
        ("CERN", "b8ed8d48ea84533a2ae2cabc1e7b9106cbb8f471301d302c6e86fd4596b39b38", 288),
        ("NATO", "ccd5eb00b558fab7e1f544a561c2058695755dec8bcbb6fe2a9039611fff06d1", 295),
    ]
    for name, digest, count in specs:
        d = load(f"nitter-timeline-html-{name}/result.json", digest)
        assert d["unique_status_ids"] == count
        assert d["pages_read"] == 15 and d["stop_reason"] == "PAGE_LIMIT"
        assert d["format"] == "html" and d["mode"] == "timeline"
        assert d["complete"] is False


def test_failed_handles_and_html_search_are_hash_bound():
    deepmind = load("nitter-timeline-html-deepmind/result.json", "1c86b49ad74f904065eda85c2a23dce0b80f4393133a00e82d19a9344a544539")
    worldbank = load("nitter-timeline-html-WorldBank/result.json", "27cfad98b72a9894b3ebf94a9b5839280d85c3261112e9ee65736caf4fb11890")
    search = load("nitter-search-html-openai/result.json", "5935f7bebafc073a00d3f0b40c32b5bacc0d4e77b8675abe64baaa2b55e8f26b")
    assert deepmind["stop_reason"] == "HTTP_ERROR" and deepmind["unique_status_ids"] == 0
    assert worldbank["stop_reason"] == "NO_PUBLIC_ITEMS" and worldbank["unique_status_ids"] == 0
    assert search["mode"] == "search" and search["unique_status_ids"] == 26
    assert search["stop_reason"] == "NO_PUBLIC_ITEMS" and search["complete"] is False
    raw = (ROOT / "scripts/research_nitter_timeline_union_1644.py").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "e0dce7ec44f7340cd0dc8193f7fa55156ebe0801be760c504b74891ce4678a63"
