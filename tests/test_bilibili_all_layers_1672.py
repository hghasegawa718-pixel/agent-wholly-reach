from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.272"


def load(name):
    path = BASE / name / "bilibili-danmaku-union-result.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_bilibili_danmaku_union_receipts():
    data = load("bilibili-all-layers-bv1xx411c7md")
    assert data["schema"] == "research-bilibili-all-layers-v1"
    assert data["bvid"] == "BV1xx411c7mD"
    assert data["oid"] == "62131"
    assert data["complete"] is False
    assert data["cookies_read"] is False
    assert data["tokens_read"] is False
    assert data["browser_profile_read"] is False
    assert data["meta"]["special_danmaku_url_count"] == 1
    assert len(data["bas_packages"]) == 1
    assert data["bas_packages"][0]["entries"] == 164
    assert data["bas_packages"][0]["command_count"] == 163
    assert data["union"]["by_source"]["bas"] == 155
    assert data["segments"]["danmaku_returned"] > 0

    up = load("bilibili-all-layers-bv1qy4y1y7nn")
    assert up["interactive_commands"][0]["command_type"] == "#UP#"
    assert up["union"]["by_source"]["interactive"] == 1

    vote = load("bilibili-all-layers-bv12vnceDE4R")
    types = [row["command_type"] for row in vote["interactive_commands"]]
    assert types == ["#VOTE#", "#GRADE#"]
    assert vote["union"]["unique_text_count"] > 5000


def test_bilibili_danmaku_numeric_cid_input():
    data = load("bilibili-all-layers-62131")
    assert data["bvid"] is None
    assert data["oid"] == "62131"
    assert data["segments"]["danmaku_returned"] > 0
    assert data["complete"] is False
