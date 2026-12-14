"""Local readiness checks without reading secrets."""
from __future__ import annotations

import os
import json
import shutil
import subprocess
from pathlib import Path

REQUIRED_DRL = "1.6.395"


def script_roots() -> list[Path]:
    """Ordered candidate roots for research scripts.

    The DRL skill directory is preferred, but the packaged ``scripts/`` folder is
    a real fallback: several adapters (e.g. ``research_reddit_oauth.py``) ship
    only with this package.  Returning a list instead of one path prevents the
    "channel exists but script is unreachable" class of failure.
    """
    roots: list[Path] = []
    explicit = os.environ.get("DEEP_RESEARCH_LOOP_SKILL_DIR")
    if explicit:
        roots.append(Path(explicit).expanduser() / "scripts")
    pkg_root = Path(__file__).resolve().parents[1]
    sibling_drl = pkg_root.parent / "deep-research-loop" / "scripts"
    if sibling_drl.is_dir():
        roots.append(sibling_drl)
    roots.append(Path.home() / ".agents" / "skills" / "deep-research-loop" / "scripts")
    roots.append(Path.home() / ".codex" / "skills" / "deep-research-loop" / "scripts")
    roots.append(Path.home() / ".gemini" / "config" / "plugins" / "deep-research-loop" / "skills" / "deep-research-loop" / "scripts")
    roots.append(pkg_root / "scripts")
    seen: set[str] = set()
    unique: list[Path] = []
    for root in roots:
        key = str(root).lower()
        if key not in seen:
            seen.add(key)
            unique.append(root)
    return unique


def plugin_scripts_root() -> Path:
    """First existing script root (kept for backward compatibility)."""
    for root in script_roots():
        if root.is_dir():
            return root
    return script_roots()[0]


def find_script(name: str) -> Path | None:
    """Locate a script under the script roots, including subdirectories."""
    for root in script_roots():
        candidate = root / name
        if candidate.is_file():
            return candidate
        hits = list(root.rglob(name))
        if hits:
            return hits[0]
    return None


def _version_tuple(text: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in text.strip().split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _drl_version() -> str:
    """Read the installed DRL version from a plugin manifest, not SKILL.md."""
    candidates: list[Path] = []
    for root in script_roots():
        skill_dir = root.parent
        candidates.extend([
            skill_dir / "plugin.json",
            skill_dir.parent / "plugin.json",
        ])
    candidates.extend([
        Path.home() / ".agents" / "skills" / "deep-research-loop" / "plugin.json",
        Path.home() / ".codex" / "plugins" / "deep-research-loop" / "plugin.json",
        Path.home() / ".codex" / "skills" / "deep-research-loop" / "plugin.json",
        Path.home() / ".gemini" / "config" / "plugins" / "deep-research-loop" / "plugin.json",
    ])
    for path in candidates:
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        except (OSError, json.JSONDecodeError):
            continue
        version = data.get("version") if isinstance(data, dict) else None
        if isinstance(version, str) and version:
            return version
    return ""


def _tool(name: str, args: list[str]) -> dict:
    path = shutil.which(name)
    if not path:
        return {"name": name, "ok": False, "detail": "not on PATH"}
    try:
        proc = subprocess.run([path, *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=15)
        first = (proc.stdout or proc.stderr or "").strip().splitlines()
        return {"name": name, "ok": proc.returncode == 0,
                "detail": (first[0] if first else path)[:120]}
    except (OSError, subprocess.TimeoutExpired):
        return {"name": name, "ok": False, "detail": "probe failed"}


def checks() -> list[dict]:
    roots = script_roots()
    existing = [r for r in roots if r.is_dir()]
    drl_version = _drl_version()
    minimum_ok = bool(drl_version) and _version_tuple(drl_version) >= _version_tuple(REQUIRED_DRL)
    rows = [
        {"name": "research scripts", "ok": bool(existing),
         "detail": "; ".join(str(r) for r in roots)},
        {"name": "python", "ok": True, "detail": "host Python interpreter"},
        {"name": "deep-research-loop version", "ok": minimum_ok,
         "detail": f"actual={drl_version or 'unknown'} minimum={REQUIRED_DRL}"},
        {"name": "node", **_tool("node", ["--version"])},
        {"name": "ffmpeg", **_tool("ffmpeg", ["-version"])},
        {"name": "yt-dlp", **_tool("yt-dlp", ["--version"])},
        {"name": "OPENROUTER_API_KEY", "ok": bool(os.environ.get("OPENROUTER_API_KEY")),
         "optional": True,
         "detail": "OPTIONAL: only for the openrouter LLM-assisted adapter; core reading "
                   "works without it. present/absent only; value never read"},
        {"name": "APIFY_TOKEN", "ok": bool(os.environ.get("APIFY_TOKEN")),
         "optional": True,
         "detail": "OPTIONAL: only for selected Apify-backed adapters; most platforms "
                   "work without it. present/absent only; value never read"},
        {"name": "CRAWLORA_API_KEY", "ok": bool(os.environ.get("CRAWLORA_API_KEY")),
         "optional": True,
         "detail": "OPTIONAL: alternative scraping tier; Crawl4AI/Jina are already available. "
                   "present/absent only; value never read"},
    ]
    try:
        from . import auth as _auth
        status = _auth.status()
        if isinstance(status, dict):
            names = sorted(str(k) for k in status)
        elif isinstance(status, list):
            names = sorted(
                str(row.get("platform", ""))
                for row in status
                if isinstance(row, dict) and row.get("present") and row.get("platform")
            )
        else:
            names = []
        rows.append({"name": "credential platforms", "ok": True,
                     "detail": ", ".join(names) if names else "none stored",
                     "path": str(_auth.auth_file())})
    except Exception as exc:
        rows.append({"name": "credential platforms", "ok": True,
                     "detail": f"unreadable: {type(exc).__name__}"})
    return rows


def ok_by_name(name: str) -> bool:
    for row in checks():
        if row["name"] == name:
            return bool(row["ok"])
    return False
