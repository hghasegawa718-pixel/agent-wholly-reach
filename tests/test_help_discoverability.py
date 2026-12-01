"""Round 1 test: --help is self-explaining."""
from pathlib import Path
import subprocess


def test_help_describes_every_command():
    """No command should appear as a bare name without a one-line description."""
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    # the 8 previously-bare commands now carry help=
    for cmd in ("version", "channels", "doctor", "walls", "run", "check", "auth", "proxy"):
        assert f'add_parser("{cmd}", help=' in src or f'sub.add_parser("{cmd}", help=' in src, cmd


def test_help_has_epilog_examples():
    from agent_wholly_reach import cli as c
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert "epilog=" in src
    assert "agent-wholly-reach get" in src
    assert "agent-wholly-reach search" in src
    assert "RawDescriptionHelpFormatter" in src
