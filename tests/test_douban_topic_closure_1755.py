"""Bundled live closure receipts for two public Douban group topics."""
from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.339" / "douban-topic-closure-1755"


def test_manifest_and_closure():
    raw = (B / "manifest.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "d64ac51ee3b30e9bdd126aa82703bbbe11fa5be94a42d4f7cc164bea649fe525"
    m = json.loads(raw)
    assert m["complete"] is True and m["boundary_confirmed"] is True
    assert m["no_login_no_cookie"] is True and m["challenge_solved"] is False
    assert m["identity_rotated"] is False and m["paid_call_made"] is False
    expected = {
        "506103108": (274, 54, 328),
        "506062472": (42, 22, 64),
    }
    for tid, (roots, replies, nodes) in expected.items():
        c = m["closures"][tid]
        assert c["complete"] is True
        assert (c["root_unique"], c["reply_unique"], c["unique_comment_nodes"]) == (roots, replies, nodes)
        assert c["topic_comments_count"] == nodes
    for rel, meta in m["files"].items():
        p = B / rel
        assert p.is_file() and p.stat().st_size == meta["bytes"], rel
        assert hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"], rel


def test_each_topic_closure_certificate():
    for tid, nodes in (("506103108", 328), ("506062472", 64)):
        d = json.loads((B / f"topic-{tid}" / "closure.json").read_text(encoding="utf-8"))
        assert d["schema"] == "research-douban-topic-closure-v1"
        assert d["complete"] is True and d["problems"] == []
        assert d["unique_comment_nodes"] == d["topic_comments_count"] == nodes
        assert d["root_unique"] + d["reply_unique"] == nodes
        assert d["media"]["fetched_images"] == d["media"]["declared_images"]
        assert d["media"]["all_http_200"] is True
        assert d["authentication"] == "none" and d["cookies_read"] is False
        assert d["challenge_solved"] is False and d["identity_rotated"] is False


def test_images_are_real_and_distinct():
    d = json.loads((B / "media-receipts.json").read_text(encoding="utf-8"))
    assert d["count"] == 87
    rows = d["rows"]
    assert len(rows) == 87
    assert all(row["status"] == 200 and row["bytes"] > 1000 for row in rows)
    assert len({row["sha256"] for row in rows}) == 87
    assert sum(row["bytes"] for row in rows) == 16552258
    assert (B / "topic-506103108" / "contact-sheet.jpg").stat().st_size > 10000
    assert (B / "topic-506062472" / "contact-sheet.jpg").stat().st_size > 10000


def test_boundary_receipts():
    b = B / "boundary"
    assert b.joinpath("bare_topic_www.txt").read_text(encoding="utf-8").lstrip().startswith("<!DOCTYPE html>")
    probe = json.loads((b / "probe.json").read_text(encoding="utf-8"))
    rows = {row["name"]: row for row in probe["rows"]}
    assert rows["bare_topic_www"]["status"] == 403
    assert rows["explore_public"]["status"] == 200
    assert rows["bare_topic_jina"]["status"] == 200
    assert hashlib.sha256(b.joinpath("bare_topic_www.txt").read_bytes()).hexdigest() == rows["bare_topic_www"]["sha256"]


def test_closure_script_guardrails():
    src = (_paths.find_script(ROOT / "scripts", "research_douban_topic_closure.py")).read_text(encoding="utf-8")
    assert "comments_count" in src and "root_total_hinted" in src
    assert "cookies_read" in src and "challenge_solved" in src
    assert "reply page sha mismatch" in src and "root page sha mismatch" in src
    assert "all_http_200" in src and "complete = not problems" in src
