from pathlib import Path
import hashlib, json, importlib.util

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.337"
CASES = ["wechat-channels-comment-boundary-1738", "amap-anonymous-comment-boundary-1739"]


def _load():
    p = ROOT / "scripts/research_anonymous_boundary_certifier.py"
    spec = importlib.util.spec_from_file_location("anon_boundary", p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod


def test_anonymous_boundaries():
    for name in CASES:
        mp = BASE / name / "manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        assert m["schema"] == "research-anonymous-boundary-v1"
        assert m["boundary_confirmed"] is True and m["complete"] is False
        assert len(m["conclusion"]) > 40 and m["files"]
        for row in m["files"]:
            p = mp.parent / row["path"]
            assert p.exists() and p.stat().st_size == row["bytes"]
            assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"]
        r = _load().certify(m)
        assert r["boundary_confirmed"] is True and r["complete"] is False
