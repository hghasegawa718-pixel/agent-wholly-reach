from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "references/bilibili-anonymous-coverage-1.6.283.md"
VIDEO = ROOT / "assets/live-receipts-1.6.283/bilibili-video-union-recheck/bilibili-wbi-union-result.json"


def test_bilibili_coverage_doc_exists():
    assert DOC.is_file()


def test_video_union_recheck_receipt_is_bounded():
    j = json.loads(VIDEO.read_text(encoding="utf-8"))
    assert j["schema"] == "research-bilibili-wbi-union-v1"
    assert j["bvid"] == "BV1xx411c7mD"
    assert j["comment_total_hint"] == 89779
    assert j["roots_returned"] == 1117
    assert j["union_gain_over_primary"] == 599
    assert j["complete"] is False
    assert j["cookies_read"] is False
    assert j["automatic_retries"] == 0


def test_video_union_recheck_sha256():
    assert hashlib.sha256(VIDEO.read_bytes()).hexdigest() == (
        "ea7bf55c24370cd39aeed4e18391616d0121ab2a06f5ee8a229535b0a6a4cafe"
    )