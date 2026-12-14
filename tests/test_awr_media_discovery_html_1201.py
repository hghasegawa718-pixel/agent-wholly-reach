from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_media_discovery_enforce as md
P = ROOT / "assets" / "live-receipts-1.6.201" / "media-discovery-html-1201" / "media-discovery-result.json"
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_discovery_enforce.py")


def test_text_suffixes_are_supported():
    assert md.TEXT_SUFFIXES == {".json", ".xml", ".html", ".htm", ".txt", ".md"}
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"


def test_html_receipt_media_is_acquired_without_token_persistence():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["scan"]["files_scanned"] == 1
    assert d["scan"]["signed_skipped"] == 1
    assert d["discovered_count"] == 1 and d["processed_count"] == 1
    assert d["processed"][0]["media_acquired"] is True
    assert d["candidates"][0]["source_receipt"] == "page.html"
    assert "abcdefghijklmnopqrstuvwxyz" not in P.read_text(encoding="utf-8")
    assert d["complete"] is False and d["semantic_review_required"] is True
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "471b620861f636d76e5dbf1ed990bd64d1eb52046463169dbff37e61d44f7429"