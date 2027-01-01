"""Local readiness checks without reading secrets."""
from __future__ import annotations

import os
import json
import sys
from pathlib import Path

from . import portable_runtime as rt

try:
    import subprocess
except ImportError:  # Some embedded Python builds omit process support entirely.
    subprocess = None

REQUIRED_DRL = "1.6.395"


def script_roots() -> list[Path]:
    """Use the same ordering as locate and channels --check."""
    from . import locate
    return locate.script_roots()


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
        if not isinstance(data, dict) or data.get('name') != 'deep-research-loop':
            continue
        version = data.get('version')
        if isinstance(version, str) and version:
            return version
    return ""


def restricted_host() -> bool:
    return subprocess is None or rt.restricted()


def _tool(name: str, version_flag: str, required_for: str) -> dict:
    row = {"name": name, "required_for": required_for, "ok": False}
    if restricted_host():
        return {**row, "source": "restricted", "detail": "external processes disabled"}
    source, argv = rt.resolve(name, Path(__file__).resolve().parents[1])
    row["source"] = source
    if not argv:
        return {**row, "detail": "no compatible runtime found"}
    try:
        proc = subprocess.run([*argv, version_flag], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired, NotImplementedError) as exc:
        return {**row, "detail": f"probe failed: {type(exc).__name__}"}
    first = (proc.stdout or proc.stderr or "").strip().splitlines()
    return {**row, "ok": proc.returncode == 0,
            "detail": first[0][:120] if first else f"exit {proc.returncode}"}


def checks() -> list[dict]:
    roots = script_roots()
    existing = [r for r in roots if r.is_dir()]
    drl_version = _drl_version()
    minimum_ok = bool(drl_version) and _version_tuple(drl_version) >= _version_tuple(REQUIRED_DRL)
    rows = [
        {"name": "research scripts", "ok": bool(existing),
         "detail": "; ".join(str(r) for r in roots)},
        {"name": "python", "ok": sys.version_info >= (3, 10), "detail": sys.version.split()[0]},
        {"name": "deep-research-loop version", "ok": minimum_ok, "optional": True,
         "detail": f"OPTIONAL: companion only; actual={drl_version or 'unknown'} minimum={REQUIRED_DRL}"},
        _tool("node", "--version", "Node.js adapters"),
        _tool("ffmpeg", "-version", "media processing"),
        _tool("ffprobe", "-version", "media inspection"),
        _tool("yt-dlp", "--version", "yt-dlp adapters"),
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
