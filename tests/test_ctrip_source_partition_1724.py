"""Ctrip sourceType partition adapter and receipt integrity."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = _paths.find_script(ROOT, "scripts/research_ctrip_comments.py")
RECEIPTS = ROOT / "assets/live-receipts-1.6.323/ctrip-source-partitions"


def test_adapter_exposes_source_partitions_without_false_closure():
    text = ADAPTER.read_text(encoding="utf-8")
    assert "--source-types" in text
    assert '"sourceType": getattr(args, "source_type", 1)' in text
    assert '"source_type": source_type' in text
    assert 'w.get("source_type") == 1' in text
    assert "anonymous public windows plus the public archive reach or exceed the unpartitioned public totalCount hint" in text


def test_receipt_hashes_and_boundary():
    manifest = json.loads((RECEIPTS / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["cookies_read"] is False
    assert manifest["tokens_read"] is False
    assert manifest["captcha_bypass"] is False
    for name, meta in manifest["files"].items():
        raw = (RECEIPTS / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == meta["sha256"]
    union = json.loads((RECEIPTS / "ctrip-source-partition-union.json").read_text(encoding="utf-8"))
    assert union["unique"] == 6288
    assert union["complete"] is False
    assert union["hint"] == 6831
    fine = json.loads((RECEIPTS / "ctrip-fine-partition-boundary.json").read_text(encoding="utf-8"))
    assert fine["unique"] == union["unique"]
    assert all(w["new"] == 0 for w in fine["windows"])
