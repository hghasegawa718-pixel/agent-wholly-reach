"""The two script roots must hold identical copies of every shared adapter.

find_script() prefers ~/.codex/skills/deep-research-loop/scripts and falls back to this
package's scripts/ dir. Five adapters had diverged: fixes applied to one copy left the
other stale, so an env override (`DEEP_RESEARCH_LOOP_SKILL_DIR`) or an uninstall would
silently restore the old behaviour -- bilibili capping at 10 pages and youtube's paging
budget resetting across sorts.

This test fails as soon as the fallback copy drifts again.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

AWR_ROOT = Path(__file__).resolve().parents[1]


def _drl_scripts_root() -> Path:
    env_dir = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    candidates = []
    if env_dir:
        candidates.append(Path(env_dir) / "scripts")
    candidates.append(AWR_ROOT.parent / "deep-research-loop" / "scripts")
    candidates.append(Path.home() / ".codex" / "skills" / "deep-research-loop" / "scripts")
    for cand in candidates:
        if cand.is_dir():
            return cand
    return candidates[-1]


DRL_ROOT = _drl_scripts_root()


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_shared_adapters_are_identical_in_both_roots():
    awr = AWR_ROOT / "scripts"
    if not DRL_ROOT.is_dir() or not awr.is_dir():
        pytest.skip("one of the script roots is absent in this environment")
    drl_files = {p.relative_to(DRL_ROOT).as_posix(): p for p in DRL_ROOT.rglob("*.py")}
    awr_files = {p.relative_to(awr).as_posix(): p for p in awr.rglob("*.py")}
    shared = sorted(set(drl_files) & set(awr_files))
    assert shared, "no shared adapters found; the roots look wrong"
    divergent = [name for name in shared if _digest(drl_files[name]) != _digest(awr_files[name])]
    assert not divergent, (
        "these adapters differ between the preferred root and the fallback copy, so a "
        "fix in one is invisible to the other:\n  " + "\n  ".join(divergent))


def test_fixed_caps_present_in_both_roots():
    """Pin the two specific regressions that motivated the reconciliation."""
    awr = AWR_ROOT / "scripts"
    if not DRL_ROOT.is_dir() or not awr.is_dir():
        pytest.skip("one of the script roots is absent in this environment")
    for root in (DRL_ROOT, awr):
        bili = _paths.find_script(root, "research_bilibili_comments.py").read_text(encoding="utf-8")
        assert "must be between 1 and 200" in bili, f"{root}: bilibili page cap regressed"
        assert "must be between 1 and 10" not in bili, f"{root}: old page cap is back"
        yt = _paths.find_script(root, "research_youtube_comments_api.py").read_text(encoding="utf-8")
        assert "pages_at_start" in yt, f"{root}: youtube budget fix missing"
        assert "len(self.pages) < pages" not in yt, f"{root}: accumulating budget is back"
