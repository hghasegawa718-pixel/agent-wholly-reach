"""Local readiness checks without reading secrets."""
from __future__ import annotations

import os
import json
import sys
import importlib.util
import importlib.metadata
from pathlib import Path

from . import adapter_status as st, portable_runtime as rt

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


def action_for(argv) -> str | None:
    """Extract an adapter action, not a URL, query, or other argument value."""
    action = None
    for index, arg in enumerate(argv):
        if arg == '--':
            break
        flag, sep, value = arg.partition('=')
        if flag in ('--mode', '--action'):
            action = value if sep else (argv[index + 1] if index + 1 < len(argv) else '')
    if action is None and argv and not argv[0].startswith('-'):
        action = argv[0]
    return action or None


def assess_script(target: Path | None, action=None, *, probe=False, roots=None, literal=False) -> dict:
    """Assess the script actually selected, including explicit skill overrides."""
    if target is None:
        return {'status': 'MISSING_DEPENDENCY', 'reason': 'script_missing',
                'missing': ['script'], 'evidence': []}
    if restricted_host():
        return {'status': 'UNSUPPORTED_PLATFORM', 'reason': 'external_processes_disabled',
                'missing': [], 'evidence': []}
    # Keep the original name for the assessor's symlink and containment checks.
    path = target.absolute()
    for root in (script_roots() if roots is None else roots):
        directory = root.absolute()
        if path.is_relative_to(directory):
            skill = directory.parent
            return st.assess(skill, path.relative_to(skill).as_posix(), action=action, probe=probe, literal=literal)
    return {'status': 'UNVERIFIED', 'reason': 'outside_scripts_directory',
            'missing': [], 'evidence': []}


def assess_routes(rows, need=None, *, probe=False) -> tuple[list[dict], list[dict]]:
    """Split actions before ranking routes. A usable read never certifies search."""
    ready, unavailable = [], []
    paths = {}
    # Registry scripts use basenames; walk each root once, in find_script order.
    from . import locate
    names = {row['script'] for row in rows}
    roots = script_roots() if names and locate.scripts_root() is not None else []
    for root in roots:
        if not root.is_dir():
            continue
        for name in names - paths.keys():
            if (root / name).is_file():
                paths[name] = root / name
        for path in root.rglob('*.py'):
            if path.name in names and path.is_file():
                paths.setdefault(path.name, path)
        if len(paths) == len(names):
            break
    cache = {}
    for row in rows:
        script = row['script']
        target = paths.get(script)
        actions = [need.lower()] if need else row['actions'] or [action_for(row.get('args', []))]
        selected = []
        for action in dict.fromkeys(actions):
            key = (target, action)
            if key not in cache:
                cache[key] = assess_script(target, action, probe=probe, roots=roots, literal=True)
            state = cache[key]
            if state['status'] == 'READY':
                selected.append(action)
            else:
                unavailable.append({**state, 'name': row['name'], 'script': script,
                                    'action': action, 'script_present': target is not None})
        if selected:
            ready.append({**row, 'actions': [a for a in selected if a is not None],
                          'status': 'READY', 'script_present': True})
    return ready, unavailable


def _python_package(distribution: str, module: str) -> dict:
    """Discover an installed Python package without making network calls."""
    if restricted_host():
        return {'ok': False, 'detail': 'restricted', 'source': 'restricted'}
    try:
        spec = importlib.util.find_spec(module)
        present = spec is not None
        version = importlib.metadata.version(distribution) if present else ''
        origin = Path(spec.origin).resolve() if present and spec.origin else None
        return {'ok': present, 'detail': version or ('installed' if present else 'not installed'),
                'source': 'python', 'origin': str(origin) if origin else None}
    except (ImportError, ValueError, OSError) as exc:
        return {'ok': False, 'detail': type(exc).__name__, 'source': 'python'}


def _runtime_health(name: str) -> dict:
    """Run only the adapter's local dependency self-check (never remote input)."""
    if restricted_host():
        return {'ok': False, 'detail': 'restricted', 'source': 'restricted'}
    path = Path(__file__).resolve().parents[1] / 'scripts/runtime' / ('research_' + name + '.py')
    if not path.is_file():
        return {'ok': False, 'detail': 'adapter missing', 'source': 'missing'}
    try:
        spec = importlib.util.spec_from_file_location('awr_doctor_health_' + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.health()
        return {'ok': bool(result.get('ok')), 'source': 'runtime-health',
                'detail': 'local dependency health verified' if result.get('ok') else str(result.get('hint') or result.get('error') or 'not ready')[:160]}
    except Exception as exc:
        return {'ok': False, 'detail': type(exc).__name__, 'source': 'runtime-health'}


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
        _tool("tesseract", "--version", "local OCR"),
        _tool("whisper-cli", "--version", "local ASR (needs a verified ggml model)"),
        {"name": "whisper model", "ok": bool(rt.whisper_model(Path(__file__).resolve().parents[1])),
         "required_for": "local ASR model", "source": "restricted" if restricted_host() else ("bundled" if rt.whisper_model(Path(__file__).resolve().parents[1]) else "missing"),
         "detail": "verified ggml-base" if rt.whisper_model(Path(__file__).resolve().parents[1]) else "no compatible verified ggml model"},
        {"name": "python requests", **_python_package("requests", "requests"), "required_for": "HTTP media adapter dependencies"},
        {"name": "python pillow", **_python_package("pillow", "PIL.Image"), "required_for": "local OCR preprocessing"},
        {"name": "node mdream", **_runtime_health("mdream"), "required_for": "HTML to Markdown conversion"},
        {"name": "node crawlee", **_runtime_health("crawlee"), "required_for": "Crawlee 4 runtime compatibility"},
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
    # General-purpose runtimes are deliberately not bundled.  The doctor is
    # read-only: it reports what is missing and where an agent can fetch the
    # current native release before re-running the diagnostic.
    latest = {
        'node': 'https://nodejs.org/dist/index.json',
        'ffmpeg': 'https://github.com/BtbN/FFmpeg-Builds/releases/latest',
        'ffprobe': 'https://github.com/BtbN/FFmpeg-Builds/releases/latest',
        'tesseract': 'https://github.com/tesseract-ocr/tesseract/releases/latest',
        'python requests': 'https://github.com/psf/requests/releases/latest',
        'python pillow': 'https://github.com/python-pillow/Pillow/releases/latest',
        'node mdream': 'https://github.com/harlan-zw/mdream/releases/latest',
        'node crawlee': 'https://github.com/apify/crawlee/releases/latest',
    }
    for row in rows:
        if row['name'] in latest:
            row['fetch_latest'] = latest[row['name']]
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


def preflight() -> dict:
    """Mandatory read-only runtime gate for workflow entry points.

    A failed or missing required row blocks business actions.  ``doctor`` stays
    reachable so an agent can diagnose and fetch the current native release.
    """
    rows = checks()
    required = [r for r in rows if r.get('required_for')]
    failed = [{k: r.get(k) for k in ('name', 'ok', 'source', 'detail', 'required_for', 'fetch_latest') if k in r}
              for r in required if not r.get('ok')]
    return {'schema': 'awr-preflight-v1', 'ok': bool(required) and not failed,
            'required_count': len(required), 'failed': failed,
            'hint': ('Run python -B awr.py doctor, then fetch the latest native release listed in fetch_latest '
                     'for this OS/architecture and rerun doctor before business actions.') if failed else '',
            'scope': 'local_runtime_prerequisites'}


def ok_by_name(name: str) -> bool:
    for row in checks():
        if row["name"] == name:
            return bool(row["ok"])
    return False
