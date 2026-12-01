"""Locate the deep-research-loop skill directory across hosts (Antigravity, Codex, sibling, env)."""
from __future__ import annotations

import os
from pathlib import Path

SKILL = "deep-research-loop"


def candidates() -> list[tuple[str, Path]]:
    home = Path.home()
    here = Path(__file__).resolve()
    rows: list[tuple[str, Path]] = []
    explicit = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    if explicit:
        rows.append(("env:DEEP_RESEARCH_LOOP_SKILL_DIR", Path(explicit).expanduser()))
    codex_path = home / ".codex" / "skills" / SKILL
    agy_path = home / ".gemini" / "config" / "plugins" / SKILL / "skills" / SKILL
    # Sibling skill folder (e.g., unpacked slim zips)
    try:
        sib = here.parents[2] / SKILL
        if sib not in (codex_path, agy_path):
            rows.append(("sibling-skill", sib))
    except IndexError:
        pass
    # Antigravity user plugin install
    rows.append(("antigravity-plugin", agy_path))
    # Sibling plugin in the same plugins root (.../plugins/agent-wholly-reach/skills/agent-wholly-reach/agent_wholly_reach)
    try:
        plugins_root = here.parents[4]
        sib_plugin = plugins_root / SKILL / "skills" / SKILL
        if sib_plugin != agy_path:
            rows.append(("sibling-plugin", sib_plugin))
    except IndexError:
        pass
    # Agents / Codex skill installs
    rows.append(("agents-skill", home / ".agents" / "skills" / SKILL))
    rows.append(("codex-skill", codex_path))
    return rows


def skill_dir() -> Path | None:
    for _, path in candidates():
        if (path / "scripts").is_dir() and (path / "SKILL.md").is_file():
            return path
    return None


def scripts_root() -> Path | None:
    d = skill_dir()
    if d is not None:
        return d / "scripts"
    # Standalone fallback: bundled AWR scripts directory
    own = Path(__file__).resolve().parents[1] / "scripts"
    return own if own.is_dir() else None


def located() -> dict:
    d = skill_dir()
    own = Path(__file__).resolve().parents[1]
    return {
        "found": bool(d),
        "skill_dir": str(d) if d else None,
        "awr_dir": str(own),
        "searched": [{"source": s, "path": str(p), "exists": (p / "SKILL.md").is_file()} for s, p in candidates()],
    }
