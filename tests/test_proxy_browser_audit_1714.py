from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.314/proxy-browser-audit"
RECEIPT = BASE / "proxy-browser-audit-result.json"


def test_proxy_audit_receipt():
    d = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert hashlib.sha256(RECEIPT.read_bytes()).hexdigest() == "a4664bd3a0d756f320ccbaff6fe952acff85ced5c6c24f62abf457a7dd1094a1"
    assert d["tumblr_thread"]["replies"] == 86
    assert d["tumblr_thread"]["roots"] == 50 and d["tumblr_thread"]["children"] == 36
    assert d["tumblr_thread"]["hint"] == 281
    assert d["bilibili_all_layers"]["segment_texts"] == 5338
    assert d["complete"] is False and d["cookies_read"] is False


def test_all_three_browser_tasks_accept_proxy():
    seg = (_paths.find_script(ROOT, "scripts/research_bilibili_danmaku_segments.py")).read_text(encoding="utf-8")
    assert 'def run_browser(bvid: str, oid: str, timeout: int, proxy: str | None = None)' in seg
    assert '**({"proxy": proxy} if proxy else {})' in seg
    layers = (_paths.find_script(ROOT, "scripts/research_bilibili_all_layers.py")).read_text(encoding="utf-8")
    assert 'seg.run_browser(bvid or "", cid, args.timeout, args.proxy)' in layers
    thread = (_paths.find_script(ROOT, "scripts/research_tumblr_thread.py")).read_text(encoding="utf-8")
    assert 'args.timeout, getattr(args, "proxy", None))' in thread
    assert '--proxy' in thread
