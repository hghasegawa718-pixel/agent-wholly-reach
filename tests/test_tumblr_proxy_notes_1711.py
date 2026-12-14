from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.311/tumblr-proxy-notes"
RECEIPT = BASE / "tumblr-proxy-notes-result.json"


def test_tumblr_proxy_window():
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == "d7692a7e44dd33d4f6f16c7021622d8c60118077bbaacee73972d9f13222a81f"
    assert data["connectivity"]["direct_status"] == "connection_reset"
    assert data["connectivity"]["proxy_status"] == 200
    assert data["canonical"] == data["canonical"] | {"status": "ok", "notes_returned": 508, "replies_returned": 240, "reply_count_hint": 281}
    assert data["direct"]["notes_returned"] == 508 and data["direct"]["replies_returned"] == 240
    assert data["complete"] is False and data["cookies_read"] is False and data["login_used"] is False
    for name, sha in (("canonical-notes-result.json", "cc63ce2a1d54242099970ce47ec13e6aa7d87091efef2912e924e1804662d6a0"), ("direct-notes-result.json", "debc508ff385c77f1630ac638d73fae043a4e522f0764f43cb03290c60d1d337")):
        p = BASE / name
        assert p.is_file()
        if sha:
            assert hashlib.sha256(p.read_bytes()).hexdigest() == sha


def test_proxy_reaches_browser_task():
    src = (_paths.find_script(ROOT, "scripts/research_tumblr_notes.py")).read_text(encoding="utf-8")
    assert 'def run_browser(url: str, script: str, timeout: int, proxy: str | None = None)' in src
    assert '**({"proxy": proxy} if proxy else {})' in src
    assert '--proxy' in src
    canonical = (_paths.find_script(ROOT, "scripts/research_tumblr_canonical_notes.py")).read_text(encoding="utf-8")
    assert 'args.proxy,' in canonical
