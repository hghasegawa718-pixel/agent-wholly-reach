# -*- coding: utf-8 -*-
"""Offline tests for the internet-detective provenance toolkit (research_provenance_trace.py)."""
from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts" / "engine"))
import research_provenance_trace as pt  # noqa: E402

GIF_1PX = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")


def test_sniff_magic_containers():
    assert pt.sniff_magic(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)["format"] == "png"
    assert pt.sniff_magic(b"GIF89a" + b"\x00" * 16)["format"] == "gif"
    assert pt.sniff_magic(b"RIFF\x00\x00\x00\x00WEBPVP8 ")["format"] == "webp"
    assert pt.sniff_magic(b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00")["format"] == "mp4"
    assert pt.sniff_magic(b"<html><body>hi</body></html>")["format"] == "html"
    assert pt.sniff_magic(b"plain text bytes")["format"] == "unknown"


def test_extract_signals_urls_encoder_filenames():
    blob = b"\x00\x00http://old.example.com/sound/scary.wav\x00Lavf58.76.100\x00assets/theme01.mid\xff\x00"
    sig = pt.extract_signals(blob)
    assert "http://old.example.com/sound/scary.wav" in sig["urls"]
    assert any(s.startswith("Lavf58") for s in sig["software_tags"])
    assert any(s.endswith("theme01.mid") for s in sig["file_like"])


def test_inspect_artifact_hashes_and_image_fields(tmp_path):
    f = tmp_path / "pixel.gif"
    f.write_bytes(GIF_1PX)
    res = pt.inspect_artifact(f)
    assert res["ok"] is True
    a = res["artifact"]
    assert a["magic"]["format"] == "gif"
    assert a["hashes"]["size"] == len(GIF_1PX)
    assert len(a["hashes"]["sha256"]) == 64
    assert a["hashes"]["md5"] == pt.hash_file(f)["md5"]
    assert a["image"]["width"] == 1 and a["image"]["height"] == 1
    assert res["command"] == "inspect"


def test_inspect_missing_file(tmp_path):
    res = pt.inspect_artifact(tmp_path / "nope.bin")
    assert res["ok"] is False and res["error"] == "NOT_A_FILE"


def test_parse_and_summarize_cdx():
    raw = json.dumps([
        ["timestamp", "original", "statuscode", "mimetype", "digest", "length"],
        ["20100101000000", "http://a.example/x", "200", "text/html", "AAA", "100"],
        ["20120101000000", "http://a.example/x", "200", "text/html", "BBB", "120"],
        ["20120201000000", "http://a.example/x", "200", "text/html", "BBB", "120"],
        ["20200101000000", "http://a.example/y", "404", "text/html", "CCC", "10"],
    ])
    rows = pt.parse_cdx_json(raw)
    assert len(rows) == 4
    s = pt.summarize_cdx(rows)
    assert s["captures"] == 4
    assert s["first"] == "2010-01-01T00:00:00Z"
    assert s["last"] == "2020-01-01T00:00:00Z"
    assert s["unique_digests"] == 3
    assert s["status_codes"] == {"200": 3, "404": 1}
    clusters = {c["digest"]: c for c in s["digest_clusters"]}
    assert clusters["BBB"]["count"] == 2
    assert clusters["BBB"]["first_iso"] == "2012-01-01T00:00:00Z"
    assert pt.summarize_cdx([])["captures"] == 0


def test_wayback_rejects_non_http():
    res = pt.wayback_query("not a url")
    assert res["ok"] is False and res["error"] == "BAD_URL"


def test_case_ledger_add_and_report(tmp_path):
    ev = tmp_path / "case" / "evidence.jsonl"
    r1 = pt.add_card(ev, {"claim": "旧论坛帖子保存了原始文件名", "source": "https://web.archive.org/example",
                          "confidence": "high", "kind": "archive", "method": "wayback --prefix"})
    assert r1["ok"] and r1["card"]["id"] == "E001"
    r2 = pt.add_card(ev, {"id": "E001", "claim": "dupe"})
    assert r2["ok"] is False and r2["error"] == "DUPLICATE_ID"
    r3 = pt.add_card(ev, {"claim": "在某素材站未检索到", "confidence": "negative", "kind": "negative",
                          "observed_at": "2026-12-20T10:00:00+08:00"})
    assert r3["ok"] and r3["card"]["id"] == "E002"
    r4 = pt.add_card(ev, {"claim": ""})
    assert r4["ok"] is False and r4["error"] == "CLAIM_REQUIRED"
    cards = pt._load_cards(ev)
    assert len(cards) == 2
    md = pt.render_report(cards, title="测试案卷")
    assert "E001" in md and "E002" in md
    assert "旧论坛帖子保存了原始文件名" in md
    assert "反证、证伪与负面证据" in md
    assert "## 时间线" in md
    assert "查无结果不等于不存在" in md


def test_report_handles_empty_case():
    md = pt.render_report([], title="空案卷")
    assert "暂无证据卡" in md
    assert "暂无登记" in md


def test_sources_resource_map_covers_platforms_and_access():
    ids = {x["id"] for x in pt.RESOURCE_MAP}
    for needed in ("qq_music", "baike", "baidu_zhidao", "tieba", "bahamut", "wayback",
                   "archive_org", "discmaster", "flash8", "egloos", "kongregate", "4399",
                   "github", "huggingface", "pangle", "acoustid",
                   "audiotag", "google_maps", "korea_registry", "musicbrainz", "wikipedia",
                   "jina_reader", "drl_websearch", "openstreetmap", "qq_qpic", "kbs_busan_1998", "apk_mirror_9k9k", "cr173_eip", "apkpure_direct", "scrapling_tier", "cloakbrowser_tier", "common_crawl", "shazamio", "maze_of_darkness_official", "eawpats_archive", "ia_soundfonts_500", "midicaps"):
        assert needed in ids, needed
    for x in pt.RESOURCE_MAP:
        assert x["name"] and x["category"] and x["use"] and x["access"] and x["cases"] and x["caveat"]
    arc = pt.query_sources(category="archive")
    assert arc and all(x["category"] == "archive" for x in arc)
    q = pt.query_sources(query="AcoustID")
    assert any(x["id"] == "acoustid" for x in q)
    assert pt.query_sources(query="不存在的关键词zzz") == []


def test_cli_inspect_roundtrip(tmp_path):
    f = tmp_path / "pixel.gif"
    f.write_bytes(GIF_1PX)
    proc = subprocess.run([sys.executable, "-X", "utf8", str(SKILL_ROOT / "scripts" / "engine" / "research_provenance_trace.py"), "inspect", str(f)],
                          capture_output=True, timeout=60)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")[:500]
    data = json.loads(proc.stdout.decode("utf-8"))
    assert data["ok"] and data["artifact"]["magic"]["format"] == "gif"


pytest.importorskip("PIL")


def _pattern(path: Path, inverted: bool = False):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (200, 150), (10, 20, 90))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 30, 120, 100], fill=(230, 200, 40))
    d.ellipse([110, 60, 180, 120], fill=(20, 160, 80))
    if inverted:
        im = Image.new("RGB", (200, 150), (240, 240, 240))
        ImageDraw.Draw(im).rectangle([0, 0, 40, 40], fill=(0, 0, 0))
    im.save(path)
    return im


def test_compare_images_identical_and_compressed(tmp_path):
    a = tmp_path / "master.png"
    b = tmp_path / "reencoded.jpg"
    c = tmp_path / "other.png"
    im = _pattern(a)
    im.save(b, quality=70)
    _pattern(c, inverted=True)
    same = pt.compare_images(str(a), str(a))
    assert same["verdict"] == "identical" and same["byte_identical"] is True
    comp = pt.compare_images(str(a), str(b))
    assert comp["verdict"] in ("identical", "near_duplicate")
    assert comp["dhash_distance"] <= 6
    diff = pt.compare_images(str(a), str(c))
    assert diff["verdict"] in ("different", "related_candidate")
    assert diff["mean_abs_diff_32x32"] > 20
