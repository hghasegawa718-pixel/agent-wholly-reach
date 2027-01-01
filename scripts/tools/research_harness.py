"""Portable DRL runtime hints. Selecting a profile never proves host enforcement.

All lookups are lazy and read-only. The gateway and workbench own directory
creation, host-event verification and admission decisions.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Mapping
from pathlib import Path


_PROFILE_DIR = Path(__file__).resolve().parent.parent / "adapters" / "runtime"
_MAIN_OPS = ("task_open", "article_write", "status", "ground", "review_request", "review_bind", "publish", "search")
_REVIEW_OPS = ("review_read", "review_submit")
_OPS = _MAIN_OPS + _REVIEW_OPS
_JOURNAL_SCHEMAS = {
    "generic-cli": "generic", "claude-code": "claude", "codex": "codex", "generic-mcp": "generic",
}
_ALIASES = {
    "generic": "generic-cli", "cli": "generic-cli", "jsonl": "generic-cli",
    "claude": "claude-code", "claudecode": "claude-code",
    "codex-cli": "codex", "codex-rollout": "codex",
}
PROFILE_NAMES = tuple(_JOURNAL_SCHEMAS)
_OPAQUE_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:@-]{0,254}")


def _canonical(name: str) -> str:
    key = name.strip().lower().replace("_", "-")
    key = _ALIASES.get(key, key)
    return key if key in _JOURNAL_SCHEMAS else "generic-cli"


def detect_harness(env: Mapping[str, str] | None = None) -> str:
    """Prefer an explicit profile, then active runtime markers, never an installed directory."""
    env = os.environ if env is None else env
    override = env.get("DRL_HARNESS", "").strip()
    if override and override.lower() != "auto":
        return _canonical(override)
    for name, markers in (
        ("claude-code", ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PROJECT_DIR")),
        ("codex", ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_CLI")),
    ):
        if any(env.get(key, "").strip().lower() not in ("", "0", "false", "off") for key in markers):
            return name
    return "generic-cli"


def _path_override(key: str) -> Path | None:
    value = os.environ.get(key, "").strip()
    return Path(value).expanduser().resolve() if value else None


def state_home() -> Path:
    """Neutral state root, independent of the host running this Python process."""
    return _path_override("DRL_STATE_HOME") or Path.home() / ".drl"


def gateway_home() -> Path:
    return _path_override("DRL_GATEWAY_HOME") or state_home() / "gateway"


def workbench_root() -> Path:
    return _path_override("DRL_WORKBENCH_ROOT") or state_home() / "workbench/tasks"


def stable_id(value: object, harness: str | None = None) -> bool:
    """Check host ID syntax, not provenance. Never derive an ID from the reviewer name."""
    if not isinstance(value, str):
        return False
    # The optional harness argument is retained for callers, never for access decisions.
    # A portable ID is an opaque token, not a round label or a (drive-relative) path.
    if not _OPAQUE_ID.fullmatch(value) or ".." in value or value.endswith("."):
        return False
    if re.fullmatch(r"red-?team-r(?:\d+|n)", value, re.IGNORECASE):
        return False
    return not re.match(r"[A-Za-z]:", value)


def _header(host: str) -> dict[str, str]:
    return {
        "schema": "drl-harness-profile-v1", "name": host, "harness": host,
        "journal_schema": _JOURNAL_SCHEMAS[host],
        "enforcement_level": "advisory", "e2e_evidence": "none",
    }


def _cli_call(operation: str) -> str:
    return f"python scripts/drl.py cworkbench --call {operation} --payload -"


def _cli_fallback() -> dict[str, str]:
    """Keep the CLI usable even in a scripts-only install without descriptors."""
    return {
        **{op: _cli_call(op) for op in _OPS},
        "review_start": "independent reviewer process",
        "binding_source": "generic-cli-host-bind",
        "next": (
            "Send the issued prompt to an independent reviewer process with DRL_WORKBENCH_ROLE=reviewer. "
            f"Pass JSON on stdin. Do not search journals. Unless the host auto-binds the ticket, use {_cli_call('review_bind')} with the real reviewer session ID "
            "before reading the snapshot or submitting. If unavailable, leave the review pending."
        ),
    }


def _load_channels(host: str) -> dict[str, str]:
    # host is canonical, not a path supplied by the caller. Load only that host's file.
    raw = json.loads((_PROFILE_DIR / f"{host}.json").read_text(encoding="utf-8-sig"))
    if not isinstance(raw, dict) or any(raw.get(k) != v for k, v in _header(host).items()):
        raise ValueError("Invalid runtime profile header")
    channels = raw.get("channels")
    if not isinstance(channels, dict) or set(channels) != {*_OPS, "review_start", "binding_source", "next"}:
        raise ValueError("Invalid runtime channels")
    for key, value in channels.items():
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ValueError(f"Invalid channel: {key}")
    for op in _OPS:
        server = "drlrev" if op in _REVIEW_OPS else "drl"
        expected = _cli_call(op) if host == "generic-cli" else f"mcp__{server}__{op}"
        if channels[op] != expected:
            raise ValueError(f"Unexpected workbench operation: {op}")
    return channels


def harness_profile(name: str | None = None) -> dict:
    """Read one advisory profile. A missing/broken template cannot change ID or state policy."""
    host = _canonical(name or detect_harness())
    try:
        channels = _load_channels(host)
    except (OSError, ValueError) as exc:
        return {
            **_header("generic-cli"), "channels": _cli_fallback(), "requested_harness": host,
            "fallback_reason": "descriptor_unavailable" if isinstance(exc, OSError) else "descriptor_invalid",
        }
    return {**_header(host), "channels": channels}


def channel_templates(name: str | None = None) -> dict[str, str]:
    """Return fresh workbench call templates, not commands to execute automatically."""
    return harness_profile(name)["channels"]


def render_profile(name: str | None = None) -> str:
    """Compact text for workbench initialization; callers supply only the profile name."""
    profile = harness_profile(name)
    channels = profile["channels"]
    return (
        f"DRL runtime: {profile['name']} (advisory until verified). "
        f"Write revisions via {channels['article_write']}. Request review via {channels['review_request']}. "
        f"{channels['next']} Reviewer only: {channels['review_read']} then {channels['review_submit']}. "
        f"Publish via {channels['publish']}; a local seal does not attest host delivery. Check e2e_accepted and delivery_status."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect the DRL runtime profile without creating state.")
    parser.add_argument("--harness", choices=PROFILE_NAMES, help="Override automatic detection")
    parser.add_argument("--render", action="store_true", help="Print workbench instructions instead of JSON")
    args = parser.parse_args(argv)
    if args.render:
        print(render_profile(args.harness))
    else:
        print(json.dumps(harness_profile(args.harness), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
