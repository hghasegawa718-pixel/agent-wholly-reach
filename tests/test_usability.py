"""Tests for usability improvements: body preview and self-explaining doctor."""
import ast
from pathlib import Path


def test_compact_items_spills_long_body(tmp_path):
    from agent_wholly_reach import cli as c

    result = {
        "ok": True,
        "output_dir": str(tmp_path),
        "items": [
            {"id": "long1", "text": "X" * 10000, "kind": "article"},
            {"id": "short", "text": "tiny", "kind": "reply"},
        ],
    }
    out = c.compact_items(result, preview_chars=2000)
    assert out["body_preview"] is True
    assert out["items"][0]["text"] == "X" * 2000
    assert out["items"][0]["text_chars"] == 10000
    assert out["items"][0]["text_truncated"] is True
    full = Path(out["items"][0]["text_full_file"])
    assert full.is_file() and full.stat().st_size == 10000
    # short item untouched
    assert out["items"][1]["text"] == "tiny"
    assert "text_truncated" not in out["items"][1]
    # original not mutated (cache-safe)
    assert result["items"][0]["text"] == "X" * 10000


def test_compact_items_noop_when_full(tmp_path):
    from agent_wholly_reach import cli as c

    result = {"ok": True, "output_dir": str(tmp_path),
              "items": [{"id": "a", "text": "Y" * 9000}]}
    out = c.compact_items(result, preview_chars=0)
    # --full keeps the body inline (no truncation, no file pointer) but adds
    # content-addressing fields; caller dict is not mutated (cache-safe).
    assert len(out["items"][0]["text"]) == 9000
    assert "text_full_file" not in out["items"][0]
    assert "text_sha256" in out["items"][0]
    assert "text_sha256" not in result["items"][0]  # caller unchanged


def test_compact_items_no_output_dir_still_previews():
    from agent_wholly_reach import cli as c

    result = {"ok": True, "items": [{"id": "a", "text": "Z" * 5000}]}
    out = c.compact_items(result, preview_chars=100)
    assert out["items"][0]["text"] == "Z" * 100
    assert out["items"][0]["text_chars"] == 5000
    assert "text_full_file" not in out["items"][0]  # no dir -> no file pointer


def test_doctor_marks_optional_credentials():
    from agent_wholly_reach import doctor
    rows = doctor.checks()
    opt = [r for r in rows if r.get("optional")]
    names = {r["name"] for r in opt}
    assert {"OPENROUTER_API_KEY", "APIFY_TOKEN", "CRAWLORA_API_KEY"} <= names
    for r in opt:
        assert "OPTIONAL" in r["detail"]


def test_cli_wires_preview_and_doctor_summary():
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert "compact_items" in src
    assert '"--full"' in src or '"--full"' in src
    assert "preview_chars" in src
    assert "summary" in src


def test_cache_full_files_present(tmp_path):
    from agent_wholly_reach import cli as c

    f = tmp_path / "full.txt"
    f.write_text("body", encoding="utf-8")
    assert c.cache_full_files_present({"items": [{"text_full_file": str(f)}]}) is True
    assert c.cache_full_files_present({"items": [{"text_full_file": str(tmp_path / "gone.txt")}]}) is False
    assert c.cache_full_files_present({"items": [{"text": "short, no file"}]}) is True
    assert c.cache_full_files_present({}) is True


def test_stop_hints_are_platform_neutral_and_cover_no_data():
    from agent_wholly_reach import cli as c
    nf = c.stop_hint("NOT_FOUND")
    assert "xsec_token" in nf and "小红书" in nf  # example, not the only meaning
    assert "或匿名窗口拿不到" in nf or "匿名" in nf
    nd = c.stop_hint("NO_DATA")
    assert nd and "匿名路线" in nd and "--deep" in nd


def test_empty_routes_get_no_data_reason():
    """The NO_DATA fallback is wired into _do_get's envelope."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert 'effective_boundary = "NO_DATA"' in src
    assert '"stop_reason": effective_boundary' in src


def test_compact_items_adds_stable_content_hash(tmp_path):
    """text_sha256 is stable content addressing, independent of the random path."""
    from agent_wholly_reach.cli import compact_items
    import hashlib
    body = "content" * 500
    r = {"ok": True, "output_dir": str(tmp_path),
         "items": [{"id": "x", "text": body}]}
    out = compact_items(r, 2000)
    item = out["items"][0]
    assert item["text_sha256"] == hashlib.sha256(body.encode()).hexdigest()
    assert item["text_sha256"] == compact_items(r, 2000)["items"][0]["text_sha256"]


def test_full_mode_keeps_content_addressing():
    """--full (preview=0) still adds sha/chars, without mutating caller (cache-safe)."""
    from agent_wholly_reach.cli import compact_items
    import hashlib
    body = "full body" * 100
    src = {"ok": True, "items": [{"id": "x", "text": body}]}
    out = compact_items(src, 0)  # --full
    item = out["items"][0]
    assert item["text_sha256"] == hashlib.sha256(body.encode()).hexdigest()
    assert item["text_chars"] == len(body)
    assert "text_full_file" not in item  # body is inline
    assert "text_sha256" not in src["items"][0]  # caller not mutated
