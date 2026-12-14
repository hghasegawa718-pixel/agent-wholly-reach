from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.313/reddit-redlib-proxy"
RECEIPT = BASE / "reddit-redlib-proxy-result.json"


def test_reddit_redlib_proxy_route():
    d = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == "8ccd5f55aae2abcbbef6d61d9b5eadfa2af8077611b33c5520f818ed287356f7"
    assert d["connectivity"]["reddit_json_direct"] == "timeout"
    assert d["connectivity"]["reddit_json_proxy"] == "HTTP 403 Blocked"
    assert len(d["result"]["instances"]) == 3
    assert d["result"]["comments_returned"] == 39
    assert d["result"]["roots"] == 14 and d["result"]["children"] == 25
    assert d["result"]["comment_count_hint"] == 42
    assert d["result"]["complete"] is False
    assert d["cookies_read"] is False and d["login_used"] is False


def test_proxy_reaches_browser_task():
    src = (_paths.find_script(ROOT, "scripts/research_reddit_redlib.py")).read_text(encoding="utf-8")
    assert 'def run_browser(url: str, script: str, timeout: int, proxy: str | None = None)' in src
    assert '**({"proxy": proxy} if proxy else {})' in src
    assert 'redlib.privadency.com' in src and 'redlib.utilibre.org' in src
