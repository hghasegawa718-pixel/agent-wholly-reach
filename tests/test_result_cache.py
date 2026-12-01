"""Tests for the result cache module and CLI wiring."""
import ast
from pathlib import Path

import pytest


def test_result_cache_module_is_pure_stdlib():
    from agent_wholly_reach import result_cache
    src = Path(result_cache.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imports = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            imports.add(n.module.split(".")[0])
    third_party = imports - {"__future__", "hashlib", "json", "os", "time", "pathlib", "typing"}
    assert not third_party, f"cache should be stdlib-only, got {third_party}"


def test_cache_roundtrip_hit_expiry_and_isolation(tmp_path, monkeypatch):
    from agent_wholly_reach import result_cache as rc

    monkeypatch.setenv("AWR_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("AWR_NO_CACHE", raising=False)

    assert rc.get("search", ["q", "src", 5, 20]) is None  # miss

    rc.put("search", ["q", "src", 5, 20], {"ok": True, "unique": 3, "items": [1, 2, 3]})
    hit = rc.get("search", ["q", "src", 5, 20])
    assert hit is not None and hit["unique"] == 3  # hit

    assert rc.get("search", ["q2", "src", 5, 20]) is None  # different key

    # expiry: ttl=0 means immediately stale
    assert rc.get("search", ["q", "src", 5, 20], ttl=0) is None

    st = rc.stats("search")
    assert st["entries"] == 1 and st["bytes"] > 0


def test_cache_disabled_by_env(tmp_path, monkeypatch):
    from agent_wholly_reach import result_cache as rc

    monkeypatch.setenv("AWR_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("AWR_NO_CACHE", "1")
    rc.put("get", ["url", 50], {"ok": True})
    assert rc.get("get", ["url", 50]) is None


def test_cache_does_not_touch_receipts(tmp_path, monkeypatch):
    """Cache lives under its own root, never in live-receipts/."""
    from agent_wholly_reach import result_cache as rc

    monkeypatch.setenv("AWR_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("AWR_NO_CACHE", raising=False)
    p = rc.put("get", ["u"], {"ok": True, "items": [{"id": "x"}]})
    assert "cache" in p and "live-receipts" not in p


def test_cli_wires_cache_for_search_and_get():
    from agent_wholly_reach import cli as cli_mod
    src = Path(cli_mod.__file__).read_text(encoding="utf-8")
    assert 'result_cache.get("search"' in src
    assert 'result_cache.get("get"' in src
    assert 'result_cache.put("search"' in src
    assert "no-cache" in src


def test_cache_key_includes_schema_version():
    """Stale cache entries from an older schema must never be served."""
    from agent_wholly_reach import result_cache as rc
    assert hasattr(rc, "CACHE_SCHEMA_VERSION") and rc.CACHE_SCHEMA_VERSION >= 1
    k = rc.make_key("get", ["u", 5])
    # version is part of the key: change it -> different key
    old = rc.CACHE_SCHEMA_VERSION
    rc.CACHE_SCHEMA_VERSION = old + 1
    k2 = rc.make_key("get", ["u", 5])
    rc.CACHE_SCHEMA_VERSION = old
    assert k != k2


def test_cache_version_tracks_envelope_changes():
    """Bump CACHE_SCHEMA_VERSION whenever envelope fields change.

    v1: initial cache. v2: status field. v3: result_count/error-dict/text_sha256
    envelope fields added — stale v2 entries must not be served. This test is a
    reminder: if you add an envelope field, bump the constant and this expectation.
    """
    from agent_wholly_reach import result_cache as rc
    assert rc.CACHE_SCHEMA_VERSION >= 3, "envelope changed — bump CACHE_SCHEMA_VERSION"
