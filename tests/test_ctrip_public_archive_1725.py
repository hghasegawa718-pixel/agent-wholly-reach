from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
ADAPTER = _paths.find_script(ROOT, "scripts/research_ctrip_comments.py")
ARCHIVE = ROOT / "assets/public-archives/ctrip-comments-126481-source.json"
RECEIPTS = ROOT / "assets/live-receipts-1.6.324/ctrip-public-archive"


def test_adapter_merges_public_archive_and_uses_honest_closure():
    text = ADAPTER.read_text(encoding="utf-8")
    assert "--public-archive" in text
    assert "DEFAULT_PUBLIC_ARCHIVE" in text
    assert "anonymous public windows plus the public archive reach or exceed the unpartitioned public totalCount hint" in text
    assert "site-wide totals, hidden comments" in text


def test_bundled_archive_integrity():
    meta = json.loads((ROOT / "assets/public-archives/ctrip-comments-126481-meta.json").read_text(encoding="utf-8"))
    raw = ARCHIVE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["raw_sha256"]
    assert len(raw) == meta["raw_bytes"]
    rows = json.loads(raw.decode("utf-8"))
    assert len(rows) == 3000 == meta["rows"]
    assert all(r.get("resourceId") == 126481 for r in rows)


def test_receipts_and_closure_numbers():
    manifest = json.loads((RECEIPTS / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False
    assert manifest["tokens_read"] is False
    assert manifest["captcha_bypass"] is False
    for name, meta in manifest["files"].items():
        assert hashlib.sha256((RECEIPTS / name).read_bytes()).hexdigest() == meta["sha256"]
    merge = json.loads((RECEIPTS / "merge.json").read_text(encoding="utf-8"))
    assert merge["union_root_ids"] == 7276
    assert merge["new_root_ids"] == 988
    assert merge["public_reply_ids"] == 41
    assert merge["full_window_hint"] == 6831
    assert merge["complete"] is True
    assert "site-wide" in merge["scope"]
    boundary = json.loads((RECEIPTS / "whaleguard-ssr-boundary.json").read_text(encoding="utf-8"))
    assert boundary["api_direct"]["status"] == 430
    assert boundary["api_proxy"]["status"] == 430
    assert boundary["tripcom_international"]["status"] == 432
    assert boundary["ssr_new_ids_outside_union_and_archive"] == 0


def test_closure_logic_requires_archive_and_hint(monkeypatch, tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ctrip_adapter_test", ADAPTER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    items = [{"commentId": i, "content": "x"} for i in range(1, 6832)]
    def fake_fetch(opener, args, page):
        return ({"http_status": 200, "code": 0, "msg": None, "arg": {},
                 "data": {"result": {"items": items, "totalCount": 6831}}}, b"{}")
    monkeypatch.setattr(mod, "fetch_page", fake_fetch)
    common = ["--resource-id", "126481", "--pages", "1", "--pace", "0",
              "--output-dir", str(tmp_path / "noarchive")]
    assert mod.main(common + ["--no-public-archive"]) == 0
    noarchive = json.loads((tmp_path / "noarchive/ctrip-comments-result.json").read_text(encoding="utf-8"))
    assert noarchive["unique_comments"] == 6831
    assert noarchive["complete"] is False
    assert mod.main(["--resource-id", "126481", "--pages", "1", "--pace", "0",
                     "--output-dir", str(tmp_path / "archive")]) == 0
    with_archive = json.loads((tmp_path / "archive/ctrip-comments-result.json").read_text(encoding="utf-8"))
    assert with_archive["public_archive_rows"] == 3000
    assert with_archive["public_archive_new_ids"] == 3000
    assert with_archive["complete"] is True
    assert len(with_archive["public_reply_ids"]) == 41
