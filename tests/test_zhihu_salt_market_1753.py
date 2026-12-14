"""Bundled receipts and guardrails for the 1.6.338 Zhihu salt-market routes."""
from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.338" / "zhihu-salt-market-1754"


def test_manifest_and_receipt_bytes():
    raw = (B / "manifest.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "698415f699f74bbd7ab95f6c570f8f300dd952080b772d6efea8852f9ab5ee99"
    m = json.loads(raw)
    assert m["schema"] == "zhihu-circle-salt-ring-anonymous-boundary-v1"
    assert m["boundary_confirmed"] is True and m["complete"] is False
    assert m["no_cookie_no_login"] is True and m["identity_rotated"] is False
    assert m["challenge_solved"] is False and m["paid_call_made"] is False
    files = m["files"]
    assert "catalog/catalog.json" in files and "album/media/track_1159858315663470592.mp3" in files
    for rel, meta in files.items():
        p = B / rel
        assert p.is_file() and p.stat().st_size == meta["bytes"], rel
        assert hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"], rel


def test_catalog_bounded_public_window():
    d = json.loads((B / "catalog" / "catalog.json").read_text(encoding="utf-8"))
    assert d["schema"] == "research-zhihu-salt-market-v1"
    assert d["unique_sku_count"] == 145
    assert d["hinted_total_by_type"] == {"hottest": 200, "newest": 195}
    assert d["complete"] is False and d["cookies_read"] is False
    assert len(d["pages"]) == 4 and all(p["items"] > 0 for p in d["pages"])
    assert len({x["sku_id"] for x in d["items"]}) == 145
    assert all(x["business_id"] for x in d["items"])


def test_section_list_complete_but_body_not():
    d = json.loads((B / "sections" / "sections.json").read_text(encoding="utf-8"))
    assert d["business_id"] == "1254411186227429376"
    assert d["section_count"] == 11 and d["paging"]["totals"] == 11
    assert d["section_list_complete"] is True
    assert d["content_complete"] is False and d["complete"] is False
    assert {x["ownership"] for x in d["sections"]} == {"free", "try"}
    assert any(x["is_locked"] is False for x in d["sections"])
    assert all(x["manuscript_url"].startswith("https://") for x in d["sections"])


def test_album_free_media_downloaded_and_paid_metadata_only():
    d = json.loads((B / "album" / "album.json").read_text(encoding="utf-8"))
    assert d["album_id"] == "1159856000562819072"
    assert d["track_count"] == 22 and d["paid_tracks_metadata_only"] is True
    assert len(d["downloaded_free_media"]) == 1
    media = d["downloaded_free_media"][0]
    assert media["sha256"] == "25e2e5312862ee911d7025074e9b60acb513be391da8f138f6abddc0c4200b8d"
    assert media["ffprobe"]["format"]["format_name"] == "mp3"
    assert media["ffprobe"]["streams"][0]["sample_rate"] == "44100"
    assert media["complete"] is False and d["complete"] is False
    raw = (B / "album" / "album.json").read_text(encoding="utf-8")
    assert "auth_key" not in raw and "expiration=" not in raw


def test_boundary_receipts_are_negative_evidence():
    b = B / "boundary"
    assert b.joinpath("openapi_ring_token_error.txt").read_text(encoding="utf-8").count("token not exist") == 1
    assert b.joinpath("circle_api_404.txt").read_text(encoding="utf-8").startswith("<html><title>404")
    assert "main-signin-routes" in b.joinpath("ring_public_signin.txt").read_text(encoding="utf-8", errors="replace")
    assert "zh-zse-ck" in b.joinpath("salt_paid_section_403.txt").read_text(encoding="utf-8")


def test_adapter_guardrails():
    src = (_paths.find_script(ROOT / "scripts", "research_zhihu_salt_market.py")).read_text(encoding="utf-8")
    assert "s.trust_env = False" in src
    assert "not row.get(\"is_free\")" in src
    assert "redact_media_url" in src
    assert "cookies_read" in src and "challenge_solved" in src
    assert "api.zhihu.com" in src and "remix/albums" in src
