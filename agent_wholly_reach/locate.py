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
    # Discovery of a companion is independent from the script root in use.
    rows.append(("claude-skill", home / ".claude" / "skills" / SKILL))
    # Agents / Codex skill installs
    rows.append(("agents-skill", home / ".agents" / "skills" / SKILL))
    rows.append(("codex-skill", codex_path))
    return rows


def skill_dir() -> Path | None:
    for _, path in candidates():
        if (path / "scripts").is_dir() and (path / "SKILL.md").is_file():
            return path
    return None


def script_roots() -> list[Path]:
    """Resolve explicit overrides, packaged scripts, then optional companion roots."""
    roots = []
    for variable in ('AWR_SKILL_DIR', 'DEEP_RESEARCH_LOOP_SKILL_DIR'):
        value = os.environ.get(variable, '').strip()
        if value:
            roots.append(Path(value).expanduser() / 'scripts')
    roots.append(Path(__file__).resolve().parents[1] / 'scripts')
    roots.extend(path / 'scripts' for source, path in candidates()
                 if not source.startswith('env:') and (path / 'SKILL.md').is_file())
    return list(dict.fromkeys(roots))


def scripts_root() -> Path | None:
    return next((root for root in script_roots() if root.is_dir()), None)


def located() -> dict:
    d = skill_dir()
    own = Path(__file__).resolve().parents[1]
    root = scripts_root()
    return {
        'scripts_root': str(root) if root else None,
        'standalone_ready': (own / 'scripts').is_dir() and (own / 'awr.py').is_file(),
        'using_bundled_scripts': root is not None and root.resolve() == (own / 'scripts').resolve(),
        "found": bool(d),
        "skill_dir": str(d) if d else None,
        "awr_dir": str(own),
        "searched": [{"source": s, "path": str(p), "exists": (p / "SKILL.md").is_file()} for s, p in candidates()],
    }
