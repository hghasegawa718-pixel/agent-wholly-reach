from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
S = _paths.find_script(ROOT / "scripts", "research_bilibili_danmaku_corpus.py")
BASE = ROOT / "assets/live-receipts-1.6.293"
FULL = BASE / "bilibili-all-layers-full-bv12vnceDE4R/bilibili-danmaku-union-result.json"
CORPUS = BASE / "bilibili-danmaku-corpus-bv12vnceDE4R/danmaku-corpus-result.json"


def test_full_xml_window_is_not_truncated():
    d = json.loads(FULL.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-all-layers-v1"
    assert d["bvid"] == "BV12VNceDE4R" and d["oid"] == "28221639909"
    assert d["xml"]["rows"] == 9600
    assert d["segments"]["segments_read"] == 25
    assert d["segments"]["messages_returned"] == 5339
    assert d["union"]["unique_text_count"] == 7605
    assert d["meta"]["count_hint"] == 10971
    assert d["complete"] is False


def test_corpus_union_and_constraints():
    d = json.loads(CORPUS.read_text(encoding="utf-8"))
    assert d["schema"] == "research-bilibili-danmaku-corpus-v1"
    assert d["bvid"] == "BV12VNceDE4R" and d["oid"] == "28221639909"
    assert d["counts"]["raw_observations"] == 20285
    assert d["counts"]["union_unique_texts"] == 7640
    assert d["counts"]["union_unique_identities"] == 14937
    assert d["counts"]["interactive_commands"] == 2
    assert d["counts"]["hinted_count"] == 10971
    assert d["sources"]["xml"]["rows"] == 9600
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False
    assert d["challenge_solved"] is False and d["identity_rotated"] is False
    assert d["automatic_retries"] == 0


def test_bad_truncated_union_was_removed():
    assert not (BASE / "bilibili-layer-union").exists()
    raw = (BASE / "bilibili-danmaku-corpus-bv12vnceDE4R/danmaku-corpus.txt").read_text(encoding="utf-8")
    assert len(raw.splitlines()) == 7640


def test_script_contract():
    s = S.read_text(encoding="utf-8")
    assert "urllib" not in s and "requests" not in s
    assert "cookies_read\": False" in s and "complete\": False" in s
    assert "max-nodes" not in s
