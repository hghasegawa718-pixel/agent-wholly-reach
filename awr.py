"""Zero-install launcher: `python awr.py <command>` (no pip install needed)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_wholly_reach.cli import main  # noqa: E402

raise SystemExit(main())
