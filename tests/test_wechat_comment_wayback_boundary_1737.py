from pathlib import Path
import hashlib, json, importlib.util

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets/live-receipts-1.6.336/wechat-comment-wayback-boundary-1737/manifest.json"


def _load():
    p = ROOT / "scripts/research_wechat_comment_wayback_boundary.py"
    spec = importlib.util.spec_from_file_location("wechat_boundary", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_wechat_comment_anonymous_boundary():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert m["schema"] == "research-wechat-comment-wayback-boundary-v1"
    assert m["boundary_confirmed"] is True and m["complete"] is False
    f = m["findings"]
    assert f["comment_endpoint_all_return_verification_page"] is True
    assert f["verification_body_sha256"] == "068d9ab18cbfcf8b5ad8370acd5d98eb6fd79f050f01896f1bf1524a160c5134"
    assert f["wayback_cdx_status"] == 200 and f["wayback_cdx_rows"] >= 100
    assert f["wayback_snapshot_fetch_status"] == 404 and f["wayback_snapshot_payload_available"] is False
    assert f["commoncrawl_index_status"] == 504
    for row in m["files"]:
        p = MANIFEST.parent / row["path"]
        assert p.exists() and p.stat().st_size == row["bytes"]
        assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"]
    r = _load().certify(m)
    assert r["boundary_confirmed"] is True and r["complete"] is False
    assert all(r["checks"].values())
